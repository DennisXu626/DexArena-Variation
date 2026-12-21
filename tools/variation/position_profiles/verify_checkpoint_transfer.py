"""Restore native-success donors into fresh scenes and challenge the snapshot binding."""
import argparse
from contextlib import ExitStack
from copy import deepcopy
import csv
from importlib import import_module
from io import BytesIO
import json
from pathlib import Path

from mani_skill.utils.structs import Pose
import torch

from tools.variation.position_profiles.receiving_probe import at_point, hold, report, scene
from tools.variation.position_profiles.review import evidence_directory


def transfer(source, target):
    dest = target.unwrapped
    state = dest.get_state().clone()
    records = deepcopy(dest.profile_records)
    stream = dict(dest._profile_streams)
    try:
        source.transfer_to(target)
    except ValueError as exc:
        return dict(accepted=False, reason=str(exc), receiver_preserved=torch.equal(state, dest.get_state())
                    and records == dest.profile_records and stream == dest._profile_streams)
    return dict(accepted=True)


def fixture(family, mode, baseline):
    spec = import_module("tools.variation.position_profiles." + family)
    first, second = list(spec.STAGES)[:2]
    with (evidence_directory(family) / "operator_points.csv").open() as f:
        points = {r["stage"]: json.loads(r["point_json"]) for r in csv.DictReader(f) if r["case"] == "center"}
    with ExitStack() as stack:
        donor, resume, target = [scene(stack, family, mode, s) for s in (first, first, second)]
        b, other = donor.unwrapped, resume.unwrapped
        at_point(donor, points[first], 17)
        at_point(target, points[second], 17)
        at_point(resume, points[first], 23)
        actor = b.panel if family == "furniture" else b.bolt
        xyz = [*spec.CENTER, spec.lay.PANEL_HALF[2]] if family == "furniture" else [-.120, 0., b.bolt_height / 2]
        actor.set_pose(Pose.create_from_pq(p=xyz, q=[1., 0., 0., 0.]))
        zero = torch.zeros_like(actor.get_linear_velocity())
        actor.set_linear_velocity(zero)
        actor.set_angular_velocity(zero)
        for step in range(1, 17):
            if bool(hold(donor)["success"].item()):
                break
        else:
            raise RuntimeError("Fixture did not reach native success")
        first_transfer = transfer(b, target)
        snap = {"env_states": deepcopy(b.get_state_dict())} if baseline else b.get_profile_checkpoint()
        serialized = BytesIO()
        torch.save(snap, serialized)
        serialized.seek(0)
        snap = torch.load(serialized, map_location="cpu", weights_only=True)
        record = deepcopy(b.profile_records[0])
        stream = dict(b._profile_streams)
        rows = []
        for label in ("verified", "raw"):
            at_point(target, points[second], 17)
            data = deepcopy(snap) if label == "verified" else {"env_states": deepcopy(snap["env_states"])}
            _, info = resume.reset(options={"reset_to_env_states": data})
            record_matched = other.profile_records.get(0) == record and info.get("profile_layout", {}).get("0") == record
            immediately = transfer(other, target)
            success = bool(hold(resume)["success"].item())
            following = transfer(other, target)
            if label == "verified":
                passed = (record_matched and stream == other._profile_streams and not immediately["accepted"]
                          and immediately["receiver_preserved"] and "native success" in immediately["reason"]
                          and following["accepted"])
            else:
                passed = (not record_matched and not immediately["accepted"] and immediately["receiver_preserved"]
                          and not following["accepted"] and following["receiver_preserved"]
                          and "position record" in following["reason"])
            rows.append(dict(profile=mode, case=label, initial_success_step=step, initial_transfer=first_transfer,
                             record_matched=record_matched, immediately=immediately, success_next_step=success,
                             next_step=following, passed=passed and success and first_transfer["accepted"]))
        if not baseline:
            for label in ("wrong-state", "wrong-record", "wrong-stream", "wrong-profile"):
                data = deepcopy(snap)
                if label == "wrong-state":
                    name = next(iter(data["env_states"]["actors"]))
                    data["env_states"]["actors"][name][0, 0] += .01
                elif label == "wrong-record":
                    data["profile_checkpoint"]["rows"][0]["record"]["seed"] += 1
                elif label == "wrong-stream":
                    data["profile_checkpoint"]["rows"][0]["stream"][1] += 1
                else:
                    data["profile_checkpoint"]["profile"] = "wide" if mode == "rectangular" else "rectangular"
                before = other.get_state().clone()
                records = deepcopy(other.profile_records)
                streams = dict(other._profile_streams)
                elapsed = other.elapsed_steps.clone()
                try:
                    resume.reset(options={"reset_to_env_states": data})
                except ValueError as exc:
                    reason = str(exc)
                else:
                    reason = ""
                intact = (torch.equal(before, other.get_state()) and torch.equal(elapsed, other.elapsed_steps)
                          and records == other.profile_records and streams == other._profile_streams)
                rows.append(dict(profile=mode, case=label, reason=reason, scene_preserved=intact,
                                 passed=bool("checkpoint" in reason and intact)))
        return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("family", choices=("furniture", "nut_bolt"))
    p.add_argument("output", type=Path)
    p.add_argument("--baseline", action="store_true", help="Exercise the legacy state-only path on a prior revision")
    a = p.parse_args()
    rows = [row for mode in ("wide", "rectangular") for row in fixture(a.family, mode, a.baseline)]
    raise SystemExit(report(a.output, rows))
