"""Exercise a moving wing head at a table edge and beside a placed panel."""
import argparse
from contextlib import ExitStack
import csv
import json
from pathlib import Path

import numpy as np
from mani_skill.utils.structs import Pose
import torch

from . import furniture
from .receiving_probe import at_point, attempt, hold, report, scene
from .review import evidence_directory
from .verify_boundaries import outline


def run(profile):
    with (evidence_directory("furniture") / "operator_points.csv").open() as handle:
        centre = {r["stage"]: json.loads(r["point_json"]) for r in csv.DictReader(handle) if r["case"] == "center"}
    rows = []
    with ExitStack() as stack:
        lay = scene(stack, "furniture", profile, "LayFlatPanel")
        insert = scene(stack, "furniture", profile, "InsertRail")
        source = lay.unwrapped
        for label, xy, angle in (("table edge", [.35, 1.189], 0), ("table edge", [.35, 1.189], 90),
                                 ("beside panel", [-.02, .055], 0), ("beside panel", [-.02, .055], 90)):
            at_point(lay, centre["LayFlatPanel"], 17)
            at_point(insert, centre["InsertRail"], 17)
            rail, panel = source.rail, source.panel
            panel.set_pose(Pose.create_from_pq(p=[*furniture.CENTER, furniture.lay.PANEL_HALF[2]], q=[1., 0., 0., 0.]))
            zero = torch.zeros_like(panel.get_linear_velocity())
            panel.set_linear_velocity(zero)
            panel.set_angular_velocity(zero)
            rail.set_pose(Pose.create_from_pq(p=[*xy, .006], q=[1., 0., 0., 0.]))
            rail.set_root_linear_velocity(zero)
            rail.set_root_angular_velocity(zero)
            rail.set_qpos(torch.full_like(rail.get_qpos(), np.radians(angle)))
            rail.set_qvel(torch.zeros_like(rail.get_qvel()))
            for _ in range(10):
                if hold(lay)["success"].item():
                    break
            shapes = {link.name: [type(s).__name__ for s in link._objs[0].get_collision_shapes()] for link in rail.links}
            actual = outline(rail, 0)
            if label == "table edge":
                margin = furniture.TABLE[1][1] - actual[:, 1].max()
            else:
                margin = actual[:, 1].min() - (furniture.CENTER[1] + furniture.PANEL[1])
            measured = dict(xyz_wxyz=rail.pose.raw_pose[0].tolist(), joint_deg=np.rad2deg(rail.get_qpos()[0].tolist()).tolist(),
                            signed_gap_m=float(margin), collision_shapes=shapes)
            expected = angle == 0
            row = attempt(source, insert, f"{label}, wing at {angle} degrees", expected, "Loose rail", measured)
            row["passed"] = row["passed"] and bool((margin > 0) == expected)
            rows.append(dict(profile=profile, **row))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    raise SystemExit(report(args.output, [r for p in ("wide", "rectangular") for r in run(p)]))
