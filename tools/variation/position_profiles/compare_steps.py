"""Capture each observable channel at reset and after one joint-position hold on a named Git revision."""
import argparse
from contextlib import closing
from hashlib import sha256
from importlib import import_module
import json
from pathlib import Path
import subprocess

import gymnasium as gym
import numpy as np
import torch

from tools.variation.position_profiles import register


def fingerprint(channels):
    """Include the field name, shape, dtype and exact bytes of each value."""
    output = {}

    def visit(path, value):
        if isinstance(value, dict):
            if value:
                for key, child in sorted(value.items(), key=lambda item: str(item[0])):
                    visit(path + "/" + str(key), child)
                return
            value = "{}"
        if torch.is_tensor(value):
            value = value.detach().cpu().numpy()
        if isinstance(value, (list, tuple, np.ndarray, bool, int, float, str, np.generic)):
            array = np.asarray(value)
            if array.dtype.kind != "O":
                data = json.dumps([path, array.dtype.str, array.shape]).encode() + b"\0" + array.tobytes()
                output[path] = sha256(data).hexdigest()
                return
        if value is None:
            output[path] = sha256((path + "/null").encode()).hexdigest()
            return
        raise ValueError(f"Cannot fingerprint {path} ({type(value).__name__})")

    for key, value in channels.items():
        visit(key, value)
    return output


def sample(base, obs, info, extra):
    arm = base.agent
    channels = dict(state=base.get_state_dict(), observation=obs, info=info, elapsed=base.elapsed_steps,
                    drive_position=arm.robot.get_drive_targets(), drive_velocity=arm.robot.get_drive_velocities(),
                    controller={k: c._target_qpos for k, c in arm.controller.controllers.items()
                                if torch.is_tensor(getattr(c, "_target_qpos", None))}, **extra)
    if hasattr(base, "profile_records"):
        channels["position_record"] = base.profile_records[0]
        channels["actors"] = {k: obj.pose.raw_pose[i] for k, (obj, i) in base.profile_objects(0).items()
                              if obj is not None}
    return fingerprint(channels)


def capture(family):
    spec = import_module("tools.variation.position_profiles." + family)
    rows = []
    for mode in ("native", "wide", "rectangular"):
        for stage in (list(spec.STAGES) if mode == "native" else [*spec.STAGES, "overview"]):
            uid = spec.STAGES[stage] if mode == "native" else register(family, mode, stage)
            with closing(gym.make(uid, sim_backend="physx_cpu", num_envs=1, render_backend="none",
                                  obs_mode="state_dict", control_mode="pd_joint_pos", reconfiguration_freq=0)) as env:
                base = env.unwrapped
                for seed in (0, 5, 17):
                    obs, info = env.reset(seed=seed)
                    row = dict(stage=stage, profile=mode, uid=uid, seed=seed)
                    rows.append(dict(**row, moment="reset", channels=sample(base, obs, info, {})))
                    arm = base.agent
                    hold = arm.controller.from_action_dict({k: arm.robot.qpos[:, c.active_joint_indices].clone()
                                                           for k, c in arm.controller.controllers.items()})
                    obs, reward, terminated, truncated, info = env.step(hold)
                    extra = dict(action=hold, reward=reward, terminated=terminated, truncated=truncated)
                    rows.append(dict(**row, moment="hold", channels=sample(base, obs, info, extra)))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    records = capture(args.family)
    source = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    args.output.write_text(json.dumps(dict(source=source, family=args.family, rows=records), separators=(",", ":"))+"\n")
    print(args.family, len(records), "snapshots", sum(len(r["channels"]) for r in records), "channel fingerprints")
