"""Audit the rotation of all nine wells and the stand and cup review corners."""
import argparse
from contextlib import closing
import csv
import json
import math
from pathlib import Path

import gymnasium as gym

from . import register
from .review import evidence_directory
from .review_points import check


def tube_xy(rack_xy, hole, yaw_deg):
    # Independent grid calculation in world XY, with the centre at well 4.
    angle = math.radians(yaw_deg)
    delta = .035 * complex(hole % 3 - 1, hole // 3 - 1)
    target = complex(*rack_xy) + delta * complex(math.cos(angle), math.sin(angle))
    return [target.real, target.imag]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    kw = dict(num_envs=1, sim_backend="physx_cpu", render_backend="none", obs_mode="state",
              control_mode="pd_joint_pos", reconfiguration_freq=0)
    with (evidence_directory("pipette") / "operator_points.csv").open(encoding="utf-8") as stream:
        points = {row["case"]: json.loads(row["point_json"]) for row in csv.DictReader(stream)}
    result = dict(constructor=kw, seed=717, rows=[], rejected=[], corners=[])
    with closing(gym.make(register("pipette", "rectangular", "DispenseLiquid"), **kw)) as env:
        for hole, angle in enumerate((30., 0., -30., -15., 0., 15., 15., 0., -14.118)):
            point = dict(points["P4"], tube_hole=hole, rack_xy_m=[-.151, .650], rack_yaw_deg=angle)
            _, info = env.reset(seed=717, options={"profile_layout": {"0": point}})
            record = info["profile_layout"]["0"]
            xy = record["poses_xyz_wxyz"]["test_tube"][:2]
            target = tube_xy(point["rack_xy_m"], hole, angle)
            err = math.dist(xy, target)
            result["rows"].append(dict(hole=hole, angle=angle, target_xy=target, xy=xy,
                                       err_m=err, record=record, passed=err < 3e-5))
        for invalid in (-1, 9, True, 2.4):
            try:
                env.reset(seed=717, options={"profile_layout": {"0": dict(point, tube_hole=invalid)}})
            except ValueError as exc:
                if "tube_hole" not in str(exc):
                    raise
                result["rejected"].append([invalid, str(exc)])
    stage = "AspirateLiquid"
    with closing(gym.make(register("pipette", "rectangular", stage), **kw)) as env:
        for case, point in [("P2", points["P2"])] + [
            (f"stand-{yaw}", dict(points["P1"], stand_xy_m=[-.081, .008], stand_yaw_deg=yaw))
            for yaw in (60., 90., 120.)
        ]:
            result["corners"].append(check(env, "pipette", stage, case, 717, point, hold=True))
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
    return int(len(result["rejected"]) != 4 or
               not all(row["passed"] for row in result["rows"] + result["corners"]))


if __name__ == "__main__":
    raise SystemExit(main())
