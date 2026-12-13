"""Complete the first two actions, then perturb the measured rail or threaded nut at the second handoff."""
import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path

from mani_skill.utils.structs import Pose
import numpy as np
import torch

from .receiving_probe import at_point, attempt, report, scene
from .review import evidence_directory


def controls(family, profile, stages, archive):
    with ExitStack() as stack:
        lay, seat, turn = [scene(stack, family, profile, t["stage"]) for t in stages]
        for env, trial in zip((lay, seat, turn), stages):
            at_point(env, trial["point"], trial["seed"])
        for i, (env, trial) in enumerate(zip((lay, seat), stages)):
            if i:
                lay.unwrapped.transfer_to(seat)
            for command in archive[trial["tape"]]:
                *_, info = env.step(torch.from_numpy(command[None]))
            if not info["success"].item():
                raise RuntimeError("Required donor action did not reach native success")
        source = seat.unwrapped
        actor = source.rail if family == "furniture" else source.threaded_nut
        expected = "Measured rail" if family == "furniture" else "Engaged nut"
        rows = []
        for label in ("seated", "lifted-after-success"):
            at_point(turn, stages[2]["point"], stages[2]["seed"])
            if label.startswith("lifted"):
                p = actor.pose.p.clone()
                p[:, 2] += .05
                actor.set_pose(Pose.create_from_pq(p=p, q=actor.pose.q))
            row = attempt(source, turn, label, label == "seated", expected, dict(xyz_wxyz=actor.pose.raw_pose[0].tolist()))
            rows.append(dict(profile=profile, **row))
        return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=("furniture", "nut_bolt"))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    d = evidence_directory(args.family)
    manifest = json.loads((d / "actions.json").read_text())
    if sha256((d / "actions.npz").read_bytes()).hexdigest() != manifest["actions_sha256"]:
        raise ValueError("Action archive differs")
    with np.load(d / "actions.npz", allow_pickle=False) as archive:
        rows = [r for p in ("wide", "rectangular") for r in controls(args.family, p, manifest["cases"]["representative"], archive)]
    raise SystemExit(report(args.output, rows))
