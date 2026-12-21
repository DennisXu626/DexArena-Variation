"""Separate current tube guidance at transfer from the history of the frozen northwest action."""
import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path

from mani_skill.utils.structs import Pose
import numpy as np
import torch

from .pipette import tube_guide_margins
from .receiving_probe import at_point, attempt, report, scene
from .review import evidence_directory


def displaced(tube, metres):
    position = tube.pose.p.clone()
    position[:, 0] += metres
    tube.set_pose(Pose.create_from_pq(p=position, q=tube.pose.q))


def probes(profile, trials, tape):
    rows = []
    for label in ("guided", "exit-and-return", "exit-at-transfer"):
        with ExitStack() as stack:
            donor, target = [scene(stack, "pipette", profile, t["stage"]) for t in trials]
            b = donor.unwrapped
            for env, trial in zip((donor, target), trials):
                at_point(env, trial["point"], trial["seed"])
            first_exit = None
            for step, action in enumerate(tape, 1):
                if label == "exit-at-transfer" and step == len(tape):
                    displaced(b.test_tube, .05)
                *_, info = donor.step(torch.from_numpy(action[None]))
                if label == "exit-and-return" and step == 100:
                    original = b.test_tube.pose.raw_pose.clone()
                    displaced(b.test_tube, .05)
                axis, wall = tube_guide_margins(b)
                if not (axis and wall) and first_exit is None:
                    first_exit = step
                if label == "exit-and-return" and step == 100:
                    b.test_tube.set_pose(Pose.create_from_pq(p=original[:, :3], q=original[:, 3:]))
            observed = dict(xyz_wxyz=b.test_tube.pose.raw_pose[0].tolist(), guide_at_transfer=[axis, wall],
                            native_terminal=bool(info["success"].item()), first_guide_failure=first_exit,
                            all_frames_guided=first_exit is None, frames=step)
            row = attempt(b, target, label, label != "exit-at-transfer", "Test tube", observed)
            row["passed"] &= (observed["native_terminal"] and all((axis, wall)) == (label != "exit-at-transfer")
                              and first_exit == {"guided": None, "exit-and-return": 100, "exit-at-transfer": len(tape)}[label])
            rows.append(dict(profile=profile, **row))
            if label == "guided":
                for offset, expect in ((.00235, True), (.00275, False)):
                    at_point(target, trials[1]["point"], trials[1]["seed"])
                    local = Pose.create_from_pq(p=[offset, 0., .003], q=[1., 0., 0., 0.])
                    b.test_tube.set_pose(b.tube_rack.pose * local)
                    axis, wall = tube_guide_margins(b)
                    observed = dict(xyz_wxyz=b.test_tube.pose.raw_pose[0].tolist(), guide_at_transfer=[axis, wall],
                                    offset_m=offset, measurement_scope="controlled pose after terminal native success")
                    row = attempt(b, target, f"upright offset {offset*1000:.2f} mm", expect, "Test tube", observed)
                    row["passed"] &= axis and wall == expect
                    rows.append(dict(profile=profile, **row))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    d = evidence_directory("pipette")
    manifest = json.loads((d / "actions.json").read_text())
    trials = manifest["cases"]["northwest"]
    if sha256((d / "actions.npz").read_bytes()).hexdigest() != manifest["actions_sha256"]:
        raise ValueError("Action archive hash differs")
    with np.load(d / "actions.npz", allow_pickle=False) as archive:
        rows = [r for p in ("wide", "rectangular") for r in probes(p, trials, archive[trials[0]["tape"]])]
    raise SystemExit(report(args.output, rows))
