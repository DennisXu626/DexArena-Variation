"""Exercise the Long appearance guard and all three supported reset hooks."""
import argparse
from contextlib import closing
import json
from pathlib import Path

import gymnasium as gym

from . import register
from .nut_bolt import STAGES


def probe(uid, stage, options, enabled):
    config = dict(enabled=enabled, scheme_id="variant_1")
    try:
        env = gym.make(uid, **options, nut_bolt_appearance=config)
    except ValueError as error:
        if not (enabled and stage == "Long" and "three short tasks only" in str(error)):
            raise
        return dict(config=config, accepted=False, error=str(error))
    with closing(env):
        if enabled and stage == "Long":
            raise AssertionError(f"{uid} accepted unsupported appearance")
        obj = env.unwrapped._nut_bolt_appearance
        before = len(obj.records) if obj else 0
        env.reset(seed=717)
        after = len(obj.records) if obj else 0
        if (obj is not None) != enabled or after - before != int(enabled):
            raise AssertionError((uid, enabled, before, after))
        return dict(config=config, accepted=True, records_before=before, records_after=after,
                    episodes=list(obj.episodes) if obj else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    options = dict(num_envs=1, sim_backend="physx_cpu", render_backend="sapien_cpu",
                   obs_mode="state", control_mode="pd_joint_pos", reconfiguration_freq=0)
    results = {}
    for stage, native in STAGES.items():
        for uid in (native, register("nut_bolt", "rectangular", stage)):
            results[uid] = [probe(uid, stage, options, on) for on in (False, True)]
            print(uid, "OK", flush=True)
    data = dict(constructor=options, seed=717, results=results)
    args.output.write_bytes((json.dumps(data, indent=2) + "\n").encode())


if __name__ == "__main__":
    main()
