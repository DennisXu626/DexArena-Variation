"""Opt-in Cabinet & Pouring rectangle environments for single-scene CPU trials."""
import copy
import json

import gymnasium as gym
import numpy as np
import sapien
import torch
from mani_skill.utils.structs import Pose
from scipy.spatial.transform import Rotation

from tasks.cabinet_pouring.cabinet_pouring_long import DEFAULT_ROBOT_UID_LEFT, CabinetPouringLongEnv
from tasks.cabinet_pouring.cabinet_pouring_open_cabinet import CabinetPouringOpenCabinetEnv
from tasks.cabinet_pouring.cabinet_pouring_pick_bottle import CabinetPouringPickBottleEnv
from tasks.cabinet_pouring.cabinet_pouring_unscrew_cap import CabinetPouringUnscrewCapEnv
from tasks.cabinet_pouring.cabinet_pouring_pour_beads import CabinetPouringPourBeadsEnv

from . import open_cabinet_start
from .regions import (EDGES, ORIGIN, SPEC, YAW_MIN, YAW_MAX, UnavailableLayout,
                      inside_table, left_limit_deg, table_xy)
from .shelf import ScreenedShelf


class RectangleScene:
    def __init__(self, *, rectangle=None, print_layout=False, **kwargs):
        if kwargs.get("num_envs", 1) != 1 or kwargs.get("sim_backend", "physx_cpu") not in ("auto", "physx_cpu", "cpu"):
            raise ValueError("Rectangle trials use one CPU physics environment.")
        self.print_layout = print_layout
        self.default_rectangle = {} if rectangle is None else copy.deepcopy(rectangle)
        self.layout_report = {}
        self._layout_ready = False
        super().__init__(**kwargs)

    def reset(self, *, seed=None, options=None):
        options = dict(options or {})
        if {"position_layout", "handle_placement", "_workspace_plan"} & options.keys():
            raise ValueError("Use reset(options={'rectangle': {...}}) for this variation.")
        requested = options.pop("rectangle", self.default_rectangle)
        if not isinstance(requested, dict) or set(requested) - self.request_keys:
            raise ValueError(f"Expected a rectangle mapping with keys from {sorted(self.request_keys)}.")
        normalized = {}
        for name, value in requested.items():
            try:
                a = np.asarray(value, dtype=float)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Invalid value for {name}.") from exc
            if name == "yaw_deg":
                valid = a.shape == () and YAW_MIN <= a <= YAW_MAX
            else:
                valid = a.shape == (2,) and np.all((0 <= a) & (a <= 1))
            if not valid:
                raise ValueError(f"Invalid {name}: {value!r}")
            normalized[name] = a.tolist()
        requested = normalized
        if requested and "reset_to_env_states" in options:
            raise ValueError("Specify either saved states or rectangle coordinates.")
        self.rectangle_request = requested
        self.layout_report = {"requested": copy.deepcopy(requested)}
        self._layout_ready = False
        # Call the base reset so the rectangle classes own layout sampling.
        obs, info = CabinetPouringLongEnv.reset(self, seed=seed, options=options)
        self._layout_ready = True
        self.layout_report["episode_seed"] = int(self._episode_seed[0])
        if "reset_to_env_states" in options:
            self.layout_report["restored"] = True
        self.layout_report["poses_xyz_wxyz"] = self._initial_poses()
        if self.print_layout:
            print("[rectangle] " + json.dumps(self.layout_report), flush=True)
        return obs, {**info, "rectangle_layout": copy.deepcopy(self.layout_report)}

    def step(self, action):
        if not self._layout_ready:
            raise RuntimeError("Call reset successfully before stepping this rectangle scene.")
        return super().step(action)

    def _initial_poses(self):
        actors = {}
        if self.has_cabinet:
            actors["cabinet"] = self.cabinet.pose
        if self.has_bottle:
            actors["bottle"] = self._source_pose()
        if self.has_target:
            actors["bowl"] = self.target.pose
        if self.close_at_start:
            actors.update(table_bottle=self.source_fixed.pose, open_bottle=self.source_open.pose,
                          loose_cap=self.cap_twin.pose)
        return {name: pose.raw_pose[0].tolist() for name, pose in actors.items()}

    close_at_start = False

    def draw_uv(self, name):
        if name in self.rectangle_request:
            return np.asarray(self.rectangle_request[name], dtype=float)
        return self._batched_episode_rng[0].uniform(size=2)

    def table_sample(self, name, key):
        uv = self.draw_uv(key)
        self.layout_report[key] = uv.tolist()
        return table_xy(name, uv)


class CabinetPlacement:
    def _cache_cabinet_geometry(self):
        super()._cache_cabinet_geometry()
        grip = self._door_handle_xyz_nominal.copy()
        grip[2] -= self.cabinet_z
        if self.has_bottle:
            joint = self._cabinets[0].active_joints[0]
            frame = joint.global_pose.to_transformation_matrix()[0].cpu().numpy()
            rotation = Rotation.from_rotvec(frame[:3, 0] * float(self.door_open_qpos[0] - self.door_closed_qpos[0]))
            pivot = frame[:3, 3]
            grip = pivot + rotation.apply(grip - pivot)
        self.reference_handle_offset = grip[:2] - self._cabinet_pose.p[:2]

    def draw_cabinet(self):
        uv = self.draw_uv("cabinet_uv")
        xy = ORIGIN + uv @ EDGES
        requested = self.rectangle_request.get("yaw_deg")
        if requested is None:
            requested = float(self._batched_episode_rng[0].uniform(YAW_MIN, YAW_MAX))
        limit = left_limit_deg(xy, self.reference_handle_offset)
        applied = max(float(requested), limit)
        self.layout_report.update(cabinet_uv=uv.tolist(), cabinet_xy_m=xy.tolist(),
                                  requested_yaw_deg=float(requested), yaw_deg=applied, left_limit_deg=limit)
        return xy, applied


class OpenCabinet(CabinetPlacement, RectangleScene, CabinetPouringOpenCabinetEnv):
    request_keys = {"cabinet_uv", "yaw_deg"}

    def __init__(self, *, robot_uids=DEFAULT_ROBOT_UID_LEFT, **kwargs):
        if robot_uids != DEFAULT_ROBOT_UID_LEFT:
            raise ValueError("The rectangle start screen requires the left angled Sharpa arm.")
        super().__init__(robot_uids=robot_uids, handle_workspace=False, **kwargs)

    def _initialize_episode(self, env_idx, options):
        self._arm_seed = int(self._batched_episode_rng[0].randint(2**31))
        super()._initialize_episode(env_idx, options)

    def _initial_robot_qpos(self, batch_size):
        # Keep the arm draw reproducible and independent of other Torch randomization.
        with torch.random.fork_rng(devices=[]):
            torch.random.default_generator.manual_seed(self._arm_seed)
            return super()._initial_robot_qpos(batch_size)

    def _initialize_cabinet(self, env_idx, b, door_open=False, layout=None):
        # The native workspace reset has already placed the robot.
        robot = self.agent.robot
        names = [joint.name for joint in robot.get_active_joints()]
        arm_indices = [names.index(name) for name in self.agent.arm_joint_names]
        arm_qpos = robot.qpos[0, arm_indices].cpu().numpy()
        draw_count = 1 if self.rectangle_request else open_cabinet_start.MAX_PLACEMENT_DRAWS
        for _ in range(draw_count):
            xy, yaw = self.draw_cabinet()
            plan = np.array([[*xy, yaw]], dtype=np.float32)
            gap = open_cabinet_start.clearance_mm(plan[0, :2], plan[0, 2], arm_qpos)
            self.layout_report.update(arm_seed=self._arm_seed, start_gap_mm=gap,
                                      start_arm_qpos_rad=arm_qpos.tolist())
            if gap >= open_cabinet_start.MIN_START_CLEARANCE_MM:
                return super()._initialize_cabinet(env_idx, b, door_open=door_open, layout=plan)
        raise UnavailableLayout(f"Closed cabinet start clearance {gap:.1f} mm at XY {xy}, yaw {yaw:g}.")


class TableRegions:
    place_center_xy = tuple(SPEC["bottle"]["center_m"])
    place_radius = SPEC["bottle"]["support_disc_m"]
    cap_place_center_xy = tuple(SPEC["cap"]["center_m"])
    cap_place_radius = SPEC["cap"]["accepted_disc_m"]
    target_center_xy = tuple(SPEC["bowl"]["center_m"])

    def _placed_bottle_xyz(self, b):
        xy = self.table_sample("bottle", "bottle_uv")
        return self._table_bottle_xyz(b, torch.as_tensor(xy, dtype=torch.float32, device=self.device)[None])

    def _place_target(self, b, layout=None):
        super()._place_target(b, self.table_sample("bowl", "bowl_uv")[None])

    def _load_placement_region_marker(self):
        self.placement_region_markers = {}
        self.placement_region_marker = None
        if not self.show_guidance_markers:
            return
        colors = {"bottle": [.05, .80, .10, 1.], "cap": [.37, .63, .94, 1.], "bowl": [1., .74, .12, 1.]}
        for name in self.marker_names:
            spec = SPEC[name]
            half = spec["half_side_m"]
            builder = self.scene.create_actor_builder()
            builder.add_box_visual(pose=sapien.Pose(p=[0, 0, .0006]), half_size=[half, half, .0005],
                                   material=sapien.render.RenderMaterial(base_color=colors[name], roughness=.8))
            builder.initial_pose = sapien.Pose(p=[*spec["center_m"], 0.])
            marker = builder.build_kinematic(name=f"{name}_placement_region")
            self.remove_from_state_dict_registry(marker)
            self.placement_region_markers[name] = marker
        if len(self.marker_names) == 1:
            self.placement_region_marker = self.placement_region_markers[self.marker_names[0]]


class PickBottle(ScreenedShelf, CabinetPlacement, TableRegions, RectangleScene, CabinetPouringPickBottleEnv):
    request_keys = {"cabinet_uv", "yaw_deg", "shelf_uv"}
    marker_names = ("bottle",)

    def _bottle_placed(self, source_pose, source_upright, settled):
        native = super()._bottle_placed(source_pose, source_upright, settled)
        return native & inside_table("bottle", source_pose.p[:, :2])


class UnscrewCap(TableRegions, RectangleScene, CabinetPouringUnscrewCapEnv):
    request_keys = {"bottle_uv"}
    marker_names = ("bottle", "cap")

    def _qualify_control_steps(self, candidate, count_attr, last_step_attr, hold_steps):
        if count_attr == "_cap_place_hold_count":
            candidate = candidate & inside_table("cap", self._cap_p()[:, :2])
        return super()._qualify_control_steps(candidate, count_attr, last_step_attr, hold_steps)


class PourBeads(TableRegions, RectangleScene, CabinetPouringPourBeadsEnv):
    request_keys = {"bottle_uv", "bowl_uv"}
    placement_region = "bottle"
    marker_names = ("bottle", "bowl")


class Overview(PickBottle):
    has_target = True
    close_at_start = True
    request_keys = PickBottle.request_keys | {"bottle_uv", "open_bottle_uv", "cap_uv", "bowl_uv"}
    marker_names = ("bottle", "cap", "bowl")

    def _load_particles(self):
        size = self.num_particles
        self.num_particles = 3 * size
        try:
            super()._load_particles()
        finally:
            self.num_particles = size
        self.table_fills = self.particles[size:2*size], self.particles[2*size:]
        self.particles = self.particles[:size]

    def _initialize_episode(self, env_idx, options):
        super()._initialize_episode(env_idx, options)
        # Sample the pinned bottle first so separating a random duplicate never moves it.
        keys = ["bottle_uv", "open_bottle_uv"]
        if "open_bottle_uv" in self.rectangle_request:
            keys.reverse()
        xy = {keys[0]: self.table_sample("bottle", keys[0])}
        for _ in range(1 if keys[1] in self.rectangle_request else 128):
            xy[keys[1]] = self.table_sample("bottle", keys[1])
            if np.linalg.norm(xy[keys[0]] - xy[keys[1]]) > 2*self.bottle_box[1, 0] + .001:
                break
        else:
            raise UnavailableLayout("Two requested tabletop bottle centers overlap.")
        template = self.source.pose.p
        fixed, opened = [self._table_bottle_xyz(1, template.new_tensor(xy[k])[None])
                         for k in ("bottle_uv", "open_bottle_uv")]
        q = template.new_tensor([[1., 0., 0., 0.]])
        self.bottle_screw_fixed.set_root_pose(Pose.create_from_pq(p=fixed, q=q))
        self.source_open.set_pose(Pose.create_from_pq(p=opened, q=q))
        cap = template.new_tensor([[*self.table_sample("cap", "cap_uv"), -self.cap_z_lo + .001]])
        self.cap_twin.set_pose(Pose.create_from_pq(p=cap, q=q))
        for actor in (self.source, self.cap, self.source_fixed, self.cap_fixed, self.source_open, self.cap_twin):
            self._set_render_visibility(actor, 0, 1.)
        for actor in (self.source_open, self.cap_twin):
            self._set_actor_gravity(actor, 0, False)
        self._place_target(1)
        for pos, group in zip((fixed, opened), self.table_fills):
            for original, bead in zip(self.particles, group):
                state = original.get_state().clone()
                state[:, :3] += pos - template
                bead.set_state(state, env_idx=env_idx)

    def evaluate(self):
        return {"success": torch.zeros(self.num_envs, dtype=torch.bool, device=self.device)}

    def _get_obs_extra(self, info):
        return {"tcp_pose": self.agent.tcp.pose.raw_pose}

    def compute_sparse_reward(self, obs, action, info):
        return info["success"].float()


STAGES = {"open": OpenCabinet, "pick": PickBottle, "cap": UnscrewCap, "pour": PourBeads, "overview": Overview}


def register(stage):
    cls = STAGES[stage]
    env_id = f"CabinetPouring{cls.__name__}Rectangles-Sharpa-v1"
    source_name = "PickBottle" if stage == "overview" else cls.__name__
    spec = gym.spec(f"CabinetPouring{source_name}-Sharpa-v1")
    if env_id not in gym.registry:
        gym.register(env_id, entry_point=cls, kwargs=dict(spec.kwargs), order_enforce=spec.order_enforce,
                     max_episode_steps=None if stage == "overview" else spec.max_episode_steps,
                     disable_env_checker=spec.disable_env_checker, additional_wrappers=spec.additional_wrappers)
    return env_id
