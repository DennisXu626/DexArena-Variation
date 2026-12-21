"""Static index-tip position screen for named short tasks. No trajectory or collision claim."""
import argparse
from contextlib import closing
import csv
import json
from pathlib import Path

import gymnasium as gym
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

from . import families, register
from .review import evidence_directory


def target(base, info, stage):
    if stage == "OpenLaptop":
        return base._screen_edge_position()[0].tolist(), "screen edge", .04
    if stage == "TypeKeys":
        return info["key_released_top_pos"][0].tolist(), "first target key", .04
    if stage == "ClickMouse":
        return info["button_released_top_pos"][0].tolist(), "left button", .04
    if stage == "FastenScrew":
        return base.screw_head.pose.p[0].tolist(), "screw head", .04
    role, dz = {"LayFlatPanel": ("panel", .13), "InsertRail": ("rail", .06),
                "AspirateLiquid": ("pipette", .04), "DispenseLiquid": ("test_tube", .15),
                "PickBolt": ("bolt", .05), "SeatNut": ("nut", .05),
                "TurnNut": ("threaded_nut", .04)}[stage]
    pose = info["profile_layout"]["0"]["poses_xyz_wxyz"][role]
    return pose[:3], role, dz


def solve(base, goal):
    robot = base.agent.robot
    tip = next(link for link in robot.links if link.name.endswith("index_fingertip"))
    indices = base.agent.controller.controllers["arm"].active_joint_indices.tolist()
    assert len(indices) == 7
    q = robot.qpos.clone()
    start = q[0, indices].numpy().astype(float)
    lo, hi = robot.get_qlimits()[0, indices].numpy().astype(float).T
    frames = [robot.active_joints[j].get_global_pose() for j in indices]
    origins = np.array([np.asarray(f.p).reshape(3) for f in frames])
    axes = Rotation.from_quat(np.array([np.asarray(f.q).reshape(4) for f in frames])[:, [1, 2, 3, 0]])
    axes = axes.apply([1., 0., 0.])
    initial = tip.pose.p[0].numpy().astype(float)

    def forward(values):
        rotation = Rotation.from_rotvec((values-start)[:, None]*axes).as_matrix()
        point = initial
        for mat, pivot in zip(rotation[::-1], origins[::-1]):
            point = mat @ (point-pivot) + pivot
        return point

    def error(values):
        return forward(values) - goal

    candidates = []
    for guess in (np.clip(start, lo, hi), (lo+hi)/2, lo + (hi-lo)*np.random.default_rng(717).uniform(.2, .8, 7)):
        solution = least_squares(error, guess, bounds=(lo, hi), max_nfev=100)
        candidates.append(solution)
        if np.linalg.norm(solution.fun) < .001:
            break
    chosen = min(candidates, key=lambda r: np.linalg.norm(r.fun))
    candidate = q.clone()
    candidate[0, indices] = candidate.new_tensor(chosen.x)
    try:
        robot.set_qpos(candidate)
        measured = tip.pose.p[0].numpy().astype(float)
    finally:
        robot.set_qpos(q)
    fk = float(np.linalg.norm(measured-forward(candidate[0, indices].numpy())))
    if fk > 2e-5 or np.linalg.norm(tip.pose.p[0].numpy()-initial) > 2e-5:
        raise RuntimeError(f"Forward kinematics or rollback mismatch: {fk}")
    err = float(np.linalg.norm(measured-goal))
    return dict(tip=tip.name, start_q=start.tolist(), solution_q=chosen.x.tolist(), starts=len(candidates),
                target_m=goal.tolist(), tip_m=measured.tolist(), fk_error_m=fk,
                error_m=err, within_10mm=err <= .01)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=families())
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with (evidence_directory(args.family)/"operator_points.csv").open(encoding="utf8", newline="") as f:
        points = list(csv.DictReader(f))
    rows = []
    kw = dict(num_envs=1, sim_backend="physx_cpu", render_backend="none", obs_mode="state",
              control_mode="pd_joint_pos", reconfiguration_freq=0)
    for stage in dict.fromkeys(r["stage"] for r in points if r["stage"] != "Long"):
        uid = register(args.family, "rectangular", stage)
        with closing(gym.make(uid, **kw)) as env:
            for case in points:
                if case["stage"] != stage:
                    continue
                point, seed = json.loads(case["point_json"]), int(case["seed"])
                _, info = env.reset(seed=seed, options={"profile_layout": {"0": point}})
                pos, name, offset = target(env.unwrapped, info, stage)
                values = solve(env.unwrapped, np.asarray(pos) + [0, 0, offset])
                rows.append(dict(uid=uid, stage=stage, case=case["case"], seed=seed, request=point,
                                 reference=name, offset_z_m=offset, **values))
                print(stage, case["case"], values["error_m"], flush=True)
    args.output.write_text(json.dumps(dict(constructor=kw, rows=rows), indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
