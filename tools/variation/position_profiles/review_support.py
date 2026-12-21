"""Supplement archived legal resets with CPU collision outlines and joint readbacks."""
import argparse
from contextlib import closing
import json
from pathlib import Path
from zipfile import ZipFile

import gymnasium as gym

from . import families, register
from .review import evidence_directory
from .review_angles import footprint
from .review_points import check


def collect(family, output):
    current = evidence_directory(family) / "final/current"
    with ZipFile(current / "readbacks.zip") as archive:
        cpu = json.loads(archive.read("cpu.json"))
    kw = cpu["constructor"]
    if kw["sim_backend"] != "physx_cpu" or kw["num_envs"] != 1:
        raise ValueError("Expected a single CPU environment")
    checks = []
    for stage, block in cpu["stages"].items():
        uid = register(family, "rectangular", stage)
        if uid != block["uid"]:
            raise ValueError(uid)
        with closing(gym.make(uid, **kw)) as env:
            for r in block["checks"]:
                if not r["legal"]:
                    continue
                row = check(env, family, stage, r["case"], r["seed"], r["request"])
                if not row["passed"]:
                    raise ValueError(row)
                base = env.unwrapped
                actors = base.profile_objects(0)
                geometry, joints = {}, {}
                for name in row["support_z_error_m"]:
                    obj, i = actors[name]
                    geometry[name] = footprint(obj, i)
                    if hasattr(obj, "qpos"):
                        joints[name] = obj.qpos[i].detach().cpu().double().tolist()
                row["uid"] = uid
                row["reset_state"] = dict(task_qpos=joints, geometry=geometry,
                                          robot_qpos=base.agent.robot.qpos[0].detach().cpu().double().tolist())
                checks.append(row)
            print(stage, len(checks), flush=True)
    result = dict(family=family, constructor=kw, checks=checks)
    output.write_bytes((json.dumps(result, allow_nan=False, separators=(",", ":")) + "\n").encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=families())
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    collect(args.family, args.output)
