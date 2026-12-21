"""Measure the operator sheet and each Long rectangle, without executing task trajectories."""
import argparse
import csv
from contextlib import closing
from copy import deepcopy
import itertools
import json
from pathlib import Path

import gymnasium as gym
import numpy as np

from . import families, register
from .geometry import UnavailableLayout
from .review import evidence_directory
from .request_audit import audit, outside, rectangles


def boundaries(family, bounds):
    centre = {k + "_xy_m": [(a+b)/2 for a, b in zip(*v)] for k, v in bounds.items()}
    for k in bounds:
        if k != "cup":
            centre[k + "_yaw_deg"] = 90 if k == "stand" else 0
    if family == "furniture":
        centre.update(panel_slot_along_m=0, panel_slot_cross_m=0, panel_slot_lean_deg=0)
    if family == "pipette":
        centre.update(tube_hole=4, pipette_tip_offset_xy_m=[0, 0], pipette_tilt_xy_deg=[0, 0])
    yield "all.center", centre, True
    for k, limits in bounds.items():
        for i, side in itertools.product((0, 1), repeat=2):
            for extra in (0, .001):
                point = deepcopy(centre)
                point[k + "_xy_m"][i] = limits[side][i] + (2*side-1)*extra
                label = ("outside" if extra else "edge") + "." + "xy"[i] + ("max" if side else "min")
                yield k + "." + label, point, not extra
            point = deepcopy(centre)
            point[k + "_xy_m"] = [limits[i][0], limits[side][1]]
            yield f"{k}.corner.{i}{side}", point, True
    yield "all.repeat", centre, True


def observe_hold(env, record):
    base = env.unwrapped
    group = base.agent.controller
    hold = group.from_action_dict({k: base.agent.robot.qpos[:, c.active_joint_indices].clone()
                                   for k, c in group.controllers.items()})
    for _ in range(5):
        env.step(hold)
    after = {}
    for k, (actor, i) in base.profile_objects(0).items():
        if actor is None or k not in record["poses_xyz_wxyz"]:
            continue
        a = np.asarray(record["poses_xyz_wxyz"][k])
        b = actor.pose.raw_pose[i].detach().cpu().double().numpy()
        q = np.dot(a[3:], b[3:]) / (np.linalg.norm(a[3:]) * np.linalg.norm(b[3:]))
        after[k] = dict(xyz_wxyz=b.tolist(), shift_mm=float(1000*np.linalg.norm(b[:3]-a[:3])),
                        turn_deg=float(np.degrees(2*np.arccos(np.clip(abs(q), 0, 1)))))
    return after


def check(env, family, stage, case, seed, request, legal=True, hold=False):
    row = dict(stage=stage, case=case, seed=seed, env_idx=0, request=request, legal=legal)
    try:
        _, info = env.reset(seed=seed, options={"profile_layout": {"0": deepcopy(request)}})
    except UnavailableLayout as err:
        if legal:
            raise
        row.update(refusal=str(err), passed=outside(family, case, request, str(err)))
        return row
    record = info.get("profile_layout", {}).get("0", {})
    row.update(audit(family, stage, seed, request, record))
    row["passed"] = bool(legal and row["passed"])
    for key in ("layout", "poses_xyz_wxyz", "native_reset_seed", "mode"):
        if key in record:
            row[key] = record[key]
    if hold and row["passed"]:
        row["after_five_holds"] = observe_hold(env, record)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=families())
    parser.add_argument("--backend", choices=("physx_cpu", "physx_cuda"), default="physx_cpu")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with (evidence_directory(args.family) / "operator_points.csv").open(encoding="utf-8", newline="") as src:
        inputs = list(csv.DictReader(src))
    kw = dict(num_envs=1, sim_backend=args.backend, render_backend="none", obs_mode="state",
              control_mode="pd_joint_pos", reconfiguration_freq=0)
    result = dict(family=args.family, profile="rectangular", constructor=kw, stages={})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    for stage in dict.fromkeys(r["stage"] for r in inputs):
        uid = register(args.family, "rectangular", stage)
        with closing(gym.make(uid, **kw)) as env:
            checks = []
            for r in inputs:
                if r["stage"] == stage:
                    checks.append(check(env, args.family, stage, r["case"], int(r["seed"]),
                                        json.loads(r["point_json"]), hold=stage != "Long"))
            _, info = env.reset(seed=717)
            bounds = info["profile_layout"]["0"]["bounds_m"]
            if stage == "Long":
                for name, point, legal in boundaries(args.family, rectangles(args.family)):
                    checks.append(check(env, args.family, stage, name, 717, point, legal))
            result["stages"][stage] = dict(uid=uid, bounds_m=bounds, checks=checks)
            print(uid, sum(r["passed"] for r in checks), "/", len(checks), flush=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    return int(not all(r["passed"] for block in result["stages"].values() for r in block["checks"]))


if __name__ == "__main__":
    raise SystemExit(main())
