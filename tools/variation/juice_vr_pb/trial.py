"""Run a Juice VR point as a reset check, mirror scene or MANUS trial."""

from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
import shutil
import sys
from uuid import uuid4

from plan import ROOT, TASKS, all_points, request, selected
from runtime import TASK_MODULES, configure, register_trial, robot_uid, write_json


def new_run(parent, role):
    stamp = datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
    directory = parent / f"{role}_{stamp}_{uuid4().hex[:8]}"
    directory.mkdir(parents=True, exist_ok=False)
    return directory


def task_module(task):
    return TASK_MODULES[task].rsplit(".", 1)[-1]


def launch(args, requested, output, calibrated):
    import gymnasium as gym

    trial_id, current = register_trial(requested, output, calibrated)
    task = requested["task"]
    robot = robot_uid(task)
    kwargs = {"sim_backend": "physx_cpu", "reconfiguration_freq": 0}
    if args.dry_run or args.role == "check":
        kwargs["render_backend"] = "none"
    if args.role == "check":
        env = gym.make(trial_id, num_envs=1, robot_uids=robot, obs_mode="state", **kwargs)
        try:
            env.reset()
            return current["env"].trial_identity["readback"]
        finally:
            env.close()

    ordinal = next(index for index, row in enumerate(all_points(), 1)
                   if row["id"] == requested["point_id"])
    scene_port = 42000 + 2 * ordinal
    wrist_port = scene_port + 1
    module = task_module(task)
    common = ["--task", module, "--env-id", trial_id, "--robot-uids", robot,
              "--env-kwargs", json.dumps(kwargs)]
    if args.dry_run:
        common.append("--dry-run")

    if args.role == "mirror":
        from data_gen.teleop.vr_native import mirror

        sys.argv[1:] = [*common, "--listen-port", str(scene_port), "--ctrl-port", str(wrist_port)]
        mirror.main()
        return None

    if task == "long":
        from data_gen.teleop import manus_teleop_dual as teleop

        sys.argv[1:] = ["--hand-model", "sharpa", "--task", module, "--env-id", trial_id,
                        "--robot-uids", robot, "--env-kwargs", json.dumps(kwargs),
                        "--sharpa-source", "sdk", "--vr-project",
                        "--vr-project-qpos", "--vr-project-port", str(scene_port),
                        "--vr-port", str(wrist_port), "--task-hud", "20"]
        if args.dry_run:
            sys.argv[1:] += ["--dry-run"]
        if args.record:
            sys.argv[1:] += ["--record", "--record-pending-dir", str(output),
                             "--record-fps", "20", "--record-output-dir", str(output / "lerobot"),
                             "--episode-seed", str(requested["seed"])]
        teleop.main()
        return None

    from data_gen.teleop import manus_teleop as teleop
    side = "left" if task in ("open_fridge", "close_fridge") else "right"
    lever_key = "JUICE_LEFT_WRIST_LEVER" if side == "left" else "JUICE_RIGHT_WRIST_LEVER"
    lever = os.environ.get(lever_key, "0,0,0")
    sys.argv[1:] = [*common, "--hand-model", "sharpa", "--hand", side,
                    "--sharpa-source", "sdk", "--sharpa-sdk-address", "tcp://127.0.0.1:6668",
                    "--wrist-control", "--wrist-port", str(wrist_port),
                    "--wrist-lever", lever, "--task-hud", "20"]
    if args.dry_run:
        sys.argv[1:] += ["--dry-run"]
    if args.record:
        sys.argv[1:] += ["--record", "--record-pending-dir", str(output),
                         "--record-fps", "20", "--record-output-dir", str(output / "lerobot"),
                         "--episode-seed", str(requested["seed"])]
    teleop.main()
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=("check", "mirror", "teleop"))
    parser.add_argument("--task", choices=TASKS)
    parser.add_argument("--point")
    parser.add_argument("--all", action="store_true", help="Check every task/point reset")
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.all:
        if args.role != "check" or args.task or args.point:
            parser.error("--all applies to a complete reset check")
        rows = [(task, row) for row in all_points()
                for task in TASKS if task in {part.strip() for part in row["tasks"].split("|")}]
    else:
        if not args.task or not args.point:
            parser.error("Select --task and --point, or use check --all")
        try:
            rows = [(args.task, selected(args.task, args.point))]
        except ValueError as error:
            parser.error(str(error))
    if args.record and args.role != "teleop":
        parser.error("--record applies only to teleop")

    calibrated = configure()
    parent = ROOT / "outputs/juice_vr_trials"
    if args.role == "check" or args.dry_run:
        parent = new_run(parent / "_checks", args.role)
    results = []
    for task, row in rows:
        point = request(task, row)
        directory = new_run(parent / task / row["id"], args.role)
        write_json(directory / "request.json", point)
        if args.role == "teleop" and not args.dry_run:
            shutil.copyfile(
                ROOT / "docs/variation/evidence/juice_vr_pb/ATTEMPTS_TEMPLATE.csv",
                directory / "ATTEMPTS.csv",
            )
        print(f"{task} {row['id']} -> {directory}", flush=True)
        result = launch(args, point, directory, calibrated)
        if args.role == "check":
            results.append({"task": task, "point_id": row["id"],
                            "initial_state_matches": result["initial_state_matches"],
                            "xy_error_m": result["xy_error_m"],
                            "readback": str(directory.relative_to(parent))})
    if args.role == "check":
        write_json(parent / "summary.json", {"check": "reset_only", "cases": results})
        print(f"{len(results)} task/point resets checked. {parent / 'summary.json'}")


if __name__ == "__main__":
    main()
