"""Replay a handoff tape through the normal opt-in short task and record actual poses and events."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import gymnasium as gym
import numpy as np
import torch
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import tasks  # registers the native environments


def review(data, rid, backend):
    row = json.loads((data / "rows" / (rid + ".json")).read_bytes())
    tape = data / "tapes" / (rid + ".npy")
    assert hashlib.sha256(tape.read_bytes()).hexdigest() == row["tape_sha256"]
    device = row["task"]
    task_id = "OfficeDesk" + {"laptop":"OpenLaptop","keyboard":"TypeKeys","mouse":"ClickMouse"}[device] + "-Sharpa-v1"
    seeds = [717, 1917] if backend == "physx_cuda" else [717]
    make = dict(sim_backend=backend, num_envs=len(seeds), obs_mode="state", render_backend="none",
                control_mode="pd_joint_pos", reward_mode="sparse", reconfiguration_freq=0, position_workspace=True)
    if len(seeds) == 2:
        make["sim_config"] = {"gpu_memory_config":{"max_rigid_contact_count":2**18,
                              "max_rigid_patch_count":2**17,"found_lost_pairs_capacity":2**20}}
    request = {device+"_xy_m":row["xy"], device+"_yaw_offset_deg":row["yaw"]}
    with gym.make(task_id, **make) as env:
        b = env.unwrapped
        def poses(slot):
            return {name:(getattr(b, name).pose.raw_pose[slot] if name == device else
                    b._workspace_neighbours.devices[name][slot].pose.raw_pose[0]).detach().cpu().tolist()
                    for name in row["poses"]}
        resets = []
        for slot in (range(2) if len(seeds) == 2 else ()):
            before = [poses(i) for i in range(2)]
            env.reset(options={"env_idx":[slot], "workspace_placement":{str(slot):request}})
            after = [poses(i) for i in range(2)]
            assert before[1-slot] == after[1-slot]
            np.testing.assert_allclose(after[slot][device][:2], row["xy"], atol=1e-6)
            resets.append(dict(selected=slot, placement=request, before=before, after=after))
        _, info = env.reset(seed=seeds if len(seeds)>1 else seeds[0],
                            options={"workspace_placement":{str(i):request for i in range(len(seeds))}})
        assert not info["success"].any()
        actual = [poses(i) for i in range(len(seeds))]
        for slot, objects in enumerate(actual):
            for name, pose in objects.items():
                x,y,deg = row["poses"][name]
                np.testing.assert_allclose(pose[:2], [x,y], atol=1e-6)
                angle = math.radians(deg + (180 if name == "mouse" else 0)) / 2
                assert abs(pose[3]*math.cos(angle)+pose[6]*math.sin(angle)) > .99999
            if device != "laptop":
                fixture = b._workspace_neighbours
                lid = math.degrees(fixture.devices["laptop"][slot].qpos[0,0].item()-fixture.laptop_cfg["qpos_closed"])
                assert abs(lid-row["lid"]) < .01
        q = b.agent.robot.qpos.detach().cpu().numpy()
        tape_values = np.load(tape, allow_pickle=False)
        u = np.linspace(0,1,16)[:,None]
        lanes = [np.concatenate([start+(tape_values[0]-start)*u**3*(10-15*u+6*u*u),tape_values,
                                 np.repeat(tape_values[-1:],12,axis=0)]) for start in q]
        first = [None]*len(seeds)
        progress = [[] for _ in seeds]
        metric = {"laptop":"opening_angle_deg","keyboard":"sequence_index","mouse":"left_press_fraction"}[device]
        for tick, action in enumerate(torch.as_tensor(np.stack(lanes,axis=1),device=b.device,dtype=torch.float32)):
            _,_,_,truncated,info = env.step(action)
            assert not truncated.any()
            for i,(hit,value) in enumerate(zip(info["success"].tolist(),info[metric].tolist())):
                if hit and first[i] is None:
                    first[i] = tick
                progress[i].append(value)
        assert all(tick is not None for tick in first), first
        return dict(task_id=task_id, row=rid, tape_sha256=row["tape_sha256"], make=make, seeds=seeds,
                    request=request, expected_poses=row["poses"], actual_poses=actual, indexed_resets=resets,
                    first_native_step=first, metric=metric, trace=progress)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--row", required=True)
    parser.add_argument("--backend", choices=("physx_cpu","physx_cuda"), required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = review(args.data, args.row, args.backend)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result, allow_nan=False)+"\n", encoding="utf8")
    print(result["task_id"], result["first_native_step"])
