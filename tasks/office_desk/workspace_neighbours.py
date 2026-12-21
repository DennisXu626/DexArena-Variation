"""Build the two passive devices for an opt-in shared-desk short task."""
import math

import sapien
import torch
from mani_skill.utils.structs.articulation import Articulation

from tasks.office_desk.office_desk_long import OfficeDeskLongEnv
from tasks.office_desk.position_workspace import shared_desk_bounds


class WorkspaceNeighbours:
    def __init__(self, env, workspace):
        self.table = workspace.table
        self.scene = env.scene
        self.remove_from_state_dict_registry = env.remove_from_state_dict_registry
        self.add_to_state_dict_registry = env.add_to_state_dict_registry
        self.devices = {}
        for device in self.table["neighbours_m_deg"]["regular"]:
            actors = []
            for slot in range(env.num_envs):
                name = f"workspace-{device}-{slot}"
                getattr(OfficeDeskLongEnv, "_load_" + device)(self, scene_idx=slot, name=name)
                art = getattr(self, device)
                env.remove_from_state_dict_registry(art)
                actors.append(art)
            # Restores and indexed resets see one batched state entry per passive device.
            merged = Articulation.merge(actors, name=f"workspace-{device}", merge_links=True)
            env.add_to_state_dict_registry(merged)
            self.devices[device] = actors

    def reset(self, env_idx, options):
        bounds = shared_desk_bounds()
        placements = options.get("position_layout", {})
        for slot in env_idx.tolist():
            _, angle = placements.get(str(slot), ((0, 0), 0))
            yaw = str(round(math.degrees(angle)))
            lid = bounds["near_passive_lid_deg"].get(yaw)
            layout = "regular" if lid is None else "near"
            if lid is None:
                lid = bounds["regular_passive_lid_deg"]
            scene = options.get("_workspace_devices", {}).get(str(slot))
            if scene is not None:
                lid = scene.get("passive_lid_deg", bounds["regular_passive_lid_deg"])
            for device in self.devices:
                pose = self.table["neighbours_m_deg"][layout][device] if scene is None else scene[device]
                art = self.devices[device][slot]
                x, y, deg = pose
                a = math.radians(deg + (180 if device == "mouse" else 0)) / 2
                art.set_pose(sapien.Pose([x, y, bounds["passive_root_z_m"][device]],
                                         [math.cos(a), 0, 0, math.sin(a)]))
                q = torch.zeros_like(art.get_qpos())
                if device == "laptop":
                    q[:, self.laptop_cfg["hinge_joint_index"]] = self.laptop_cfg["qpos_closed"] + math.radians(lid)
                else:
                    released = (enumerate(self.keyboard_released) if device == "keyboard" else
                                ((self.mouse_left_index, self.mouse_left_released),
                                 (self.mouse_right_index, self.mouse_right_released)))
                    joints = art.get_active_joints()
                    for i, value in released:
                        q[:, i] = float(value)
                        joints[i].set_drive_target(q[:, i].contiguous())
                art.set_qpos(q)
                art.set_qvel(torch.zeros_like(q))
