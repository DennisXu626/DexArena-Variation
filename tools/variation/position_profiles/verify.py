"""Verify fixed points, reset reproducibility and optional two-scene GPU isolation."""
import argparse
from contextlib import closing
from copy import deepcopy
import csv
from hashlib import sha256
import json
from pathlib import Path

import gymnasium as gym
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


def check_pairs(env, point):
    base = env.unwrapped
    obs, info = env.reset(seed=17, options={"profile_layout": {"0": point, "1": point}})
    if not base.gpu_sim_enabled:
        raise RuntimeError("Two-scene verification needs PhysX CUDA")
    results = []
    for selected in (0, 1):
        group = base.agent.controller
        action = group.from_action_dict({k: base.agent.robot.qpos[:, c.active_joint_indices].clone()
                                         for k, c in group.controllers.items()})
        action[:, group.action_mapping["arm"][0]] += action.new_tensor([.055, -.055])
        obs, _, _, _, info = env.step(action)
        before = [snapshot(base, obs, i) for i in (0, 1)]
        move = deepcopy(point)
        role = next(k for k in move if k.endswith("_uv"))
        move[role] = [.7 if selected else .3, .55]
        obs, info = env.reset(options={"env_idx": [selected], "profile_layout": {str(selected): move}})
        after = [snapshot(base, obs, i) for i in (0, 1)]
        changed = [{k for k in (a.keys() | b.keys()) if a.get(k) != b.get(k)} for a, b in zip(before, after)]
        result = {"selected": selected, "held_channels": len(before[1-selected]),
                  "held_changes": sorted(changed[1-selected]), "selected_changes": sorted(changed[selected])}
        result["passed"] = (not result["held_changes"] and any(k.startswith("object/") for k in changed[selected])
                            and any(k.startswith("camera/") and k.endswith("/rgb") for k in changed[selected]))
        results.append(result)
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
    parser.add_argument("--paired", action="store_true", help="Requires the original PR's matching Linux GPU SAPIEN build")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with (evidence_directory(args.family) / "operator_points.csv").open(encoding="utf-8", newline="") as f:
        points = list(csv.DictReader(f))
    all_rows = []
    for stage in dict.fromkeys(r["stage"] for r in points):
        for profile in PROFILES:
            rows = [r for r in points if r["stage"] == stage and profile in r["profiles"].split()]
            kw = {"show_guidance_markers": True} if stage == "TypeKeys" else {}
            if args.paired and args.family == "office":
                kw["sim_config"] = {"gpu_memory_config": {"max_rigid_contact_count": 2**17, "max_rigid_patch_count": 2**16,
                                                          "found_lost_pairs_capacity": 2**20}}
            uid = register(args.family, profile, stage)
            with closing(gym.make(uid, num_envs=2 if args.paired else 1, control_mode="pd_joint_pos", reconfiguration_freq=0,
                                  sim_backend="physx_cuda" if args.paired else "physx_cpu", render_backend="gpu" if args.paired else "none",
                                  obs_mode="rgb" if args.paired else "state", **kw)) as env:
                checks = (check_pairs(env, json.loads(next(r for r in rows if r["case"] == "center")["point_json"]))
                          if args.paired else check_resets(env, rows))
            all_rows.extend({"stage": stage, "profile": profile, **r} for r in checks)
            print(uid, sum(r["passed"] for r in checks), "/", len(checks), flush=True)
    if args.output:
        args.output.write_text(json.dumps(all_rows, indent=2) + "\n", encoding="utf-8")
    passed = sum(r["passed"] for r in all_rows)
    print("Passed", passed, "/", len(all_rows))
    return int(passed != len(all_rows))


if __name__ == "__main__":
    raise SystemExit(main())
