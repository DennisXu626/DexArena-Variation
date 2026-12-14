"""Read the previous public reference and 24 native workspace resets for each boundary sheet."""
import argparse
from contextlib import closing
from importlib import import_module
import json
from pathlib import Path

import gymnasium as gym

from . import families
from .verify_boundaries import GROUPS, KW, xy_heading


def read(base, stage):
    rows = {}
    for role, names in GROUPS[stage].items():
        actor = getattr(base, names[0], None)
        if actor is None and hasattr(base, "_workspace_neighbours"):
            choices = base._workspace_neighbours.devices.get(role)
            actor = None if choices is None else choices[0]
        if actor is not None:
            xy, yaw = xy_heading(actor.pose.raw_pose[0].tolist(), role == "bolt")
            rows[role] = [*xy.tolist(), yaw]
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=families())
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    spec = import_module("tools.variation.position_profiles." + args.family)
    result = {}
    for stage, uid in spec.STAGES.items():
        with closing(gym.make(uid, position_workspace=spec.workspace_mode(stage), **KW)) as env:
            point = "reference"
            if args.family == "office":
                role = spec.ACTIVE[stage]
                xy = {"laptop": [-.01, -.155], "keyboard": [-.142, .395], "mouse": [-.22, -.622]}[role]
                point = {role + "_xy_m": xy, role + "_yaw_offset_deg": 0}
            options = {"workspace_placement": {"0": point}}
            env.reset(seed=717, options=options)
            row = dict(uid=uid, seed=717, position_workspace=spec.workspace_mode(stage),
                       options=options, reference=read(env.unwrapped, stage), samples=[])
            for seed in range(24):
                env.reset(seed=seed)
                row["samples"].append(dict(seed=seed, poses=read(env.unwrapped, stage)))
            result[stage] = row
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print("Reference resets", len(result), "/", len(spec.STAGES), "sampled native resets",
          sum(len(r["samples"]) for r in result.values()), "/", 24 * len(spec.STAGES))


if __name__ == "__main__":
    main()
