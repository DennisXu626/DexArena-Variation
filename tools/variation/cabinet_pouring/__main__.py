"""Preview one accepted Cabinet & Pouring position profile on CPU."""
import argparse
from contextlib import closing
import json
import time

import gymnasium as gym
import numpy as np
import torch
from mani_skill.utils import sapien_utils
from sapien import internal_renderer as ui
from sapien.utils.viewer import Viewer
from sapien.utils.viewer.control_window import ControlWindow

from . import register


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=("wide", "rectangular"))
    parser.add_argument("stage", nargs="?", choices=("open", "pick", "cap", "pour", "overview"), default="overview")
    parser.add_argument("--seed", type=int, help="Start this reproducible sequence at the given seed.")
    parser.add_argument("--rectangle", type=json.loads, default={}, help="Fixed normalized coordinates as JSON.")
    parser.add_argument("--headless", action="store_true", help="Print one actual layout without opening a window.")
    args = parser.parse_args(argv)
    if args.profile == "wide" and args.rectangle:
        parser.error("Fixed normalized rectangle coordinates require the rectangular profile.")
    kwargs = {}
    if args.profile == "wide" and args.stage in ("open", "pick", "overview"):
        kwargs["random_seed"] = args.seed
    with closing(gym.make(register(args.profile, args.stage), **kwargs, sim_backend="physx_cpu", reconfiguration_freq=0,
                          control_mode="pd_joint_pos", render_mode="rgb_array")) as env:
        base = env.unwrapped

        def reset(seed=None):
            options = {"rectangle": args.rectangle} if args.profile == "rectangular" else {}
            _, info = env.reset(seed=seed, options=options)
            if args.profile == "rectangular":
                report = info["rectangle_layout"]
            else:
                report = dict(getattr(base, "cabinet_trial", {}))
                poses = {}
                if base.has_cabinet:
                    poses["cabinet"] = base.cabinet.pose
                if base.has_bottle:
                    poses["bottle"] = base._source_pose()
                if base.has_target:
                    poses["bowl"] = base.target.pose
                if args.stage == "overview":
                    poses.update(table_bottle=base.source_fixed.pose, open_bottle=base.source_open.pose,
                                 loose_cap=base.cap_twin.pose)
                report["poses_xyz_wxyz"] = {k: v.raw_pose[0].tolist() for k, v in poses.items()}
            print(json.dumps(report), flush=True)
            q = base.agent.robot.qpos
            ctrl = base.agent.controller
            return ctrl.from_action_dict({k: q[:, part.active_joint_indices].clone()
                                          for k, part in ctrl.controllers.items()})

        hold = reset(args.seed)
        if args.headless:
            return

        class Controls(ControlWindow):
            def init(self, viewer):
                super().init(viewer)
                self.show_camera_linesets = False

            def get_ui_windows(self):
                panel = ui.UIWindow().Label(f"Cabinet & Pouring | {args.profile}").Pos(12, 12).Size(540, 170)
                panel.append(ui.UIDisplayText().Text("Space: new layout"))
                if base.has_cabinet:
                    def move(slider):
                        q = torch.full_like(base.cabinet.qpos, np.deg2rad(slider.value))
                        base.cabinet.set_qpos(q)
                        base.cabinet.set_qvel(torch.zeros_like(q))
                    slider = ui.UISliderFloat().Label("Door (deg)").Min(0.).Max(
                        float(np.rad2deg(np.asarray(base.door_open_qpos).item())))
                    panel.append(slider.Value(float(np.rad2deg(base.cabinet.qpos.item()))).Callback(move))
                return [panel]

        with closing(Viewer(resolutions=(1440, 900), plugins=[Controls()])) as viewer:
            viewer.set_scene(base.scene.sub_scenes[0])
            viewer.set_camera_pose(sapien_utils.look_at([-.97, -1.83, 1.56], [-.14, -.025, .22]).sp)
            while not viewer.closed:
                start = time.monotonic()
                viewer.render()
                if viewer.closed:
                    break
                if viewer.window.key_press("space"):
                    hold = reset()
                if base.has_cabinet:
                    direction = int(viewer.window.key_down("o")) - int(viewer.window.key_down("c"))
                    if direction:
                        base.cabinet.set_qvel(torch.full_like(base.cabinet.qvel, direction * .7))
                env.step(hold)
                time.sleep(max(0., base.control_timestep - (time.monotonic() - start)))


if __name__ == "__main__":
    main()
