"""Wide, operator-accepted Cabinet & Pouring placements and the combined preview."""
import secrets

import gymnasium as gym
import numpy as np
import sapien
import torch
from mani_skill.utils.structs import Pose
from scipy.spatial.transform import Rotation
from tasks.cabinet_pouring import start_clearance
from tasks.cabinet_pouring.cabinet_pouring_long import (
    BOTTLE_PLACE_TILT_COS, CAP_BOTTOM_MAX_Z, CabinetPouringLongEnv, link_piece_bounds, sample_disc_xy,
)
from tasks.cabinet_pouring.cabinet_pouring_open_cabinet import CabinetPouringOpenCabinetEnv
from tasks.cabinet_pouring.cabinet_pouring_pick_bottle import CabinetPouringPickBottleEnv
from tasks.cabinet_pouring.cabinet_pouring_unscrew_cap import CabinetPouringUnscrewCapEnv
from tasks.cabinet_pouring.cabinet_pouring_pour_beads import CabinetPouringPourBeadsEnv

from tools.variation.cabinet_rectangles.reach import RightArmReach, separated
from tools.variation.cabinet_rectangles.regions import CAB, SPEC, YAW_MIN, YAW_MAX, left_limit_deg
from tools.variation.cabinet_rectangles.shelf import collision_boxes

ORIGIN = np.asarray(CAB["origin_cm"])
EDGES = np.asarray(CAB["edges_cm"])
TRIANGLE_EDGES = np.stack([EDGES[0], np.asarray(CAB["handle_polygon_tip_cm"]) - ORIGIN])
triangle_area = abs(np.linalg.det(TRIANGLE_EDGES)) / 2
TRIANGLE_PROBABILITY = triangle_area / (abs(np.linalg.det(EDGES)) + triangle_area)
BOWL_CENTER_XY = tuple(SPEC["bowl"]["center_m"])
BOWL_CENTER_RADIUS = SPEC["bowl"]["accepted_disc_m"]


class TablePlacementRegions:
    place_center_xy = tuple(SPEC["bottle"]["center_m"])
    place_radius = SPEC["bottle"]["support_disc_m"]
    cap_place_center_xy = tuple(SPEC["cap"]["center_m"])
    cap_place_radius = SPEC["cap"]["accepted_disc_m"]


def sample_xy_cm(rng):
    if rng.random() < TRIANGLE_PROBABILITY:
        uv = rng.random(2)
        if uv.sum() > 1:
            uv = 1 - uv
        return "triangle", ORIGIN + uv @ TRIANGLE_EDGES
    return "rectangle", ORIGIN + rng.random(2) @ EDGES


class OpenCabinet(CabinetPouringOpenCabinetEnv):
    def __init__(self, *, random_seed=None, requested_yaw=None, **kwargs):
        if kwargs.get("num_envs", 1) != 1:
            raise ValueError("This VR region uses one environment.")
        if random_seed is not None and (not isinstance(random_seed, (int, np.integer)) or random_seed < 0):
            raise ValueError("Use a nonnegative integer random seed.")
        if requested_yaw is not None and not YAW_MIN <= requested_yaw <= YAW_MAX:
            raise ValueError("Requested world yaw must be between -15 and +15 degrees.")
        self.run_seed = secrets.randbits(32) if random_seed is None else int(random_seed)
        self.requested_yaw = requested_yaw
        super().__init__(handle_workspace=True, **kwargs)

    def reset(self, *, seed=None, options=None):
        # The continuous-yaw plan is built in _initialize_episode. State restores
        # use the base reset path and do not consume a placement draw.
        return CabinetPouringLongEnv.reset(self, seed=seed, options=options)

    def _initialize_episode(self, env_idx, options):
        if {"position_layout", "handle_placement"} & options.keys():
            raise ValueError("This region samples its own cabinet and handle placement.")
        episode_draw = int(self._batched_episode_rng[0].randint(2**31))
        rng = np.random.default_rng([self.run_seed, episode_draw])
        arm_seed = int(rng.integers(2**31))
        arm = self._workspace_arm_draw(arm_seed)
        q = arm.detach().cpu().numpy()
        grip_offset = self._door_handle_xyz_nominal[:2] - self._cabinet_pose.p[:2]
        for _ in range(start_clearance.MAX_PLACEMENT_DRAWS):
            part, xy_cm = sample_xy_cm(rng)
            xy = xy_cm / 100
            requested = self.requested_yaw if self.requested_yaw is not None else float(rng.uniform(YAW_MIN, YAW_MAX))
            limit = left_limit_deg(xy, grip_offset)
            applied = max(requested, limit)
            gap = start_clearance.clearance(xy, applied, q, q)[0][0]
            if gap >= start_clearance.MIN_START_CLEARANCE_MM:
                plan = np.asarray([[*xy, applied]], dtype=np.float32), arm[None]
                super()._initialize_episode(env_idx, {**options, "_workspace_plan": plan})
                self.cabinet_trial = dict(point=part, cabinet_xy_m=xy.tolist(), requested_yaw_deg=requested,
                                          yaw_deg=applied, left_limit_deg=limit, random_seed=self.run_seed,
                                          arm_seed=arm_seed, start_gap_mm=gap)
                return
        raise ValueError(f"No clear cabinet placement for arm seed {arm_seed}, session {self.run_seed}.")


class ShelfBottleLayout(CabinetPouringPickBottleEnv):
    """Sample an open-cabinet layout with a reachable second-shelf bottle."""
    _layout_yaw_used = True

    def __init__(self, *, random_seed=None, requested_yaw=None, **kwargs):
        if kwargs.get("num_envs", 1) != 1:
            raise ValueError("The screened shelf trial uses one CPU environment.")
        if requested_yaw is not None and not YAW_MIN <= requested_yaw <= YAW_MAX:
            raise ValueError("Requested yaw is outside the signed world-yaw range.")
        self.requested_yaw = requested_yaw
        self.run_seed = secrets.randbits(32) if random_seed is None else int(random_seed)
        super().__init__(**kwargs)

    def _initialize_episode(self, env_idx, options):
        if {"position_layout", "handle_placement"} & options.keys():
            raise ValueError("This trial samples its own cabinet pose.")
        seed = int(self._batched_episode_rng[0].randint(2**31))
        self.pose_rng = np.random.default_rng([self.run_seed, seed])
        super()._initialize_episode(env_idx, options)

    def _shelf_bottle_xyz(self, b, cabinet_xy_offset, layout=None):
        return super()._shelf_bottle_xyz(b, cabinet_xy_offset, self.trial_layout)

    def _cache_cabinet_geometry(self):
        super()._cache_cabinet_geometry()
        # Native closed-door grasp point at construction, before the cabinet
        # is raised from its construction pose to its tabletop support height.
        grip = self._door_handle_xyz_nominal.copy()
        grip[2] -= self.cabinet_z
        if self.has_bottle:
            # Pick starts open. Transport the same material point around the
            # real hinge rather than using a closed-door marker for an open door.
            joint = self._cabinets[0].active_joints[0]
            frame = joint.global_pose.to_transformation_matrix()[0].detach().cpu().numpy()
            axis, pivot = frame[:3, 0], frame[:3, 3]
            opening = float(self.door_open_qpos[0] - self.door_closed_qpos[0])
            grip = pivot + Rotation.from_rotvec(axis * opening).apply(grip - pivot)
        self.reference_handle_offset = grip[:2] - self._cabinet_pose.p[:2]

    def sample_cabinet(self, rng):
        part, xy_cm = sample_xy_cm(rng)
        xy = xy_cm / 100
        requested = self.requested_yaw
        if requested is None:
            requested = float(rng.uniform(YAW_MIN, YAW_MAX))
        limit = left_limit_deg(xy, self.reference_handle_offset)
        self.yaw_request_deg, self.yaw_limit_deg = requested, limit
        return part, xy, max(requested, limit)

    def _cache_bottle_geometry(self):
        super()._cache_bottle_geometry()
        body = self._collision_vertices_local(self.source)
        cap = self._cap_collision_vertices_local.cpu().numpy() + [0., 0., self.cap_mount_z]
        capped = np.vstack((body, cap))
        radius = np.linalg.norm(capped[:, :2], axis=1).max()
        self.bottle_box = np.array([[-radius, -radius, capped[:, 2].min()],
                                    [radius, radius, capped[:, 2].max()]])
        self.arm_reach = None  # The native arm must have received its first workspace reset.

    def _shelf_geometry(self, cabinet_pose):
        cabinet = self._cabinets[0]
        body = link_piece_bounds(cabinet.links_map['link_1'], relative_to=cabinet_pose)
        door = link_piece_bounds(cabinet.links_map['link_0'], relative_to=cabinet_pose)
        top = self.shelf_ceiling_z - cabinet_pose.p[2]
        sizes = body[:, 1] - body[:, 0]
        panel, = body[(np.abs(body[:, 1, 2] - top) < .0001) &
                      (sizes[:, 0] > .2) & (sizes[:, 1] > .2) & (sizes[:, 2] < .03)]
        return panel[:, :2], np.concatenate((body, door))

    def _initialize_cabinet(self, env_idx, b, door_open=False, layout=None):
        robot = self.agent.robot
        if self.arm_reach is None:
            self.arm_reach = RightArmReach(self)
        initial_arm = collision_boxes(robot.get_links())
        base = robot.pose.to_transformation_matrix()[0].cpu().numpy().astype(float)
        base_inv = np.linalg.inv(base)
        for cabinet_draw in range(1, start_clearance.MAX_PLACEMENT_DRAWS + 1):
            part, xy, yaw = self.sample_cabinet(self.pose_rng)
            # Use a separate bottle stream for this cabinet. Consume the same
            # two draws as the baseline's independent uniform shelf coordinates.
            entropy = self.pose_rng.random(2)
            rng = np.random.default_rng((entropy * 2**32).astype(np.uint32))
            self.trial_layout = np.array([[*xy, yaw, 0., 0.]], dtype=np.float32)
            offset = CabinetPouringLongEnv._initialize_cabinet(self, env_idx, b, door_open, self.trial_layout)
            if not separated(initial_arm, collision_boxes(self._cabinets[0].get_links())):
                continue

            p = self.cabinet.pose
            cabinet = sapien.Pose(p=p.p[0].cpu().numpy(), q=p.q[0].cpu().numpy())
            shelf, obstacles = self._shelf_geometry(cabinet)
            footprint = self._source_bottom_support_radius + .0001
            low, high = shelf[0] + footprint, shelf[1] - footprint
            mouth_x = shelf[0, 0] - .065
            transform = cabinet.to_transformation_matrix().astype(float)
            base_from_cabinet = base_inv @ transform
            origin_z = self.shelf_ceiling_z - cabinet.p[2] - self.source_z_lo + .001
            points = rng.uniform(low, high, (48, 2))
            # Give a small remaining reachable strip a second chance at the mouth.
            front = rng.uniform(low, [min(low[0] + .04, high[0]), high[1]], (16, 2))
            for bottle_draw, local in enumerate(np.vstack((points, front)), 1):
                origin = np.r_[local, origin_z]
                world = transform[:3, :3] @ origin + transform[:3, 3]
                if not separated(self.bottle_box[None] + world, initial_arm):
                    continue
                # Swept envelope of the capped bottle, including its lift on exit.
                sweep = self.bottle_box + origin
                sweep[0, 0] = mouth_x + self.bottle_box[0, 0]
                sweep[1, 2] += .015
                if not separated(sweep[None], obstacles):
                    continue
                if not self.arm_reach.path(base_from_cabinet, obstacles, origin + [0., 0., .01], mouth_x):
                    continue
                self.trial_layout[0, 3:] = local
                self.cabinet_trial = dict(point=part, cabinet_xy_m=xy.tolist(), yaw_deg=yaw,
                                         requested_yaw_deg=self.yaw_request_deg, left_limit_deg=self.yaw_limit_deg,
                                         shelf_xy_m=local.tolist(), cabinet_draw=cabinet_draw, bottle_draw=bottle_draw)
                return offset
        raise ValueError(f"No screened shelf grasp found within the trial budget, seed {self.run_seed}.")


class PickBottle(TablePlacementRegions, ShelfBottleLayout):
    def _cache_bottle_geometry(self):
        super()._cache_bottle_geometry()
        tilt = np.sqrt(1. - BOTTLE_PLACE_TILT_COS**2)
        bottle_outer = self.bottle_box[1, 0] + np.max(abs(self.bottle_box[:, 2])) * tilt
        self.bottle_region_envelope = self.place_radius - self._source_bottom_support_radius + bottle_outer
        loose_cap = self._collision_vertices_local(self.cap_twin)
        cap_outer = np.linalg.norm(loose_cap, axis=1).max()
        self.cap_region_envelope = self.cap_place_radius + cap_outer
        self.resting_cap_top = CAP_BOTTOM_MAX_Z + 2 * cap_outer

    def _shelf_geometry(self, cabinet_pose):
        shelf, boxes = super()._shelf_geometry(cabinet_pose)
        # Each box encloses a real convex collision piece in cabinet-local axes.
        # Check both tabletop regions against the already-open door and body.
        rotation = cabinet_pose.to_transformation_matrix()[:2, :2]
        # Only pieces low enough to meet a resting cap can collide with it.
        low_boxes = boxes[boxes[:, 0, 2] + cabinet_pose.p[2] <= self.resting_cap_top]
        for name, xy, radius, obstacles in (
            ("bottle", self.place_center_xy, self.bottle_region_envelope, boxes),
            ("cap", self.cap_place_center_xy, self.cap_region_envelope, low_boxes),
        ):
            center = rotation.T @ (np.asarray(xy) - cabinet_pose.p[:2])
            outside = np.maximum(np.maximum(obstacles[:, 0, :2] - center, center - obstacles[:, 1, :2]), 0.)
            if np.any(np.linalg.norm(outside, axis=1) <= radius):
                raise ValueError(f"Open cabinet collision geometry intersects the tabletop {name} region.")
        return shelf, boxes


class UnscrewCap(TablePlacementRegions, CabinetPouringUnscrewCapEnv):
    pass


class PourBeads(TablePlacementRegions, CabinetPouringPourBeadsEnv):
    target_center_xy = BOWL_CENTER_XY

    def _initialize_episode(self, env_idx, options):
        # The upstream position_layout validator uses the original bowl disc.
        # Consume world coordinates here and pass other reset options through.
        options = dict(options)
        layout = options.pop("position_layout", None)
        center = np.asarray(self.target_center_xy)
        centers = []
        for i in env_idx.tolist():
            if layout is None:
                angle, area = self._batched_episode_rng[i].uniform(size=2)
                theta = 2 * np.pi * angle
                xy = center + BOWL_CENTER_RADIUS * np.sqrt(area) * np.array([np.cos(theta), np.sin(theta)])
            else:
                row = layout.get(str(i), {})
                xy = np.asarray(row.get("bowl_xy_m"), dtype=float)
                if (set(row) != {"bowl_xy_m"} or xy.shape != (2,) or not np.isfinite(xy).all()
                        or np.linalg.norm(xy - center) > BOWL_CENTER_RADIUS + 1e-8):
                    raise ValueError(f"Invalid bowl_xy_m for environment {i}: expected the right-hand bowl disc.")
            centers.append(xy)
        self._reset_bowl_centers = np.stack(centers)
        super()._initialize_episode(env_idx, options)

    def _place_target(self, b, layout=None):
        super()._place_target(b, self._reset_bowl_centers)


class Overview(PickBottle):
    has_target = True
    target_center_xy = BOWL_CENTER_XY
    bowl_center_radius = BOWL_CENTER_RADIUS
    placement_region = "bottle"

    def _load_particles(self):
        # Build three native fills with unique actor names / identical contacts.
        size = self.num_particles
        self.num_particles = 3 * size
        try:
            super()._load_particles()
        finally:
            self.num_particles = size
        self.table_fills = (self.particles[size:2 * size], self.particles[2 * size:])
        self.particles = self.particles[:size]

    def _initialize_cabinet(self, env_idx, b, door_open=False, layout=None):
        # Use the right-arm reach screen with the cabinet open. Close the hinge
        # at that same pose and check the initial door against the arm and bottle.
        arm_boxes = collision_boxes(self.agent.robot.get_links())
        for _ in range(64):
            offset = super()._initialize_cabinet(env_idx, b, door_open=True, layout=layout)
            self.cabinet.set_qpos(self.cabinet.get_qlimits()[:, :, 0].clone())
            self.cabinet.set_qvel(torch.zeros_like(self.cabinet.get_qpos()))
            door = self._cabinets[0].links_map["link_0"]
            root = self.cabinet.pose.sp
            shelf_xyz = self._shelf_bottle_xyz(b, offset)[0].cpu().numpy()
            local = (root.inv() * sapien.Pose(p=shelf_xyz)).p
            if (separated(arm_boxes, link_piece_bounds(door))
                    and separated(self.bottle_box[None] + local, link_piece_bounds(door, relative_to=root))):
                return offset
        raise ValueError("Could not find a closed-door start clear of the arm and shelf bottle.")

    def _initialize_episode(self, env_idx, options):
        super()._initialize_episode(env_idx, options)
        with torch.device(self.device):
            # Draw from the native tabletop disc. Exclude only starts where
            # the second bottle would spawn in contact with the first.
            fixed = self._placed_bottle_xyz(1)
            for _ in range(128):
                opened = self._placed_bottle_xyz(1)
                if torch.linalg.norm(fixed[:, :2] - opened[:, :2]) > 2 * self.bottle_box[1, 0] + .001:
                    break
            else:
                raise ValueError("Could not separate the two tabletop bottles.")
            q = fixed.new_tensor([[1., 0., 0., 0.]])
            self.bottle_screw_fixed.set_root_pose(Pose.create_from_pq(p=fixed, q=q))
            self.source_open.set_pose(Pose.create_from_pq(p=opened, q=q))
            cap_pos = fixed.clone()
            cap_pos[:, :2] = sample_disc_xy(self.cap_place_center_xy, self.cap_place_radius, 1)
            cap_pos[:, 2] = -self.cap_z_lo + .001
            self.cap_twin.set_pose(Pose.create_from_pq(p=cap_pos, q=q))
            for actor in (self.source, self.cap, self.source_fixed, self.cap_fixed, self.source_open, self.cap_twin):
                self._set_render_visibility(actor, 0, 1.)
            for actor in (self.source_open, self.cap_twin):
                self._set_actor_gravity(actor, 0, False)

            self._place_target(1, sample_disc_xy(self.target_center_xy, self.bowl_center_radius, 1).cpu().numpy())
            for xyz, group in zip((fixed, opened), self.table_fills):
                delta = xyz - self.source.pose.p
                for template, bead in zip(self.particles, group):
                    state = template.get_state().clone()
                    state[:, :3] += delta
                    bead.set_state(state, env_idx=env_idx)

    def evaluate(self):
        # This inspection scene keeps the three representations active together;
        # manipulation must never trigger a task-stage swap or automatic reset.
        return {"success": torch.zeros(self.num_envs, dtype=torch.bool, device=self.device)}

    def _get_obs_extra(self, info):
        return {"tcp_pose": self.agent.tcp.pose.raw_pose}

    def compute_sparse_reward(self, obs, action, info):
        return info["success"].float()


STAGES = {"open": OpenCabinet, "pick": PickBottle, "cap": UnscrewCap, "pour": PourBeads, "overview": Overview}


def register(stage):
    cls = STAGES[stage]
    env_id = f"CabinetPouring{cls.__name__}Wide-Sharpa-v1"
    source_name = "PickBottle" if stage == "overview" else cls.__name__
    source = gym.spec(f"CabinetPouring{source_name}-Sharpa-v1")
    if env_id not in gym.registry:
        gym.register(env_id, entry_point=cls, kwargs=dict(source.kwargs),
                     max_episode_steps=None if stage == "overview" else source.max_episode_steps,
                     order_enforce=source.order_enforce, disable_env_checker=source.disable_env_checker,
                     additional_wrappers=source.additional_wrappers)
    return env_id
