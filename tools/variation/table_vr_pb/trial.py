"""Select a scheduled point for reset readback, the VR mirror or collection."""

import argparse
from datetime import datetime
import json
import os
import select
import shutil
import struct
import sys
import time
from uuid import uuid4

from plan import ROOT, SCHEDULE, TASKS, all_points, request, selected
from runtime import MODULES, ROBOT, configure, register_trial, write_json


def new_run(parent, role):
    stamp = datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
    directory = parent / f"{role}_{stamp}_{uuid4().hex[:8]}"
    directory.mkdir(parents=True, exist_ok=False)
    return directory


def confirm_view(mirror, output):
    """Use the worn headset's forward yaw for both view and controller poses."""
    import numpy as np
    from data_gen.teleop.vr_native.display import _yaw_of

    class ConfirmedDisplay(mirror.VRNativeDisplay):
        aligned = False
        requested = False
        anchor = None

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            print("戴稳头显，自然朝前，在镜像终端按 Enter 并保持半秒。", flush=True)

        def render(self):
            super().render()
            if self.aligned:
                return
            if not self.requested:
                if not select.select([sys.stdin], [], [], 0)[0]:
                    return
                self.requested = sys.stdin.readline() != ""
                return
            head = self.hmd_local_pose()
            if not np.isfinite(head.p).all() or not 0.9 <= np.linalg.norm(head.q) <= 1.1:
                self.anchor = None
                return
            now, yaw = time.monotonic(), _yaw_of(head.q)
            if self.anchor is not None:
                _, pos, angle = self.anchor
                delta = np.arctan2(np.sin(yaw - angle), np.cos(yaw - angle))
                if np.linalg.norm(head.p - pos) > 0.02 or abs(delta) > np.deg2rad(3):
                    self.anchor = None
            if self.anchor is None:
                self.anchor = now, head.p.copy(), yaw
            elif now - self.anchor[0] >= 0.5:
                self.recenter_in_front()
                self.aligned = True
                world = self.hmd_pose_world()
                write_json(output / "view_alignment.json",
                           dict(world_head_xyz_wxyz=[*world.p.tolist(), *world.q.tolist()],
                                world_root_xyz_wxyz=[*self.root_pose.p.tolist(), *self.root_pose.q.tolist()]))
                print("READY，视角已对齐，可以启动同点位的遥操。", flush=True)

    original = mirror.pack_controller_packet

    def packet(display, pose_guards=None, vr_buttons=True, wrist_pose_source="controller"):
        if display.aligned:
            return original(display, pose_guards, vr_buttons, wrist_pose_source)
        for guard in (pose_guards or {}).values():
            guard.mark_missing()
        return struct.pack("<22fd", *([0.0] * 22), time.monotonic())

    mirror.VRNativeDisplay = ConfirmedDisplay
    mirror.pack_controller_packet = packet


def launch(args, requested, directory, calibrated):
    trial_id, current = register_trial(requested, directory, calibrated)
    stage = requested["stage"]
    kwargs = dict(sim_backend="physx_cpu", reconfiguration_freq=0)
    if args.dry_run or args.role == "check":
        kwargs["render_backend"] = "none"
    if args.role == "check":
        import gymnasium as gym
        env = gym.make(trial_id, num_envs=1, robot_uids=ROBOT, obs_mode="state", **kwargs)
        try:
            # The first reset constructs the static bin. Test an unseeded operator reset too.
            env.reset()
            return current["env"].trial_identity["readback"]
        finally:
            env.close()

    # Different point IDs also use different stream ports to keep replica and operator paired.
    ordinal = next(r["order"] for r in all_points()
                   if (r["stage"], r["point_id"]) == (stage, requested["point_id"]))
    scene_port = 41000 + 2 * ordinal
    wrist_port = scene_port + 1
    common = ["--task", MODULES[stage], "--env-id", trial_id, "--robot-uids", ROBOT,
              "--env-kwargs", json.dumps(kwargs), "--wrist-pose-source", "controller"]
    if args.dry_run:
        common.append("--dry-run")
    if args.role == "mirror":
        from data_gen.teleop.vr_native import mirror
        if not args.dry_run:
            confirm_view(mirror, directory)
        sys.argv[1:] = [*common, "--listen-port", str(scene_port), "--ctrl-port", str(wrist_port), "--vr-buttons"]
        mirror.main()
        return

    from data_gen.teleop import manus_teleop

    class TrialRecorder(manus_teleop.StagedDemoRecorder):
        def _identity_manifest(self, env):
            manifest = super()._identity_manifest(env)
            fixed = current["env"]
            manifest.update(code_fingerprint=fixed.trial_fingerprint, table_vr_trial=fixed.trial_identity)
            return manifest

        def __init__(self, recorder_args):
            super().__init__(recorder_args)
            if args.dry_run:
                fixed = current["env"]
                self.preflight(fixed, fixed.unwrapped.get_obs())
                if self.store.identity_manifest["table_vr_trial"]["requested"] != requested:
                    raise RuntimeError("Recorder preflight lost the requested layout")

    manus_teleop.StagedDemoRecorder = TrialRecorder
    sys.argv[1:] = [*common, "--hand-model", "sharpa", "--hand", "right", "--sharpa-source", "sdk",
                    "--sharpa-sdk-address", "tcp://127.0.0.1:6668", "--arm-ik", "nullspace",
                    "--ik-damping", "adaptive", "--ik-null", "manip", "--ik-leash", "0.25",
                    "--vr-project", "--vr-project-qpos", "--vr-project-port", str(scene_port),
                    "--wrist-control", "--wrist-port", str(wrist_port), "--task-hud", "20",
                    "--wrist-lever=" + os.environ["PB_RIGHT_WRIST_LEVER"]]
    if args.record:
        sys.argv[1:] += ["--record", "--record-pending-dir", str(directory), "--record-fps", "20",
                         "--record-output-dir", str(directory / "lerobot"), "--episode-seed", str(requested["seed"])]
    manus_teleop.main()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=("check", "mirror", "teleop"))
    parser.add_argument("--stage", choices=TASKS)
    parser.add_argument("--point")
    parser.add_argument("--all", action="store_true", help="Read back all scheduled initial states")
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.all:
        if args.role != "check" or args.stage or args.point:
            parser.error("--all is a check of the complete schedule")
        rows = all_points()
    else:
        if not args.stage or not args.point:
            parser.error("Select a --stage and --point from TASK_SCHEDULE.csv or TUNING_POINTS.csv")
        try:
            rows = [selected(args.stage, args.point)]
        except ValueError as exc:
            parser.error(str(exc))
    if args.record and args.role != "teleop":
        parser.error("--record applies to teleop")
    if args.role == "mirror" and not args.dry_run and not sys.stdin.isatty():
        parser.error("Use an interactive terminal to confirm headset alignment")

    parent = ROOT / "outputs/table_vr_trials"
    software_check = args.role == "check" or args.dry_run
    if software_check:
        parent = new_run(parent / "_checks", args.role)
    calibrated = configure()
    results = []
    for row in rows:
        point = request(row)
        case = parent / row["stage"] / row["point_id"]
        directory = new_run(case, args.role)
        print(f"{row['stage']} {row['point_id']} -> {directory}", flush=True)
        write_json(directory / "request.json", point)
        if args.role == "teleop" and not software_check:
            shutil.copyfile(SCHEDULE.with_name("ATTEMPTS_TEMPLATE.csv"), directory / "ATTEMPTS.csv")
        result = launch(args, point, directory, calibrated)
        if args.role == "check":
            results.append(dict(stage=row["stage"], point_id=row["point_id"],
                                actual_matches=result["initial_state_matches"],
                                max_xy_error_m=max(result["xy_error_m"].values()), n_in_pan=result["n_in_pan"],
                                readback=str(directory.relative_to(parent))))
    if args.role == "check":
        write_json(parent / "summary.json", {"check": "reset_only", "cases": results})
        print(f"{len(results)} task/point resets verified. {parent / 'summary.json'}")


if __name__ == "__main__":
    main()
