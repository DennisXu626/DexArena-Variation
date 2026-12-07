"""Measure partial overrides, discrete selectors and fixed replay at real Gym resets."""
import argparse
from contextlib import closing
from copy import deepcopy
from importlib import import_module
import json
from pathlib import Path

import gymnasium as gym

from . import families, register
from .verify import snapshot


def measure(env, request=None, seed=None):
    options = {} if request is None else {"profile_layout": {"0": request}}
    obs, info = env.reset(seed=seed, options=options)
    row = info["profile_layout"]["0"]
    return {k: row[k] for k in ("mode", "draw_index", "native_reset_seed", "coordinates", "poses_xyz_wxyz")} | {
        "state": snapshot(env.unwrapped, obs, 0)}


def cases(family, stage, profile):
    if family == "nut_bolt":
        if stage == "TurnNut":
            yield {"donor_index": 0}
        else:
            yield {("bolt_uv" if stage == "PickBolt" else "axis_uv"): [.5, .5]}
        if stage != "PickBolt":
            point = {"axis_uv": [.5, .5]}
            if stage == "SeatNut":
                point["nut_uv"] = [.5, .5]
            yield point
    else:
        yield {"furniture": {"rack_uv": [.5, .5]}, "office": {"laptop_uv": [.5, .5]},
               "pipette": {"stand_yaw_deg": 90}}[family]
    if profile == "wide":
        if family in ("pipette", "furniture"):
            component = "joint_cell" if family == "pipette" else "native_cell"
            yield {"component": component}
            yield {"component": component, "cell": 0}
        if stage == "OpenLaptop":
            yield {"component": "outer", "laptop_uv": [.5, .5]}


def check(env, point):
    env.reset(seed=17)
    free = [measure(env) for _ in range(3)]
    env.reset(seed=17)
    partial = [measure(env, point) for _ in range(3)]
    fixed = [measure(env, partial[0]["coordinates"], partial[0]["native_reset_seed"]) for _ in range(2)]
    base = env.unwrapped
    streams, records = base._profile_streams.copy(), deepcopy(base.profile_records)
    state = base.get_state().clone()
    try:
        env.reset(options={"profile_layout": {"0": {"unknown_coordinate": 0}}})
    except ValueError as exc:
        rollback = (streams == base._profile_streams and records == base.profile_records and
                    bool((state == base.get_state()).all()))
        reason = str(exc)
    else:
        rollback, reason = False, "accepted"
    def unique(rows, key):
        return len({json.dumps(r[key], sort_keys=True) for r in rows})
    counts = {name: {k: unique(rows, k) for k in ("draw_index", "native_reset_seed", "coordinates", "poses_xyz_wxyz")}
              for name, rows in (("partial", partial), ("free", free), ("fixed", fixed))}
    # Two discrete headings can repeat; advancing a stream is observable even in a repeated category.
    replayed = all(x["state"] == partial[0]["state"] for x in fixed)
    retained = all(all(r["coordinates"][k] == v for k, v in point.items()) for r in partial)
    passed = (rollback and retained and replayed and all(r["mode"] == "partial" for r in partial) and
              all(r["mode"] == "fixed" for r in fixed) and counts["partial"]["draw_index"] == 3 and
              counts["partial"]["native_reset_seed"] == 3 and counts["free"]["coordinates"] == 3 and
              (point.get("component") == "outer" or counts["partial"]["coordinates"] > 1))
    return dict(request=point, partial=partial, free=free, fixed=fixed, unique=counts, retained=retained,
                fixed_replayed=replayed, rejected_request=reason, rolled_back=rollback, passed=passed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=families())
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows = []
    for stage in import_module("tools.variation.position_profiles." + args.family).STAGES:
        for profile in ("wide", "rectangular"):
            uid = register(args.family, profile, stage)
            with closing(gym.make(uid, sim_backend="physx_cpu", render_backend="none", obs_mode="state",
                                  control_mode="pd_joint_pos", reconfiguration_freq=0)) as env:
                for point in cases(args.family, stage, profile):
                    rows.append(dict(stage=stage, profile=profile, uid=uid, **check(env, point)))
    args.output.write_text(json.dumps(rows, indent=2) + "\n")
    passed = sum(r["passed"] for r in rows)
    print("Partial request / fixed replay / rejection controls", passed, "/", len(rows))
    return int(passed != len(rows))


if __name__ == "__main__":
    raise SystemExit(main())
