"""Probe tabletop support with the same donor action and native success across free-object fixtures."""
import argparse
from contextlib import ExitStack
import csv
from importlib import import_module
import json
from pathlib import Path

from mani_skill.utils.structs import Pose
import numpy as np
from scipy.spatial.transform import Rotation
import torch

from .receiving_probe import at_point, attempt, hold, report, scene
from .review import evidence_directory


def probes(family, profile):
    spec = import_module("." + family, __package__)
    is_rail = family == "furniture"
    errors = ({"off-table": "Loose rail footprint", "overhang": "Loose rail footprint",
               "floating": "Loose rail support", "tilted": "Loose rail support",
               "moving": "Loose rail motion", "wrong-heading": "Loose rail heading",
               "on-panel": "Loose rail clearance"}
              if is_rail else {"floating": "Loose nut support", "tilted": "Loose nut support",
                               "bouncing": "Loose nut motion"})
    labels = (["settled", "supported-edge", *errors] if is_rail else ["settled", "recorded-boundary", *errors])
    stages = list(spec.STAGES)[:2]
    with (evidence_directory(family) / "operator_points.csv").open() as f:
        points = {r["stage"]: json.loads(r["point_json"]) for r in csv.DictReader(f) if r["case"] == "center"}
    results = []
    with ExitStack() as stack:
        donor, receiver = [scene(stack, family, profile, stage) for stage in stages]
        b = donor.unwrapped
        for label in labels:
            at_point(donor, points[stages[0]], 17)
            at_point(receiver, points[stages[1]], 17)
            active = b.panel if is_rail else b.bolt
            xyz = [*spec.CENTER, spec.lay.PANEL_HALF[2]] if is_rail else [-.120, 0, b.bolt_height / 2]
            active.set_pose(Pose.create_from_pq(p=xyz, q=[1., 0, 0, 0]))
            zero = torch.zeros_like(active.get_linear_velocity())
            active.set_linear_velocity(zero)
            active.set_angular_velocity(zero)
            obj = b.rail if is_rail else b.nut
            for _ in range(16):
                if bool(hold(donor)["success"].item()):
                    break
            pos = obj.pose.p[0].tolist()
            q = obj.pose.q[0].tolist()
            if label in ("supported-edge", "overhang", "off-table"):
                pos[0] = {"supported-edge": .6385, "overhang": .740, "off-table": .950}[label]
                q = [1., 0, 0, 0]
            if label == "on-panel":
                pos[:2] = spec.CENTER.tolist()
            if label == "recorded-boundary":
                catalog = spec._shared_receiving_catalog()["SeatNut"]
                record = catalog["layouts"][catalog["presets"]["boundary"]]
                pos = [*record["table_nut_xy_m"], record["free_nut_handoff"][0]]
                q = record["free_nut_handoff"][1:5]
            if label in ("floating", "off-table"):
                pos[2] = .5 if not is_rail else .30
            if label in ("tilted", "wrong-heading"):
                rot = Rotation.from_euler("y" if label == "tilted" else "z", 35 if label == "tilted" else 90, degrees=True)
                q = np.roll(rot.as_quat(), 1).tolist()
            obj.set_pose(Pose.create_from_pq(p=pos, q=q))
            vel = zero.clone()
            if label in ("moving", "bouncing"):
                vel[0, 2] = .20
            if is_rail:
                obj.set_root_linear_velocity(vel)
                obj.set_root_angular_velocity(zero)
            else:
                obj.set_linear_velocity(vel)
                obj.set_angular_velocity(zero)
            if label in ("floating", "off-table"):
                hold(donor)
            observed = dict(xyz_wxyz=obj.pose.raw_pose[0].tolist(),
                            linear_velocity=(obj.root_linear_velocity if is_rail else obj.get_linear_velocity())[0].tolist(),
                            angular_velocity=(obj.root_angular_velocity if is_rail else obj.get_angular_velocity())[0].tolist())
            row = attempt(b, receiver, label, label not in errors, errors.get(label, ""), observed)
            results.append(dict(profile=profile, **row))
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=("furniture", "nut_bolt"))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    raise SystemExit(report(args.output, [r for p in ("wide", "rectangular") for r in probes(args.family, p)]))
