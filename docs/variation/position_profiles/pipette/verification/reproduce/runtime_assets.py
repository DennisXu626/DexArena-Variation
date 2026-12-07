"""Identify the registered robot model, its local mesh files and the task sources for this checkout."""
import argparse
from contextlib import closing
from hashlib import sha256
from importlib import import_module
import json
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

import gymnasium as gym
from tools.variation.position_profiles import families, register


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=families())
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    cwd = Path.cwd()
    spec = import_module("tools.variation.position_profiles." + args.family)
    root = {"furniture":"furniture_assembly", "office":"office_desk", "pipette":"pipette_transfer",
            "nut_bolt":"nut_bolt"}[args.family]
    repo_paths = ["tasks/" + root, "tasks/assets/urdf", "tasks/assets/franka_description", "tasks/assets/variation"]
    info = dict(source_trees={k:subprocess.check_output(["git", "rev-parse", "HEAD:" + k], text=True).strip()
                              for k in repo_paths}, stages={}, sha256={})
    for stage in spec.STAGES:
        uid = register(args.family, "rectangular", stage)
        with closing(gym.make(uid, sim_backend="physx_cpu", render_backend="none", obs_mode="state",
                              control_mode="pd_joint_pos", reconfiguration_freq=0)) as env:
            agent = env.unwrapped.agent
            urdf = Path(agent.urdf_path).resolve()
            files = {urdf}
            for mesh in ET.parse(urdf).iter("mesh"):
                files.add((urdf.parent / mesh.attrib["filename"]).resolve(strict=True))
            info["stages"][stage] = dict(uid=uid, robot=agent.uid, urdf=urdf.relative_to(cwd).as_posix(),
                                         urdf_and_meshes=len(files))
            for p in files:
                key = p.relative_to(cwd).as_posix()
                if key not in info["sha256"]:
                    info["sha256"][key] = sha256(p.read_bytes()).hexdigest()
    if args.family == "office":
        from tools.variation.check_office_devices_runtime import asset_hashes
        info["office_mesh_asset_sha256"] = asset_hashes()
    args.output.write_text(json.dumps(info, sort_keys=True, indent=2) + "\n")
    print("Robot model dependency files", len(info["sha256"]), "across", len(info["stages"]), "stages")


if __name__ == "__main__":
    main()
