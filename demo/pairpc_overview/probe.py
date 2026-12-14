"""Check the installed imports, original assets and application entry point without a GPU."""
import importlib.metadata as meta
import json
import os
from pathlib import Path

import subprocess
import sys

import demo
import coacd
import gymnasium as gym
import pinocchio as pin
import torch
import overview_server

r=Path(__file__).resolve().parent
import scene_display

for stage in overview_server.STAGES[1:]:
    subprocess.run([sys.executable, "-B", str(r / "peer_scene.py"), stage, "probe"],
                   check=True, timeout=35)
assert pin.__version__ == "4.0.0" and hasattr(pin, "buildReducedModel")
assert scene_display.meeting_task(demo, gym) in gym.registry
assert overview_server.validate({"action":"pick","frame":1,"x":.4,"y":.5}) == "pick"
assert scene_display.COLORS.keys() == {"cabinet","shelf","capped","open_bottle","cap","bowl"}
env_id=demo.register()
assert gym.spec(env_id).entry_point is demo.CabinetPouringOverview
assert overview_server.validate({"action":"view","yaw":25,"pitch":0})=="view"
print(json.dumps(dict(env=env_id, wheel_versions={k:meta.version(k) for k in
    ["mani_skill","sapien","gymnasium","torch","numpy","scipy"]},pin=pin.__version__,
    pin_file=pin.__file__,demo=str(demo.__file__),device_mask=os.environ["CUDA_VISIBLE_DEVICES"])))
