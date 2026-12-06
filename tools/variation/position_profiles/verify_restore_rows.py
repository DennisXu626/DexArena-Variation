"""Read selected and held rows from a real three-scene PhysX CUDA reset."""
import argparse
from contextlib import closing
from copy import deepcopy
import csv
from importlib import import_module
import json
from pathlib import Path

import gymnasium as gym
import torch

from tools.variation.position_profiles import register
from tools.variation.position_profiles.review import evidence_directory
from tools.variation.position_profiles.verify import TARGETS, actor_pose, snapshot


def gather(value, order):
    if isinstance(value, dict):
        return {key: gather(child, order) for key, child in value.items()}
    return value[order].clone()


def distance(value, reference):
    if isinstance(value, dict):
        return max((distance(value[k], reference[k]) for k in value), default=0.)
    return float((value.to(torch.float64) - reference.to(torch.float64)).abs().max()) if value.numel() else 0.


def run(family, mode, stage, center, observation_mode, baseline):
    role, actor = TARGETS[stage]
    points = {str(i): {**center, role + "_uv": [u, .50]} for i, u in enumerate((.25, .50, .75))}
    origin = {str(i): center for i in range(3)}
    uid = register(family, mode, stage)
    rows = []
    with closing(gym.make(uid, num_envs=3, sim_backend="physx_cuda", render_backend="none",
                          obs_mode=observation_mode, control_mode="pd_joint_pos", reconfiguration_freq=0)) as env:
        base = env.unwrapped
        assert base.gpu_sim_enabled and base.num_envs == 3
        source_obs, _ = env.reset(seed=17, options={"profile_layout": points})
        saved_obs = gather(source_obs, [0, 1, 2])
        state = deepcopy(base.get_state_dict())
        if baseline and family == "pipette":
            # The old registry publishes both complete views and per-scene aliases.
            # Use its complete views to exercise the old order bug independently.
            for group in ("actors", "articulations"):
                state[group] = {key: tensor for key, tensor in state[group].items() if tensor.shape[0] == 3}
        from mani_skill.utils import common
        flat = common.flatten_state_dict(state, use_torch=True) if baseline else base.get_state().clone()
        if not baseline:
            checkpoint = base.get_profile_checkpoint([2, 0])
        targets = [actor_pose(base, i, actor) for i in range(3)]
        for order in ([0, 2], [2, 0]):
            cases = [("dict", True)]
            if not (baseline and family == "pipette"):
                cases.append(("flat", False))
            if not baseline and order == [2, 0]:
                cases.append(("checkpoint", True))
                if family == "pipette":
                    cases.append(("legacy-aliases", True))
            for form, cached in cases:
                env.reset(seed=23, options={"profile_layout": origin})
                arm = base.agent
                action = arm.controller.from_action_dict({k: arm.robot.qpos[:, c.active_joint_indices].clone()
                                                           for k, c in arm.controller.controllers.items()})
                previous, *rest = env.step(action)
                held = snapshot(base, previous, 1)
                previous_obs = gather(previous, [1])
                held_record = deepcopy(base.profile_records[1])
                streams = dict(base._profile_streams)
                data = {"env_states": gather(flat if form == "flat" else state, order)}
                if form == "checkpoint":
                    data = deepcopy(checkpoint)
                if form == "legacy-aliases":
                    for group, names in (("actors", ("sample_cup", "test_tube", "tube_rack", "pipette_stand")),
                                         ("articulations", ("pipette",))):
                        for name in names:
                            for i in order:
                                data["env_states"][group][f"{name}_{i}"] = state[group][name][i:i+1].clone()
                if cached:
                    data["obs"] = gather(saved_obs, order)
                obs, info = env.reset(options={"env_idx": order, "reset_to_env_states": data})
                measured = [actor_pose(base, i, actor) for i in range(3)]
                selected_error = [float(abs(measured[i] - targets[i]).max()) for i in (0, 2)]
                actual_state = base.get_state_dict()
                for group in ("actors", "articulations"):
                    actual_state[group] = {k: actual_state[group][k] for k in state[group]}
                physical_error = max(distance(gather(actual_state[k], order), gather(state[k], order))
                                     for k in ("actors", "articulations"))
                after = snapshot(base, obs, 1)
                held_changes = [k for k in held if held[k] != after[k]]
                expected_obs = saved_obs if cached else base.get_obs(info)
                obs_error = distance(gather(obs, order), gather(expected_obs, order))
                held_obs_error = distance(gather(obs, [1]), previous_obs)
                distinguish = float(abs(targets[0][:2] - targets[2][:2]).max())
                preserved = held_record == base.profile_records[1] and all(streams[i] == base._profile_streams[i]
                           for i in ([1] if form == "checkpoint" else range(3)))
                if form == "checkpoint":
                    preserved &= all(info["profile_layout"][str(i)] == checkpoint["profile_checkpoint"]["rows"][j]["record"]
                                     and list(base._profile_streams[i]) == checkpoint["profile_checkpoint"]["rows"][j]["stream"]
                                     for j, i in enumerate(order))
                passed = (distinguish > .001 and max(selected_error) < 2e-5 and physical_error < 2e-5
                          and max(obs_error, held_obs_error) < 2e-5 and not held_changes and preserved)
                rows.append(dict(stage=stage, profile=mode, uid=uid, order=order, state_format=form,
                                 cached_observation=cached, observation_mode=observation_mode, actor=actor, targets_xy_m=[t[:2].tolist() for t in targets],
                                 readback_xy_m=[t[:2].tolist() for t in measured], selected_pose_errors=selected_error,
                                 physical_error=physical_error, selected_observation_error=obs_error,
                                 held_observation_error=held_obs_error, held_changes=held_changes,
                                 held_record_and_streams=preserved, passed=passed))
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("family")
    p.add_argument("output", type=Path)
    p.add_argument("--first-stage", action="store_true")
    p.add_argument("--baseline", action="store_true", help="Run the uncorrected two-order controls")
    args = p.parse_args()
    spec = import_module("tools.variation.position_profiles." + args.family)
    with (evidence_directory(args.family) / "operator_points.csv").open() as f:
        centers = {r["stage"]: json.loads(r["point_json"]) for r in csv.DictReader(f) if r["case"] == "center"}
    stages = list(spec.STAGES)[:1] if args.first_stage else list(spec.STAGES)
    rows = [row for stage in stages for mode in ("wide", "rectangular")
            for obs in (("state_dict",) if args.baseline else ("state_dict", "state"))
            for row in run(args.family, mode, stage, centers[stage], obs, args.baseline)]
    args.output.write_text(json.dumps(rows, indent=2, allow_nan=False) + "\n")
    passed = sum(r["passed"] for r in rows)
    print("Three-scene CUDA restores:", passed, "/", len(rows))
    raise SystemExit(int(passed != len(rows)))
