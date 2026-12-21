"""Replay sampled Long gun inclinations and challenge the parked collision rim."""
import argparse
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path

import gymnasium as gym

from . import register
from .review_angles import state
from .review_points import check
from .support_audit import check_support


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    uid = register("pipette", "rectangular", "Long")
    options = dict(num_envs=1, sim_backend="physx_cpu", render_backend="none", obs_mode="state",
                   control_mode="pd_joint_pos", reconfiguration_freq=0)
    results = []
    with closing(gym.make(uid, **options)) as env:
        for seed in range(717, 729):
            layout = env.reset(seed=seed)[1]["profile_layout"]["0"]["layout"]
            row = check(env, "pipette", "Long", "random-replay", seed, deepcopy(layout))
            if not row["passed"]:
                raise AssertionError(row)
            row["reset_state"] = state(env.unwrapped)
            observed = check_support("pipette", row)["pipette"]
            controls = {}
            for offset in (-.11, .11):
                altered = deepcopy(row)
                altered["reset_state"]["geometry"]["pipette"]["bottom_z_mm"] += offset
                try:
                    check_support("pipette", altered)
                except ValueError as error:
                    if str(error) != "Invalid collision height for pipette":
                        raise
                    controls[str(offset)] = str(error)
                else:
                    raise AssertionError((seed, offset))
            results.append(dict(row=row, rim=observed, rejected_offsets_mm=controls))
            print(seed, observed["bottom_error_mm"])
    data = dict(uid=uid, constructor=options, checks=results)
    args.output.write_bytes((json.dumps(data, allow_nan=False, separators=(",", ":")) + "\n").encode())


if __name__ == "__main__":
    main()
