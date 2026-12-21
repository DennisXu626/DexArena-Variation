"""Challenge the live aspiration-to-dispense handoff using a frozen native action."""
import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path

from mani_skill.utils.structs import Pose
import numpy as np
import torch

from tools.variation.position_profiles.pipette import tube_guide_margins
from tools.variation.position_profiles.receiving_probe import at_point, attempt, report, scene
from tools.variation.position_profiles.review import evidence_directory
from tasks.pipette_transfer import pipette_transfer_long as native


def shift(actor, offset):
    p = actor.pose.p + actor.pose.p.new_tensor(offset)
    actor.set_pose(Pose.create_from_pq(p=p, q=actor.pose.q))


def run(profile, trials, tape):
    rows = []
    for case in ("parked", "off-stand", "parked-at-597", "off-stand-at-597", "tube-out", "linear-motion", "angular-motion", "plunger-down", "hand-at-body"):
        with ExitStack() as stack:
            donor, target = [scene(stack, "pipette", profile, trial["stage"]) for trial in trials]
            for env, trial in zip((donor, target), trials):
                at_point(env, trial["point"], trial["seed"])
            b = donor.unwrapped
            actions = tape[:597] if case.endswith("-at-597") else tape
            for step, action in enumerate(actions, 1):
                if step == len(actions) and case.startswith("off-stand"):
                    shift(b.pipette, [.18, 0., 0.])
                if step == len(actions) and case == "tube-out":
                    shift(b.test_tube, [.05, 0., 0.])
                *_, info = donor.step(torch.from_numpy(action[None]))
            if case == "linear-motion":
                b.pipette.set_root_linear_velocity(b.pipette.pose.p.new_tensor([[.2, 0., 0.]]))
            if case == "angular-motion":
                b.pipette.set_root_angular_velocity(b.pipette.pose.p.new_tensor([[0., 0., .5]]))
            if case == "plunger-down":
                b.pipette.set_qpos(torch.full_like(b.pipette.get_qpos(), b.cfg.plunger_upper))
            if case == "hand-at-body":
                tcp, _ = native._hand_tcps(b)
                shift(b.agent.robot, (b.pipette.pose.p - tcp)[0].tolist())
            tcp, _ = native._hand_tcps(b)
            observed = dict(
                terminal_step=step, stepped_native_success=bool(info["success"].item()),
                stepped_native_returned=bool(info["pipette_returned"].item()),
                stand_distance_m=float((b.pipette.pose.p[:, :2] - b.pipette_stand.pose.p[:, :2]).norm()),
                linear_m_s=float(b.pipette.root_linear_velocity.norm()),
                angular_rad_s=float(b.pipette.root_angular_velocity.norm()),
                hand_distance_m=float(native._point_to_segment_dist(tcp, b.pipette.pose, native.PIPETTE_BODY_SEGMENT_LOCAL)),
                plunger_m=float(b.pipette.get_qpos()[0, 0]), tube_guides=tube_guide_margins(b),
            )
            before = b.get_state().clone()
            row = attempt(b, target, case, case.startswith("parked"), "Test tube" if case == "tube-out" else "Pipette", observed)
            row["donor_preserved"] = torch.equal(before, b.get_state())
            row["passed"] &= (row["donor_preserved"] and observed["stepped_native_success"]
                              and all(observed["tube_guides"]) == (case != "tube-out"))
            if case.startswith("off-stand"):
                row["passed"] &= not observed["stepped_native_returned"] and observed["stand_distance_m"] > b.cfg.pipette_return_radius
            if case.startswith("parked"):
                row["passed"] &= observed["stepped_native_returned"] and observed["stand_distance_m"] < b.cfg.pipette_return_radius
            if case == "hand-at-body":
                row["passed"] &= observed["hand_distance_m"] < native.HAND_ON_OBJECT_DIST
            if case == "plunger-down":
                row["passed"] &= observed["plunger_m"] > b.cfg.plunger_upper * native.PLUNGER_RELEASED_FRAC
            rows.append(dict(profile=profile, **row))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    directory = evidence_directory("pipette")
    manifest = json.loads((directory / "actions.json").read_bytes())
    trials = manifest["cases"]["northwest"]
    assert sha256((directory / "actions.npz").read_bytes()).hexdigest() == manifest["actions_sha256"]
    with np.load(directory / "actions.npz", allow_pickle=False) as archive:
        tape = archive[trials[0]["tape"]]
    rows = [row for profile in ("wide", "rectangular") for row in run(profile, trials, tape)]
    raise SystemExit(report(args.output, rows))
