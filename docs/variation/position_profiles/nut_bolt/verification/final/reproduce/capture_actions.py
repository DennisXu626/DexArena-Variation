"""Render three frames per stage from the public replay and compare its receipt to a headless run."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

import gymnasium as gym
import numpy as np
from PIL import Image

from mani_skill.utils import sapien_utils
from tools.variation.position_profiles import replay


# Use the measured initial actors to frame each operation with the same camera throughout.
FRAMING = {
    "LayFlatPanel": ("rack", "rail", 0.22, 1.25), "InsertRail": ("panel", "rail", 0.10, 0.95),
    "FastenScrew": ("panel", "rail", 0.12, 0.84), "OpenLaptop": ("laptop", "laptop", 0.16, 0.86),
    "TypeKeys": ("keyboard", "keyboard", 0.09, 0.76), "ClickMouse": ("mouse", "mouse", 0.06, 0.64),
    "AspirateLiquid": ("pipette_stand", "sample_cup", 0.17, 0.87),
    "DispenseLiquid": ("pipette_stand", "tube_rack", 0.17, 0.98),
    "PickBolt": ("bolt", "bolt", 0.06, 0.88), "SeatNut": ("bolt", "nut", 0.08, 0.82),
    "TurnNut": ("bolt", "threaded_nut", 0.07, 0.62),
}
MILESTONES = {
    "LayFlatPanel": "is_grasped", "InsertRail": "is_lifted", "FastenScrew": "touched_once",
    "AspirateLiquid": "first_press", "DispenseLiquid": "second_press", "SeatNut": "nut_geometric",
}


def capture(family, profile, receipt_path, output):
    baseline = json.loads(receipt_path.read_bytes())
    if not baseline["passed"] or baseline["family"] != family or baseline["profile"] != profile:
        raise ValueError("A passing receipt for the specified family and profile is required")
    output.mkdir(exist_ok=True, parents=True)
    make = gym.make
    stages = {}
    frames = []
    def camera_scene(uid, **kwargs):
        row = next(r for r in baseline["rows"] if r["env_id"] == uid)
        stage = row["stage"]
        poses = row["reset"]["poses_xyz_wxyz"]
        left, right, height, distance = FRAMING[stage]
        target = np.array([*(np.add(poses[left][:2], poses[right][:2]) / 2), height])
        eye = target + distance * np.array([0.64, -0.30, 0.69])
        camera = dict(pose=sapien_utils.look_at(eye=eye, target=target), width=704, height=416, fov=0.9)
        env = make(uid, **{**kwargs, "render_backend": "gpu", "render_mode": "rgb_array",
                           "human_render_camera_configs": camera})
        mid = MILESTONES.get(stage)
        middle_step = row["first_step"].get(mid) or row["duration"] // 2
        selected = {0: "Initial pose", middle_step: mid.replace("_", " ") if mid else "Mid-action",
                    row["first_step"]["success"]: "Native success"}
        stages[stage] = dict(uid=uid, seed=row["reset"]["seed"], target=target.tolist(), eye=eye.tolist(),
                             fov_rad=camera["fov"], size=[camera["width"], camera["height"]])
        class Capture(gym.Wrapper):
            def save_frame(self, index):
                raw = self.env.render()[0].detach().cpu().numpy()[..., :3]
                if raw.dtype != np.uint8 or raw.shape != (416, 704, 3) or raw.max() == raw.min():
                    raise ValueError(f"Blank or unexpected camera output at {stage} {index}")
                name = f"{stage}-{index:04d}.png"
                picture = output / name
                Image.fromarray(raw).save(picture)
                frames.append(dict(stage=stage, step=index, event=selected[index], file=name,
                                   sha256=sha256(picture.read_bytes()).hexdigest(), rgb_sha256=sha256(raw.tobytes()).hexdigest()))
            def step(self, action):
                if int(self.unwrapped.elapsed_steps.item()) == 0:
                    self.save_frame(0)
                result = self.env.step(action)
                index = int(self.unwrapped.elapsed_steps.item())
                if index in selected:
                    self.save_frame(index)
                return result
        return Capture(env)

    with patch.object(replay.gym, "make", camera_scene):
        rendered = replay.replay(family, profile, baseline["case"])
    equal = rendered == baseline
    passed = equal and len(frames) == 3 * len(baseline["rows"])
    result = dict(family=family, profile=profile, case=baseline["case"], actions_sha256=baseline["actions_sha256"],
                  headless_receipt=receipt_path.name, headless_sha256=sha256(receipt_path.read_bytes()).hexdigest(),
                  full_receipt_equal=equal, camera_backend="gpu", physics_backend="physx_cpu",
                  sapien=rendered["sapien"], cameras=stages, frames=frames, passed=passed)
    (output / "frames.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print("Rendered frames", len(frames), "/", 3 * len(baseline["rows"]), "equal public replay receipts", int(equal), "/ 1")
    return int(not passed)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("family")
    p.add_argument("profile")
    p.add_argument("receipt", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    raise SystemExit(capture(a.family, a.profile, a.receipt, a.output))
