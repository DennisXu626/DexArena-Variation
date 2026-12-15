"""Compare full, single-environment Gym state restores with each PR's native stage."""
from contextlib import closing
from copy import deepcopy
from importlib import import_module
import json
import sys

import gymnasium as gym
import torch

import argparse
from pathlib import Path
from tools.variation.position_profiles import families, register


def hold(env):
    base = env.unwrapped
    return base.agent.controller.from_action_dict({
        k: base.agent.robot.qpos[:, c.active_joint_indices].clone()
        for k, c in base.agent.controller.controllers.items()
    })


def run(family, output):
    spec = import_module("tools.variation.position_profiles." + family)
    rows = []
    for stage, original in spec.STAGES.items():
        for mode in ("original", "wide", "rectangular"):
            uid = original if mode == "original" else register(family, mode, stage)
            kw = {"position_workspace": spec.workspace_mode(stage)} if mode == "original" else {}
            with closing(gym.make(uid, num_envs=1, sim_backend="physx_cpu", render_backend="none",
                                  control_mode="pd_joint_pos", reconfiguration_freq=0, **kw)) as env:
                base = env.unwrapped
                env.reset(seed=17)
                env.step(hold(env))
                snapshot = deepcopy(base.get_state_dict())
                saved = base.get_state().clone()
                env.reset(seed=23)
                different = not (base.get_state() == saved).all().item()
                streams = deepcopy(getattr(base, "_profile_streams", None))
                env.reset(options={"reset_to_env_states": {"env_states": deepcopy(snapshot)}})
                error = float((base.get_state() - saved).abs().max().item())
                preserved = streams == getattr(base, "_profile_streams", None)
                current = base.get_state_dict()
                geometry_error = max(float((current[section][name] - tensor).abs().max())
                                     for section in ("actors", "articulations")
                                     for name, tensor in snapshot[section].items())
                task_deltas = {}
                for name, value in snapshot.items():
                    if torch.is_tensor(value):
                        diff = (current[name] - value).abs().reshape(-1)
                        task_deltas[name] = {int(i): float(diff[i]) for i in torch.where(diff >= 2e-6)[0]}
                fresh_clocks = {1, 21, 23}
                reset_clocks = task_deltas.get("screwing_task_state", {})
                clock_values = current.get("screwing_task_state")
                clocks_only = (family == "nut_bolt" and set(reset_clocks) <= fresh_clocks
                               and all(float(clock_values[0, i]) == 0 for i in reset_clocks)
                               and not any(v for k, v in task_deltas.items() if k != "screwing_task_state"))
                rows.append(dict(stage=stage, mode=mode, max_delta=error, moved_before_restore=different,
                                 max_actor_and_articulation_delta=geometry_error, task_field_deltas=task_deltas,
                                 profile_stream_preserved=preserved, strict_full_state_match=error < 2e-6,
                                 passed=different and geometry_error < 2e-6 and (error < 2e-6 or clocks_only) and preserved))
                print(stage, mode, rows[-1], flush=True)
    output.write_text(json.dumps(rows, indent=2) + "\n")
    print("Single-scene restores", sum(r["passed"] for r in rows), "/", len(rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=families())
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.family, args.output)
    raise SystemExit(int(not all(r["passed"] for r in json.loads(args.output.read_text()))))
