"""Compare flat and structured public writes with the same physical state and task latch."""
import argparse
from contextlib import closing
from copy import deepcopy
from importlib import import_module
import json
from pathlib import Path

import gymnasium as gym
from mani_skill.utils import common
import torch

from tools.variation.position_profiles import register


def run(family, profile, stage):
    uid = register(family, profile, stage)
    with closing(gym.make(uid, sim_backend="physx_cpu", num_envs=1, render_backend="none",
                          obs_mode="state", control_mode="pd_joint_pos", reconfiguration_freq=0)) as env:
        base = env.unwrapped
        env.reset(seed=17)
        original = deepcopy(base.get_state_dict())
        physical = {k: original[k] for k in ("actors", "articulations")}
        cases = {"physical-only": physical, "complete": deepcopy(original)}
        name = next((k for k in original if k.endswith("_task_state")), None)
        if name:
            column = 4 if family == "nut_bolt" else 1 if family == "pipette" else 0
            cases["complete"][name][:, column] = 1 - original[name][:, column]
            for width in {"nut_bolt": (19, 20, 22), "pipette": (4,)}.get(family, ()):
                cases[f"legacy-{width}"] = {**cases["complete"], name: cases["complete"][name][:, :width]}
        rows = []
        for case, state in cases.items():
            base.set_state_dict(deepcopy(original))
            base.set_state_dict(deepcopy(state))
            target = base.get_state().clone()
            base.set_state_dict(deepcopy(original))
            flat = common.flatten_state_dict(state, use_torch=True)
            base.set_state(flat)
            actual = base.get_state()
            error = float((actual - target).abs().max().item())
            rows.append(dict(stage=stage, profile=profile, case=case, fields=flat.shape[1], task_channel=name,
                             max_state_error=error, passed=error <= 2e-5))
        env.reset(seed=5)
        before = base.get_state().clone()
        record = deepcopy(base.profile_records)
        stream = dict(base._profile_streams)
        elapsed = base.elapsed_steps.clone()
        damaged = torch.cat((before, torch.zeros_like(before[:, :1])), dim=1)
        try:
            env.reset(options={"reset_to_env_states": {"env_states": damaged}})
        except ValueError as exc:
            reason = str(exc)
        else:
            reason = ""
        intact = (torch.equal(before, base.get_state()) and record == base.profile_records and
                  stream == base._profile_streams and torch.equal(elapsed, base.elapsed_steps))
        rows.append(dict(stage=stage, profile=profile, case="extra-field", fields=damaged.shape[1],
                         refused=bool(reason), reason=reason, scene_preserved=intact, passed=bool(reason and intact)))
        return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    spec = import_module("tools.variation.position_profiles." + args.family)
    controls = [r for stage in spec.STAGES for profile in ("wide", "rectangular")
                for r in run(args.family, profile, stage)]
    args.output.write_text(json.dumps(controls, indent=2) + "\n", encoding="utf-8")
    passed = sum(r["passed"] for r in controls)
    print(f"Flat state controls {passed}/{len(controls)}")
    raise SystemExit(passed != len(controls))
