"""Play the two frozen outer-strip laptop actions at five Y coordinates."""
import argparse
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path

import gymnasium as gym
import numpy as np
import torch

from . import register
from .review import evidence_directory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    d = evidence_directory("office")
    manifest = json.loads((d / "actions.json").read_text())
    assert sha256((d / "actions.npz").read_bytes()).hexdigest() == manifest["actions_sha256"]
    uid = register("office", "wide", "OpenLaptop")
    rows = []
    with np.load(d / "actions.npz", allow_pickle=False) as tapes:
        for name in ("outer-plus", "outer-minus"):
            case = manifest["cases"][name][0]
            for v in (0., .25, .5, .75, 1.):
                with closing(gym.make(uid, sim_backend="physx_cpu", render_backend="none", obs_mode="state",
                                      reconfiguration_freq=0, control_mode="pd_joint_pos")) as env:
                    point = dict(case["point"], laptop_uv=[1., v])
                    _, info = env.reset(seed=case["seed"], options={"profile_layout": {"0": point}})
                    reset = info["profile_layout"]["0"]
                    first, peak = None, 0
                    for step, action in enumerate(tapes[case["tape"]], 1):
                        *_, info = env.step(torch.from_numpy(action[None]))
                        peak = max(peak, float(info["opening_angle_deg"][0]))
                        if info["success"].item() and first is None:
                            first = step
                    rows.append(dict(uid=uid, seed=case["seed"], request=point, poses=reset["poses_xyz_wxyz"],
                                     tape=case["tape"], steps=step, peak_angle_deg=peak,
                                     first_success=first, final_success=bool(info["success"].item())))
    args.output.write_text(json.dumps(rows, indent=2) + "\n")
    print("Frozen action terminal successes", sum(r["final_success"] for r in rows), "/", len(rows))
    controls = [r for r in rows if r["request"]["laptop_uv"][1] == .5]
    return int(not all(r["final_success"] for r in controls))


if __name__ == "__main__":
    raise SystemExit(main())
