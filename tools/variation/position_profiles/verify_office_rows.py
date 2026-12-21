"""Measure both directions of a partial GPU reset on the three office short tasks."""
import argparse
from contextlib import closing
import json
from pathlib import Path

import gymnasium as gym
import numpy as np

from tools.variation.position_profiles import register
from tools.variation.position_profiles.office import STAGES
from tools.variation.position_profiles.review import evidence_directory


def poses(scene, index):
    return {role: device.pose.raw_pose[row].detach().cpu().numpy().tolist()
            for role, (device, row) in scene.profile_objects(index).items()}


def verify(stage, profile, fixtures):
    uid = register("office", profile, stage)
    config = dict(num_envs=2, sim_backend="physx_cuda", render_backend="none",
                  obs_mode="state", control_mode="pd_joint_pos", reconfiguration_freq=0)
    rows = []
    with closing(gym.make(uid, **config)) as env:
        scene = env.unwrapped
        _, info = env.reset(seed=[17, 29], options={"profile_layout": dict(zip(("0", "1"), fixtures))})
        if not scene.gpu_sim_enabled:
            raise RuntimeError("Expected a CUDA scene")
        initial = info["profile_layout"]
        for selected, held in ((0, 1), (1, 0)):
            before = scene.get_state()[held].clone()
            before_poses = poses(scene, held)
            request = fixtures[held]
            _, info = env.reset(options={"env_idx": [selected], "profile_layout": {str(selected): request}})
            actual = poses(scene, selected)
            errors = {}
            for role, pose in actual.items():
                xy = float(np.linalg.norm(np.asarray(pose[:2]) - request[role + "_xy_m"]))
                q = np.asarray(pose[3:])
                yaw = np.degrees(np.arctan2(2*(q[0]*q[3] + q[1]*q[2]), 1-2*(q[2]**2 + q[3]**2)))
                target = request[role + "_yaw_deg"] + (180 if role == "mouse" else 0)
                errors[role] = [xy, float(abs((yaw-target+180) % 360-180))]
            held_error = float((scene.get_state()[held] - before).abs().max().item())
            after_poses = poses(scene, held)
            record = info["profile_layout"][str(selected)]
            passed = (record["request"] == request and all(x < 2e-6 and y < 3e-4 for x, y in errors.values())
                      and held_error < 2e-6 and before_poses == after_poses)
            rows.append(dict(stage=stage, profile=profile, uid=uid, config=config, selected=selected, held=held,
                             seeds=[17, 29], initial=initial, request=request, readback=record, actual=actual,
                             pose_errors_m_deg=errors, held_before=before_poses, held_after=after_poses,
                             held_state_error=held_error, passed=passed))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    archive = evidence_directory("office") / "screen" / "long" / "manifest.json"
    cases = json.loads(archive.read_bytes())["cases"]
    fixtures = [cases[key]["point"] for key in ("outer-lid", "minimum-gap")]
    rows = [row for stage in STAGES for profile in ("wide", "rectangular") for row in verify(stage, profile, fixtures)]
    args.output.write_text(json.dumps(rows, indent=2) + "\n")
    passed = sum(row["passed"] for row in rows)
    print(f"Selected and held office scenes {passed}/{len(rows)}")
    return int(passed != len(rows))


if __name__ == "__main__":
    raise SystemExit(main())
