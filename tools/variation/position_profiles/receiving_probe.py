"""Run controlled transfers from a measured native success into a fresh CPU scene."""
from contextlib import closing
from copy import deepcopy
import json

import gymnasium as gym
import torch

from . import register
from .geometry import UnavailableLayout


def scene(stack, family, profile, stage):
    uid = register(family, profile, stage)
    return stack.enter_context(closing(gym.make(uid, sim_backend="physx_cpu", num_envs=1,
        render_backend="none", obs_mode="state", control_mode="pd_joint_pos", reconfiguration_freq=0)))


def at_point(env, point, seed):
    env.reset(seed=seed, options={"profile_layout": {"0": point}})


def hold(env):
    arm = env.unwrapped.agent
    action = arm.controller.from_action_dict({k: arm.robot.qpos[:, c.active_joint_indices].clone()
                                             for k, c in arm.controller.controllers.items()})
    return env.step(action)[4]


def attempt(source, receiver, label, expected, prefix, observed):
    target = receiver.unwrapped
    state = target.get_state().clone()
    records = deepcopy(target.profile_records)
    streams = target._profile_streams.copy()
    elapsed = target.elapsed_steps.clone()
    try:
        transfer = source.transfer_to(receiver)
    except UnavailableLayout as exc:
        accepted, message, errors = False, str(exc), None
    else:
        accepted, message, errors = True, "", transfer["channels_max_abs_error"]
    preserved = (torch.equal(state, target.get_state()) and torch.equal(elapsed, target.elapsed_steps)
                 and records == target.profile_records and streams == target._profile_streams)
    success = source._successful_step == int(source.elapsed_steps.item())
    passed = success and accepted == expected and (accepted or (preserved and message.startswith(prefix)))
    return dict(case=label, native_success=success, donor_step=int(source.elapsed_steps.item()),
                observed=observed, expected_accept=expected, accepted=accepted, reason=message,
                receiver_unchanged=preserved, channel_errors=errors, passed=passed)


def report(output, rows):
    output.write_text(json.dumps(rows, indent=2, allow_nan=False) + "\n")
    passed = sum(r["passed"] for r in rows)
    print(f"Transfer controls {passed}/{len(rows)}")
    return int(passed != len(rows))
