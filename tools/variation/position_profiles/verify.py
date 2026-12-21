"""Verify fixed points, reset reproducibility and optional two-scene GPU isolation."""
import argparse
from contextlib import closing
from copy import deepcopy
import csv
from hashlib import sha256
import json
from pathlib import Path

import gymnasium as gym
import numpy as np
from scipy.spatial.transform import Rotation
import torch

from . import PROFILES, families, register
from .review import evidence_directory


def snapshot(base, observation, index):
    """Hash the selected row of each physical, target, marker and RGB channel."""
    values = {}

    def add(key, tensor, row=index):
        values[key] = sha256(tensor[row].detach().contiguous().cpu().numpy().tobytes()).hexdigest()

    def walk(name, value):
        if isinstance(value, dict):
            for key, child in value.items():
                walk(f"{name}/{key}", child)
        elif torch.is_tensor(value) and value.ndim and value.shape[0] == base.num_envs:
            add(name, value)

    walk("state", base.get_state_dict())
    add("elapsed", base.elapsed_steps)
    for name, controller in base.agent.controller.controllers.items():
        target = getattr(controller, "_target_qpos", None)
        if torch.is_tensor(target):
            add("controller/" + name, target)
    add("drive/position", base.agent.robot.get_drive_targets())
    add("drive/velocity", base.agent.robot.get_drive_velocities())
    for key in ("place_marker", "key_target_marker", "bolt_place_region_marker"):
        obj = getattr(base, key, None)
        if obj is not None:
            add("marker/" + key, obj.pose.raw_pose)
    for name, (actor, row) in base.profile_objects(index).items():
        if actor is not None:
            add("object/" + name, actor.pose.raw_pose, row)
    if isinstance(observation, dict):
        walk("camera", observation.get("sensor_data", {}))
    return values


def actor_pose(base, row, name):
    actor, index = base.profile_objects(row)[name]
    return actor.pose.raw_pose[index].detach().cpu().double().numpy()


# The active task frame may be attached to a fixture rather than a free actor.
TARGETS = {
    "LayFlatPanel": ("rack", "rack"), "InsertRail": ("rail", "rail"),
    "FastenScrew": ("panel", "panel"), "OpenLaptop": ("laptop", "laptop"),
    "TypeKeys": ("keyboard", "keyboard"), "ClickMouse": ("mouse", "mouse"),
    "AspirateLiquid": ("cup", "sample_cup"), "DispenseLiquid": ("rack", "tube_rack"),
    "PickBolt": ("bolt", "bolt"), "SeatNut": ("nut", "nut"), "TurnNut": ("axis", "bolt"),
}


LONG_TARGETS = {"pipette": ("rack", "tube_rack"), "nut_bolt": ("bolt", "bolt")}


def pose_errors(pose, xy, reference, stage, yaw):
    quaternion = pose[3:]
    reference_q = reference[3:]
    # q and -q describe the same physical rotation.
    orientation = float(min(np.linalg.norm(quaternion - reference_q), np.linalg.norm(quaternion + reference_q)))
    xy_error = float(np.linalg.norm(pose[:2] - xy))
    yaw_error = None
    if yaw is not None:
        matrix = Rotation.from_quat(quaternion[[1, 2, 3, 0]]).as_matrix()
        axis = matrix[:, 2 if stage == "PickBolt" else 0]
        actual_deg = np.degrees(np.arctan2(axis[1], axis[0]))
        expected = yaw + (180 if stage == "ClickMouse" else 0)
        yaw_error = float(abs((actual_deg - expected + 180) % 360 - 180))
    reference_xyz = float(np.linalg.norm(pose[:3] - reference[:3]))
    return dict(xy_m=xy_error, full_reset_xyz_m=reference_xyz, full_reset_quaternion_l2=orientation,
                yaw_deg=yaw_error, passed=xy_error < 3e-5 and reference_xyz < 3e-5 and
                orientation < 2e-5 and (yaw_error is None or yaw_error < .002))


def reference_point(stage, rows):
    # A reference is an operator control, not necessarily a rectangle midpoint.
    case = {"LayFlatPanel": "stage-panel", "InsertRail": "stage-rail", "FastenScrew": "stage-screw",
            "AspirateLiquid": "anchor", "DispenseLiquid": "anchor"}.get(stage, "center")
    matches = [row for row in rows if row["case"] == case]
    if len(matches) != 1:
        raise ValueError(f"Expected one {stage}/{case} reference, got {len(matches)}")
    return json.loads(matches[0]["point_json"])


def without_location(point, role):
    move = deepcopy(point)
    if sum(role + suffix in move for suffix in ("_uv", "_xy_m")) != 1:
        raise ValueError(f"Expected one location for {role}")
    move.pop(role + "_uv", None)
    move.pop(role + "_xy_m", None)
    return move


def capture_rows(base, obs, keep_rgb):
    """Take one synchronized snapshot per row before the next simulator call."""
    torch.cuda.synchronize()
    rows = [snapshot(base, obs, i) for i in (0, 1)]
    images = {}
    if keep_rgb:
        for camera, channels in obs["sensor_data"].items():
            if "rgb" not in channels:
                continue
            for i in (0, 1):
                pixels = channels["rgb"][i].detach().contiguous().cpu().numpy().copy()
                if sha256(pixels.tobytes()).hexdigest() != rows[i][f"camera/{camera}/rgb"]:
                    raise RuntimeError(f"Frame changed during capture: {camera} env{i}")
                images[(camera, i)] = pixels
        if not images:
            raise RuntimeError("Expected RGB observations for paired resets")
    return rows, images


def save_pair(directory, before, after):
    """Deduplicate raw RGB across rows and phases. Always save failing pairs too."""
    from PIL import Image

    directory.mkdir(exist_ok=True, parents=True)
    if before.keys() != after.keys():
        raise RuntimeError("Camera set changed during partial reset")

    def store(rgb):
        if rgb.dtype != np.uint8 or rgb.ndim != 3 or rgb.shape[2] != 3:
            raise ValueError("Expected uint8 RGB")
        name = sha256(rgb.tobytes()).hexdigest() + ".png"
        path = directory / name
        if not path.exists():
            Image.fromarray(rgb).save(path)
        with Image.open(path) as image:
            if not np.array_equal(rgb, np.asarray(image)):
                raise RuntimeError(f"Invalid archived RGB: {path}")
        return name

    result = {}
    for (camera, i), a in before.items():
        b = after[camera, i]
        if a.shape != b.shape:
            raise RuntimeError("Image size changed during partial reset")
        d = np.abs(a.astype(np.int16) - b.astype(np.int16))
        result[f"{camera}/env{i}"] = dict(before=store(a), after=store(b),
            pixels=int(np.any(d, axis=2).sum()), max_abs=int(d.max()))
    return result


def long_state(base):
    """Keep both task vectors and named object poses alongside the physical hashes."""
    key = "pipette_task_state" if base.family_spec.__name__.endswith(".pipette") else "screwing_task_state"
    state = base.get_state_dict()[key].detach().cpu().tolist()
    return [dict(task_state=state[i], elapsed=int(base.elapsed_steps[i]),
                 poses={k: actor_pose(base, i, k).tolist() for k, (obj, _) in base.profile_objects(i).items()
                        if obj is not None}) for i in (0, 1)]


def check_pairs(env, point, frame_dir=None):
    base = env.unwrapped
    if not base.gpu_sim_enabled:
        raise RuntimeError("Two-scene verification needs PhysX CUDA")
    initial = {"0": point, "1": point}
    _, info = env.reset(seed=17, options={"profile_layout": initial})
    family = base.family_spec.__name__.split(".")[-1]
    long = base.profile_stage == "Long"
    role, actor = LONG_TARGETS[family] if long else TARGETS[base.stage]
    # Long uses the same physical actor axes as its first placement stage.
    frame = {"pipette": "DispenseLiquid", "nut_bolt": "PickBolt"}[family] if long else base.stage
    lo, hi = np.asarray(info["profile_layout"]["0"]["bounds_m"][role])
    results = []
    for selected in (0, 1):
        held = 1 - selected
        move = without_location(point, role)
        xy = lo + (hi - lo) * np.array([.7 if selected else .3, .55])
        move[role + "_xy_m"] = xy.tolist()
        angle = role + "_yaw_deg"
        yaw = None
        if angle in move:
            yaw = move[angle] = 3. if selected else -3.
        full = {**initial, str(selected): move}
        env.reset(seed=17, options={"profile_layout": full})
        reference = actor_pose(base, selected, actor).copy()
        if long:
            full_state = long_state(base)[selected]

        env.reset(seed=17, options={"profile_layout": initial})
        group = base.agent.controller
        action = group.from_action_dict({k: base.agent.robot.qpos[:, c.active_joint_indices].clone()
                                         for k, c in group.controllers.items()})
        arms = [name for name in group.action_mapping if name.endswith("arm")]
        if not arms:
            raise ValueError(f"Missing arm controller in {list(group.action_mapping)}")
        for arm in arms:
            action[:, group.action_mapping[arm][0]] += action.new_tensor([.055, -.055])
        obs, _, _, _, _ = env.step(action)
        before, rgb_before = capture_rows(base, obs, frame_dir is not None)
        poses_before = [actor_pose(base, i, actor).tolist() for i in (0, 1)]
        before_pose = np.asarray(poses_before[selected])
        if long:
            state_before = long_state(base)
        held_record = deepcopy(base.profile_records[held])
        streams = dict(base._profile_streams)
        obs, info = env.reset(options={"env_idx": [selected], "profile_layout": {str(selected): move}})
        after, rgb_after = capture_rows(base, obs, frame_dir is not None)
        changed = [sorted(k for k in (a.keys() | b.keys()) if a.get(k) != b.get(k)) for a, b in zip(before, after)]
        actual = actor_pose(base, selected, actor)
        errors = pose_errors(actual, xy, reference, frame, yaw)
        perturbed = actual.copy()
        perturbed[0] += .010
        wrong_pose = pose_errors(perturbed, xy, reference, frame, yaw)
        marker = []
        if base.stage == "TypeKeys":
            from tasks.office_desk.office_desk_type_keys import _key_target_marker_pose
            for i, links in enumerate(base._target_links):
                slot = int(base.sequence_index[i])
                key = links[slot]
                target = _key_target_marker_pose(key, pose=key.pose.sp).p
                measured = base.key_target_marker.pose.p[i].tolist()
                marker.append(dict(key=key.name, slot=slot, expected_xyz_m=target.tolist(),
                                   measured_xyz_m=measured, error_m=float(np.linalg.norm(target - measured))))
        row = dict(selected=selected, held=held, request=move, active_actor=actor, before=before_pose.tolist(),
                   initial=initial, seed=17, local_seed=None, poses_before=poses_before,
                   poses_after=[actor_pose(base, i, actor).tolist() for i in (0, 1)],
                   full_reset_reference=reference.tolist(), actual=actual.tolist(), pose_errors=errors,
                   displaced_by_10mm=wrong_pose, selected_changes=changed[selected], held_changes=changed[held],
                   held_channels=len(before[held]), held_hashes_before=before[held], held_hashes_after=after[held],
                   held_record_preserved=held_record == base.profile_records[held],
                   streams_preserved=streams == base._profile_streams, key_markers=marker)
        if frame_dir is not None:
            row["rgb"] = save_pair(frame_dir, rgb_before, rgb_after)
        row["passed"] = (errors["passed"] and not wrong_pose["passed"] and not changed[held] and
                         np.linalg.norm(actual[:2] - before_pose[:2]) > .001 and
                         any(k.startswith("camera/") and k.endswith("/rgb") for k in changed[selected]) and
                         all(m and m["error_m"] < 2e-6 for m in marker) and
                         row["held_record_preserved"] and row["streams_preserved"])
        if long:
            state_after = long_state(base)
            expected = full_state["poses"]
            current = state_after[selected]["poses"]
            agree = (expected.keys() == current.keys() and all(
                np.linalg.norm(np.subtract(p[:3], expected[k][:3])) < 3e-5 and
                min(np.linalg.norm(np.subtract(p[3:], expected[k][3:])),
                    np.linalg.norm(np.add(p[3:], expected[k][3:]))) < 2e-5
                for k, p in current.items()))
            row.update(state_before=state_before, state_after=state_after, full_state=full_state,
                       all_selected_poses_match=bool(agree), selected_record=info["profile_layout"][str(selected)])
            row["passed"] &= (agree and state_before[held] == state_after[held]
                              and state_after[selected]["task_state"] == full_state["task_state"]
                              and state_after[selected]["elapsed"] == full_state["elapsed"] == 0
                              and state_after[held]["elapsed"] == 1
                              and row["selected_record"]["request"] == move)
        row["passed"] = bool(row["passed"])
        # Interleave a partially fixed draw on the selected row and retain the other stream.
        partial = without_location(point, role)
        initial_streams = dict(base._profile_streams)
        partial_draws = []
        for _ in range(3):
            _, info = env.reset(options={"env_idx": [selected], "profile_layout": {str(selected): partial}})
            partial_draws.append(info["profile_layout"][str(selected)]["draw_index"])
        start = initial_streams[selected][1]
        held_stream = base._profile_streams[held] == initial_streams[held]
        row.update(partial_request=partial, partial_draws=partial_draws, held_stream_preserved=held_stream)
        row["passed"] &= (partial_draws == list(range(start, start + 3)) and held_stream and
                          base._profile_streams[selected][1] == start + 3)
        results.append(row)
    return results


def check_resets(env, rows):
    results = []
    for row in rows:
        point = json.loads(row["point_json"])
        seed = int(row["seed"])
        opt = {"profile_layout": {"0": point}}
        obs, info = env.reset(seed=seed, options=opt)
        record = info["profile_layout"]["0"]
        states = snapshot(env.unwrapped, obs, 0)
        obs, info = env.reset(seed=seed, options={"profile_layout": {"0": record["coordinates"]}})
        results.append({"case": row["case"], "passed": record["poses_xyz_wxyz"] == info["profile_layout"]["0"]["poses_xyz_wxyz"]
                        and states == snapshot(env.unwrapped, obs, 0)})
    env.reset(seed=17)
    consecutive = []
    for _ in range(2):
        obs, info = env.reset()
        consecutive.append((info["profile_layout"]["0"], snapshot(env.unwrapped, obs, 0)))
    a, b = (record for record, _ in consecutive)
    results.append({"case": "unseeded resets", "passed": a["draw_index"] + 1 == b["draw_index"] and a["layout"] != b["layout"]})
    for record, original in consecutive:
        obs, _ = env.reset(seed=record["native_reset_seed"],
                           options={"profile_layout": {"0": record["coordinates"]}})
        results.append({"case": f"replay random draw {record['draw_index']}", "passed": original == snapshot(env.unwrapped, obs, 0)})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=families())
    parser.add_argument("--paired", action="store_true", help="Two PhysX CUDA scenes with RGB")
    parser.add_argument("--long-only", action="store_true", help="Only the parallel Long entry")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--frames", type=Path, help="Archive the exact before/after RGB of both rows")
    args = parser.parse_args()
    if args.long_only and (not args.paired or args.family not in LONG_TARGETS):
        parser.error("--long-only requires --paired and a parallel Long entry")
    if args.frames and not args.paired:
        parser.error("--frames requires --paired")
    with (evidence_directory(args.family) / "operator_points.csv").open(encoding="utf-8", newline="") as f:
        points = list(csv.DictReader(f))
    all_rows = []
    for stage in dict.fromkeys(r["stage"] for r in points):
        if args.long_only and stage != "Long":
            continue
        if args.paired and stage == "Long" and args.family not in LONG_TARGETS:
            continue
        for profile in PROFILES:
            rows = [r for r in points if r["stage"] == stage and profile in r["profiles"].split()]
            if args.paired and stage == "Long":
                label = "anchor" if args.family == "pipette" else "center"
                point = json.loads(next(r["point_json"] for r in rows if r["case"] == label))
            else:
                point = reference_point(stage, rows) if args.paired else None
            kw = {"show_guidance_markers": True} if stage == "TypeKeys" else {}
            if args.paired and args.family == "office":
                kw["sim_config"] = {"gpu_memory_config": {"max_rigid_contact_count": 2**17, "max_rigid_patch_count": 2**16,
                                                          "found_lost_pairs_capacity": 2**20}}
            uid = register(args.family, profile, stage)
            with closing(gym.make(uid, num_envs=2 if args.paired else 1, control_mode="pd_joint_pos", reconfiguration_freq=0,
                                  sim_backend="physx_cuda" if args.paired else "physx_cpu", render_backend="gpu" if args.paired else "none",
                                  obs_mode="rgb" if args.paired else "state", **kw)) as env:
                checks = (check_pairs(env, point, args.frames)
                          if args.paired else check_resets(env, rows))
            all_rows.extend({"stage": stage, "profile": profile, **r} for r in checks)
            print(uid, sum(r["passed"] for r in checks), "/", len(checks), flush=True)
    if args.output:
        args.output.write_text(json.dumps(all_rows, indent=2) + "\n", encoding="utf-8")
    passed = sum(r["passed"] for r in all_rows)
    print("Passed", passed, "/", len(all_rows))
    return int(not all_rows or passed != len(all_rows))


if __name__ == "__main__":
    raise SystemExit(main())
