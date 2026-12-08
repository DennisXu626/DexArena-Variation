"""Evaluate the two frozen opening actions across the outer edge and guard each known success."""
import argparse
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path

import gymnasium as gym
import numpy as np
import sapien
import torch

from . import register
from .review import evidence_directory


# Seed 17 and this archive define the four previously observed terminal successes.
ARCHIVE_SHA = "1cba4f86c89f35b4843f93f62595f1f6f41c858eb4b8a072449a72f5ba5e9024"
PROTECTED = {(30, 0.), (30, .25), (30, .5), (-30, .5)}
Y_SAMPLES = (0., .25, .5, .75, 1.)


def failures(rows):
    successes = {(r["heading_deg"], r["v"]) for r in rows if r["final_success"]}
    return sorted(PROTECTED - successes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    d = evidence_directory("office")
    manifest = json.loads((d / "actions.json").read_text())
    binding = sha256(Path(sapien.pysapien.__file__).read_bytes()).hexdigest()
    archive = d / "actions.npz"
    if sha256(archive.read_bytes()).hexdigest() != ARCHIVE_SHA or manifest["actions_sha256"] != ARCHIVE_SHA:
        raise ValueError("Outer-edge action archive differs from the reviewed fixture")
    uid = register("office", "wide", "OpenLaptop")
    rows = []
    with np.load(archive, allow_pickle=False) as tapes:
        for name, heading in (("outer-plus", 30), ("outer-minus", -30)):
            case = manifest["cases"][name][0]
            if case["seed"] != 17 or case["point"]["laptop_yaw_deg"] != heading:
                raise ValueError("Outer-edge request differs from the reviewed fixture")
            for v in Y_SAMPLES:
                with closing(gym.make(uid, sim_backend="physx_cpu", render_backend="none", obs_mode="state",
                                      reconfiguration_freq=0, control_mode="pd_joint_pos")) as env:
                    point = dict(case["point"], laptop_uv=[1., v])
                    _, info = env.reset(seed=17, options={"profile_layout": {"0": point}})
                    reset = info["profile_layout"]["0"]
                    first, peak = None, 0.
                    actions = tapes[case["tape"]]
                    # Observe a real prefix ending before the terminal hold matures.
                    prefix_steps = len(actions) - 12
                    for step, action in enumerate(actions, 1):
                        *_, info = env.step(torch.from_numpy(action[None]))
                        angle = float(info["opening_angle_deg"][0])
                        success = bool(info["success"].item())
                        peak = max(peak, angle)
                        if success and first is None:
                            first = step
                        if step == prefix_steps:
                            prefix = dict(steps=step, angle_deg=angle, final_success=success)
                    rows.append(dict(uid=uid, seed=17, request=point, poses=reset["poses_xyz_wxyz"],
                                     heading_deg=heading, v=v, required=(heading, v) in PROTECTED,
                                     tape=case["tape"], steps=step, peak_angle_deg=peak, final_angle_deg=angle,
                                     first_success=first, final_success=success, truncated_prefix=prefix))
    missing = failures(rows)
    controls = []
    for i, row in enumerate(rows):
        point = (row["heading_deg"], row["v"])
        if point in PROTECTED:
            varied = rows.copy()
            varied[i] = {**row, **row["truncated_prefix"]}
            detected = failures(varied)
            controls.append(dict(point=point, failed_points=detected, decision_exit=int(bool(detected)),
                                 passed=detected == [point]))
    passed = not missing and len(controls) == len(PROTECTED) and all(c["passed"] for c in controls)
    args.output.write_text(json.dumps(dict(rows=rows, missing=missing, hold_controls=controls, passed=passed,
                                           actions_sha256=ARCHIVE_SHA, sdk_sha256=binding), indent=2) + "\n")
    print("Frozen terminal successes", sum(r["final_success"] for r in rows), "/", len(rows))
    print("Protected points", len(PROTECTED) - len(missing), "/", len(PROTECTED),
          "truncated hold controls", sum(c["passed"] for c in controls), "/", len(controls))
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
