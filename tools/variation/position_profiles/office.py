"""Three co-present devices; XY in metres and yaw relative to the native model."""
import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
import sapien
import torch

from tasks.office_desk import office_desk_click_mouse, office_desk_open_laptop, office_desk_type_keys
from tasks.office_desk import office_desk_long
from tasks.office_desk.position_workspace import rectangular_workspace, shared_desk_bounds
from .geometry import UnavailableLayout
from . import position_grid

STAGES = {s: f"OfficeDesk{s}-Sharpa-v1" for s in ("OpenLaptop", "TypeKeys", "ClickMouse")}
LONG = "OfficeDeskLong-Sharpa-v1"
OVERVIEW = "OpenLaptop"
REQUEST_FIELDS = {'component','passive_lid_deg'} | {
    role + suffix for role in ('laptop', 'keyboard', 'mouse') for suffix in ("_xy_m", "_uv", "_yaw_deg")
}
ACTIVE = dict(zip(STAGES, ("laptop", "keyboard", "mouse")))
GEOM = json.loads(Path(__file__).with_name("office_geometry.json").read_bytes())
RECTANGLES = rectangular_workspace()["rectangles_mm"]


@lru_cache(maxsize=1)
def screen():
    return position_grid.load(Path(__file__).with_name("office_screen.npz"))


DEVICES = shared_desk_bounds()["devices"]


def workspace_mode(stage):
    return None if stage == "Long" else True


def layout(stage, profile, draw):
    if profile != "rectangular":
        raise UnavailableLayout("Office accepts the rectangular position profile", "profile")
    draw.used.add("component")
    if draw.request.get("component", "desk") != "desk":
        raise UnavailableLayout("Unavailable desk component", "desk_component")
    draw.applied["component"] = "desk"
    # The whole product, including every independent yaw combination, is checked before freezing.
    if set(RECTANGLES) != set(DEVICES):
        raise UnavailableLayout("Office rectangular results are awaiting paired physical screening", "unreleased_rectangles")
    poses = {}
    for name, rect in RECTANGLES.items():
        xy = draw.xy(name, np.asarray(rect, dtype=float).reshape(2, 2) / 1000.)
        yaw = draw.parameter(name + "_yaw_deg", -30., 30.)
        poses[name] = [*xy.tolist(), yaw]
    if "passive_lid_deg" in draw.request:
        if stage not in ("TypeKeys","ClickMouse"):
            raise UnavailableLayout("Only a passive laptop accepts an initial open-lid angle","passive_lid")
        poses["passive_lid_deg"]=draw.parameter("passive_lid_deg",85.,100.)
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
        native_options = {k: v for k, v in options.items() if k != "_workspace_devices"}
        super()._reset_workspace_neighbours(env_idx, {**native_options, "position_layout": near})
        for i in env_idx.tolist():
            for name, actors in self._workspace_neighbours.devices.items():
                x, y, deg = self.profile_rows[i][name]
                a = math.radians(deg + (180 if name == "mouse" else 0)) / 2
                z = shared_desk_bounds()["passive_root_z_m"][name]
                actors[i].set_pose(sapien.Pose([x,y,z], [math.cos(a),0,0,math.sin(a)]))
                if name=="laptop" and "passive_lid_deg" in self.profile_rows[i]:
                    cfg=self._workspace_neighbours.laptop_cfg
                    q=actors[i].qpos.clone()
                    q[:,cfg["hinge_joint_index"]]=cfg["qpos_closed"]+math.radians(self.profile_rows[i]["passive_lid_deg"])
                    actors[i].set_qpos(q)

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


class ApplyLong:
    def _initial_device_offsets(self, env_idx):
        if not self.profile_rows:
            return super()._initial_device_offsets(env_idx)
        row = self.profile_rows[int(env_idx[0])]
        origins = {"laptop": (office_desk_long.LAPTOP_X, 0.), "keyboard": (office_desk_long.KEYBOARD_X, 0.),
                   "mouse": (office_desk_long.MOUSE_X, office_desk_long.MOUSE_Y)}
        return [(row[role][0] - x, row[role][1] - y, math.radians(row[role][2]))
                for role, (x, y) in origins.items()]

    def _forget_native_profile_record(self, i):
        pass

    def _publish_profile_record(self, i, record, info):
        pass

    def profile_objects(self, i):
        return {role: (getattr(self, role), i) for role in DEVICES}
