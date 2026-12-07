"""Replay the native aspiration tape and challenge the phase boundary with a real later press."""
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


def run(profile, tape, layout):
    with ExitStack() as stack:
        donor = scene(stack, "pipette", profile, "AspirateLiquid")
        target = scene(stack, "pipette", profile, "DispenseLiquid")
        for env in (donor, target):
            at_point(env, layout, 1917)
        for command in tape:
            *_, info = donor.step(torch.as_tensor(command[None]))
        b = donor.unwrapped
        def measure(info):
            return dict(stage=int(info["stage"].item()), first=bool(info["first_press"].item()),
                        second=bool(info["second_press"].item()), parked=bool(info["pipette_returned"].item()),
                        guided=all(tube_guide_margins(b)))
        normal = attempt(b, target, "completed-aspiration", True, "", measure(info))
        receiving = target.unwrapped.get_info()
        normal["receiver"] = dict(step=int(target.unwrapped.elapsed_steps.item()), **{
            key: receiving[key].item() for key in ("stage", "second_press", "success")})
        normal["passed"] &= normal["receiver"] == dict(step=0, stage=1, second_press=False, success=False)
        at_point(target, layout, 1917)

        # Move the tool over the tube and drive the plunger, then restore its
        # parked pose. Only native steps can advance the donor evaluator here.
        pipette = b.pipette
        parked = [v.clone() for v in (pipette.pose.p, pipette.pose.q, pipette.root_linear_velocity,
                                      pipette.root_angular_velocity, pipette.qpos, pipette.qvel)]
        def place(position, rotation, linear, angular, qpos, qvel):
            pipette.set_pose(Pose.create_from_pq(p=position, q=rotation))
            pipette.set_root_linear_velocity(linear)
            pipette.set_root_angular_velocity(angular)
            pipette.set_qpos(qpos)
            pipette.set_qvel(qvel)

        xyz = b.test_tube.pose.p.clone()
        xyz[:, 2] += .225 + b.cfg.tube_h * .65
        vertical = torch.zeros_like(parked[1])
        vertical[:, 0] = 1
        place(xyz, vertical, torch.zeros_like(parked[2]), torch.zeros_like(parked[3]),
              torch.full_like(parked[4], b.cfg.plunger_upper), torch.zeros_like(parked[5]))
        pipette.set_qf(torch.full_like(pipette.qpos, 1.30))
        action = torch.as_tensor(tape[-1][None])
        *_, contact = donor.step(action)
        pipette.set_qf(torch.zeros_like(pipette.qpos))
        place(*parked)
        for _ in range(8):
            *_, info = donor.step(action)
            if info["pipette_returned"].item() and all(tube_guide_margins(b)):
                break
        late = attempt(b, target, "already-dispensed", False, "Pipette transfer requires", measure(info))
        late["native_tube_press"] = bool(contact["tip_in_tube"].item() and contact["second_press"].item())
        late["passed"] &= late["native_tube_press"] and late["observed"] == dict(
            stage=3, first=True, second=True, parked=True, guided=True)
        return [dict(profile=profile, **row) for row in (normal, late)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--profile", choices=("rectangular", "wide"), required=True)
    args = parser.parse_args()
    folder = evidence_directory("pipette").parents[1] / "evidence/pipette_workspace/boundary-review/followup"
    manifest = json.loads((folder / "cold-replay.json").read_bytes())
    archive = next(p for p in folder.glob("*.npz") if sha256(p.read_bytes()).hexdigest() == manifest["actions_sha256"])
    with np.load(archive, allow_pickle=False) as tapes:
        rows = run(args.profile, tapes["AspirateLiquid"], manifest["layout"])
    raise SystemExit(report(args.output, rows))
