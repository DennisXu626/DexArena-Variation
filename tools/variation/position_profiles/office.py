"""Three co-present devices; XY in metres and yaw relative to the native model."""
import json
import math
from pathlib import Path

import numpy as np
import sapien
import torch

from tasks.office_desk import office_desk_click_mouse, office_desk_open_laptop, office_desk_type_keys
from tasks.office_desk.position_workspace import shared_desk_bounds
from .geometry import UnavailableLayout, clear_table, rotation

STAGES = {s: f"OfficeDesk{s}-Sharpa-v1" for s in ("OpenLaptop", "TypeKeys", "ClickMouse")}
OVERVIEW = "OpenLaptop"
REQUEST_FIELDS = {'component'} | {
    role + suffix for role in ('laptop', 'keyboard', 'mouse') for suffix in ("_xy_m", "_uv", "_yaw_deg")
}
ACTIVE = dict(zip(STAGES, ("laptop", "keyboard", "mouse")))
GEOM = json.loads(Path(__file__).with_name("office_geometry.json").read_bytes())
DEVICES = shared_desk_bounds()["devices"]


def workspace_mode(stage):
    return True


def layout(stage, profile, draw):
    # The yaw-dependent wing only has full-edge witnesses at the two recorded
    # headings with the regular fixed neighbours (every 5 mm through x=180 mm).
    key = "component"
    draw.used.add(key)
    branch = draw.request.get(key)
    if branch is None:
        branch = ("outer" if profile == "wide" and stage == "OpenLaptop" and not draw.request
                  and draw.rng.random() < 35 / 265 else "desk")
    if branch not in ("desk", "outer") or (branch == "outer" and (stage != "OpenLaptop" or profile != "wide")):
        raise UnavailableLayout("Unavailable desk component", "desk_component")
    draw.applied[key] = branch
    if branch == "outer" and any(k.startswith(("keyboard_", "mouse_")) for k in draw.request):
        raise UnavailableLayout("Outer strip requires the recorded keyboard and mouse", "outer_neighbours")
    poses, outlines = {}, {}
    for name, spec in DEVICES.items():
        rect = np.asarray(spec["rect_mm"]).reshape(2, 2) / 1000
        if branch == "outer" and name != "laptop":
            x, y, yaw = DEVICES["laptop"]["neighbours_m_deg"]["regular"][name]
            xy = np.array([x, y])
        else:
            if branch == "outer":
                rect[0, 0], rect[1, 0] = .145, .180
            angle = name + "_yaw_deg"
            if branch == "outer" and angle not in draw.request:
                draw.sampled = True
                heading = float(draw.rng.choice([-30, 30]))
                yaw = draw.parameter(angle, heading, heading)
            else:
                yaw = draw.parameter(angle, -30, 30)
            if branch == "outer" and yaw not in (-30, 30):
                raise UnavailableLayout("Outer strip requires an evidenced -30 or +30 degree heading", "outer_heading")
            xy = draw.xy(name, rect)
        poses[name] = [*xy.tolist(), yaw]
        outlines[name] = np.asarray(GEOM[name]) @ rotation(yaw).T + xy
    clear_table(outlines, GEOM["table"])
    return poses


class ApplyLayout:
    def _initialize_episode(self, env_idx, options):
        if self.profile_rows:
            name = ACTIVE[self.stage]
            if name == "mouse":
                # Native reset sets both buttons; clear the free scroll wheel as well.
                for i in env_idx.tolist():
                    art = self._mice[i]
                    art.set_qpos(torch.zeros_like(art.qpos))
            active = {str(i): (self.profile_rows[i][name][:2], math.radians(self.profile_rows[i][name][2]))
                      for i in env_idx.tolist()}
            options = {**options, "position_layout": active}
        super()._initialize_episode(env_idx, options)

    def _reset_workspace_neighbours(self, env_idx, options):
        if not self.profile_rows:
            return super()._reset_workspace_neighbours(env_idx, options)
        # The original near-neighbour witnesses include a specific passive lid opening.
        active = ACTIVE[self.stage]
        spec = DEVICES[active]
        near = {}
        for i in env_idx.tolist():
            row = self.profile_rows[i]
            x, y, yaw = row[active]
            if yaw not in (-15., 15.):
                continue
            at_witness = np.isclose(spec["near_xy_m"], [x,y], atol=3e-8, rtol=0).all(axis=1).any()
            if at_witness and all(np.allclose(row[k], pose, atol=3e-8, rtol=0)
                                  for k, pose in spec["neighbours_m_deg"]["near"].items()):
                near[str(i)] = ([x,y], math.radians(yaw))
        super()._reset_workspace_neighbours(env_idx, {**options, "position_layout": near})
        for i in env_idx.tolist():
            for name, actors in self._workspace_neighbours.devices.items():
                x, y, deg = self.profile_rows[i][name]
                a = math.radians(deg + (180 if name == "mouse" else 0)) / 2
                z = shared_desk_bounds()["passive_root_z_m"][name]
                actors[i].set_pose(sapien.Pose([x,y,z], [math.cos(a),0,0,math.sin(a)]))

    def _forget_native_profile_record(self, i):
        self.position_workspace.episodes[i] = None

    def _publish_profile_record(self, i, record, info):
        name = ACTIVE[self.stage]
        x, y, yaw = record["layout"][name]
        if name != "laptop":
            neighbours = self._workspace_neighbours
            hinge = neighbours.laptop_cfg["hinge_joint_index"]
            angle = neighbours.devices["laptop"][i].qpos[0, hinge].item()
            record["passive_lid_deg"] = math.degrees(angle - neighbours.laptop_cfg["qpos_closed"])
        self.position_workspace.episodes[i] = dict(version="position-profile-1", profile=self.profile,
            seed=record["seed"], draw_index=record["draw_index"], mode=record["mode"], xy_m=[x,y], yaw_offset_deg=yaw)

    def profile_objects(self, i):
        active = ACTIVE[self.stage]
        # Each passive articulation belongs to one subscene.
        result = {active: (getattr(self, active), i)}
        result.update({name: (actors[i], 0) for name, actors in self._workspace_neighbours.devices.items()})
        return result
