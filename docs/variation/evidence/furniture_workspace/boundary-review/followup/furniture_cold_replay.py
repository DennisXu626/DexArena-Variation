"""Verify both public InsertRail presets with their frozen joint actions."""

from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sys

import gymnasium as gym
import numpy as np
import sapien
import torch
from tasks.furniture_assembly import furniture_assembly_insert_rail as task

ROOT = Path(__file__).resolve().parent


def main():
    output = Path(sys.argv[1])
    cases = {}
    for name, tape in (("reference", "reference-grip173-0-seat-center.npy"), ("far", "far-grip173-0-seat-grid.npy")):
        standalone = ROOT / tape
        tape = standalone if standalone.is_file() else ROOT / "furniture" / tape
        actions = np.load(tape, allow_pickle=False)
        with closing(gym.make("FurnitureAssemblyInsertRail-Sharpa-v1", sim_backend="physx_cpu", num_envs=1,
                              render_backend="none", obs_mode="state", control_mode="pd_joint_pos",
                              reconfiguration_freq=0, position_workspace=True)) as wrapper:
            wrapper.reset(seed=717, options={"workspace_placement": {"0": name}})
            env = wrapper.unwrapped
            initial = {k: getattr(env,k).pose.raw_pose[0].tolist() for k in ("panel","rail")}
            first = None
            path = []
            for number, a in enumerate(actions, 1):
                _, _, _, _, info = wrapper.step(torch.as_tensor(a[None]))
                sensed = env._task_quantities()
                path.append({"step": number, "rail_pose": env.rail_body.pose.raw_pose[0].tolist(),
                    "seat_depth_error_m": sensed["seat_depth_error"].item(), "stop_error_m": info["stop_error"].item(),
                    "flags": {k: bool(info[k].item()) for k in ("is_grasped","is_lifted","is_seated","is_released","is_static","success")}})
                if info["success"].item() and first is None:
                    first = number
            expected = 484 if name == "reference" else 511
            assert first == expected and path[-1]["flags"]["success"], (name, first)
            cases[name]={"seed":717,"initial":initial,"first":first,"at_success":path[first-1],"final":path[-1],
                         "sha256":sha256(tape.read_bytes()).hexdigest(),"tape":tape.name,"trace":path}
            print(name, first, flush=True)
    output.write_text(json.dumps(dict(cases=cases, backend="Windows PhysX CPU", sapien=sapien.__version__,
        torch=str(torch.__version__),source_sha256=sha256(Path(task.__file__).read_bytes()).hexdigest()),indent=2)+"\n")


if __name__ == "__main__":
    main()
