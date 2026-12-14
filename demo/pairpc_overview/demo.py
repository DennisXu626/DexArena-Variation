"""Desktop inspection of simultaneous Cabinet & Pouring resets. Run with Python in ms3."""
import json
import secrets
import time
from contextlib import closing
from pathlib import Path

import gymnasium as gym
import numpy as np
import pinocchio as pin
import sapien
import torch
from mani_skill.utils import sapien_utils
from mani_skill.utils.structs import Pose
from scipy.linalg import solve
from scipy.spatial.transform import Rotation
from tasks.cabinet_pouring.cabinet_pouring_long import (
    BOTTLE_PLACE_TILT_COS, CAP_BOTTOM_MAX_Z, CabinetPouringLongEnv, link_piece_bounds, sample_disc_xy,
)
from tasks.cabinet_pouring.cabinet_pouring_pick_bottle import CabinetPouringPickBottleEnv
# Same drawing limit as start_clearance.py at 7bed7d2 (not present on main).
MAX_PLACEMENT_DRAWS = 48


LAYOUT = json.loads(Path(__file__).with_name("layout.json").read_text(encoding="utf-8"))
cabinet = LAYOUT["cabinet"]
ORIGIN = np.array(cabinet["origin_xy_cm"])
EDGES = np.array(cabinet["rectangle_edges_xy_cm"])
TIP = np.array(cabinet["triangle_tip_xy_cm"])
TRIANGLE_EDGES = np.stack([EDGES[0], TIP - ORIGIN])
rect_det, tri_det = np.linalg.det(EDGES), np.linalg.det(TRIANGLE_EDGES)
if rect_det * tri_det >= 0:
    raise ValueError("The rectangle and triangle must be on opposite sides of their shared edge.")
triangle_area = abs(tri_det) / 2
TRIANGLE_PROBABILITY = triangle_area / (abs(rect_det) + triangle_area)

long_edge, short_edge = EDGES
ROOT_POLYGON_M = np.array([ORIGIN, TIP, ORIGIN + long_edge, ORIGIN + long_edge + short_edge,
                           ORIGIN + short_edge]) / 100
edges = np.roll(ROOT_POLYGON_M, -1, axis=0) - ROOT_POLYGON_M
INWARD_NORMALS = np.column_stack([edges[:, 1], -edges[:, 0]]) / np.linalg.norm(edges, axis=1)[:, None]
REFERENCE_YAW = cabinet["reference_yaw_deg"]
YAW_MIN, YAW_MAX = cabinet["yaw_min_deg"], cabinet["yaw_max_deg"]
if not YAW_MIN <= YAW_MAX <= REFERENCE_YAW:
    raise ValueError("Handle limits are defined by a leftward sweep from the reference yaw.")
ENV_ID = "CabinetPouringOverview-Sharpa-v1"


def sample_xy_cm(rng):
    if rng.random() < TRIANGLE_PROBABILITY:
        uv = rng.random(2)
        if uv.sum() > 1:
            uv = 1 - uv
        return "triangle", ORIGIN + uv @ TRIANGLE_EDGES
    return "rectangle", ORIGIN + rng.random(2) @ EDGES


def left_limit_deg(root_xy, reference_handle_offset):
    """First boundary reached when turning left from the known admissible +15 degrees."""
    hx, hy = reference_handle_offset
    # For each half-plane, the rotating grasp point has signed margin
    # A*cos(t) + B*sin(t) + C, where t is travel to the left from the reference.
    cos_coeff = INWARD_NORMALS @ reference_handle_offset
    sin_coeff = INWARD_NORMALS @ np.array([hy, -hx])
    constant = np.sum(INWARD_NORMALS * (root_xy - ROOT_POLYGON_M - reference_handle_offset), axis=1)
    ratio = -constant / np.hypot(cos_coeff, sin_coeff)
    crossed = np.abs(ratio) <= 1
    phase = np.arctan2(sin_coeff[crossed], cos_coeff[crossed])
    arc = np.arccos(ratio[crossed])
    roots = np.mod(np.r_[phase - arc, phase + arc], 2*np.pi)
    travel = np.deg2rad(REFERENCE_YAW - YAW_MIN)
    stops = np.r_[0., np.sort(roots[(roots > 0.) & (roots < travel)]), travel]
    # Testing the intervals also handles a tangency or a corner lying on two
    # edges. An isolated touch does not cut off otherwise valid angles.
    for first, last in zip(stops[:-1], stops[1:]):
        mid = (first + last) / 2
        if np.min(cos_coeff*np.cos(mid) + sin_coeff*np.sin(mid) + constant) < -1.e-12:
            return float(REFERENCE_YAW - np.rad2deg(first))
    return YAW_MIN


def collision_boxes(links):
    pieces = (link_piece_bounds(link) for link in links)
    return np.concatenate([boxes for boxes in pieces if boxes.size])


def separated(boxes, obstacles):
    """Whether two collections of AABBs in the same frame are disjoint."""
    return not np.any(np.all((boxes[:, None, 0] <= obstacles[:, 1]) &
                             (boxes[:, None, 1] >= obstacles[:, 0]), axis=-1))


def axis_frame(forward, left):
    y = left / np.linalg.norm(left)
    x = forward - (forward @ y) * y
    x /= np.linalg.norm(x)
    return np.column_stack((x, y, np.cross(x, y)))


class RightArmReach:
    """A scratch FK model with the real arm limits and a partly flexed Sharpa hand.

    The live articulation and its reset configuration are never used for IK writes.
    The grasp frame lies midway between the thumb and index, pointing out of the palm.
    """
    def __init__(self, env):
        robot = env.agent.robot
        raw = robot._objs[0]
        pm = raw.create_pinocchio_model()
        home = raw.qpos.copy()
        joints = robot.get_active_joints()
        idx = {j.name: i for i, j in enumerate(joints)}
        arm = [idx[n] for n in env.agent.arm_joint_names]
        # Partly close the fingers so the pinch straddles the bottle body.
        for i, joint in enumerate(joints):
            if joint.name.endswith(('MCP_FE', 'PIP', 'DIP', 'thumb_IP', 'thumb_CMC_FE')):
                home[i] = np.clip(.37, *raw.get_qlimits()[i])
        locked_cols = {pm.index_s2p[i] for i in range(len(joints)) if i not in arm}
        lock = [j for j in range(1, pm.model.njoints) if pm.model.idx_vs[j] in locked_cols]
        self.model = m = pin.buildReducedModel(pm.model, lock, pm.q_s2p(home))
        self.home = home[arm].astype(float)
        self.low, self.high = raw.get_qlimits()[arm].T
        links = robot.get_links()
        frames = {}
        for i, link in enumerate(links):
            frame_name = pm.model.frames[int(pm.link_id_to_frame_index[i])].name
            frames[link.name] = m.frames[m.getFrameId(frame_name)].copy()
        thumb, index = (frames[n].placement.translation for n in
                        ('right_thumb_fingertip', 'right_index_fingertip'))
        palm = frames['right_hand_wrist']
        center = (thumb + index) / 2
        basis = axis_frame(center - palm.placement.translation, thumb - index)
        self.pinch_span = np.linalg.norm(thumb - index)
        grip = pin.SE3(basis, center)
        self.frame = m.addFrame(pin.Frame("bottle_grasp", palm.parentJoint, grip, pin.OP_FRAME))
        self.data = m.createData()

        # Collision pieces retain their own local axes even for the locked fingers.
        parents, centers, axes = [], [], []
        for link in links:
            f = frames[link.name]
            if f.parentJoint == 0:
                continue  # Fixed chassis screened at reset; only moving links here.
            for shape in link._objs[0].get_collision_shapes():
                pts = shape.vertices * shape.scale
                low, high = pts.min(0), pts.max(0)
                t = f.placement.homogeneous @ shape.local_pose.to_transformation_matrix()
                centers.append(t[:3, :3] @ ((low + high) / 2) + t[:3, 3])
                axes.append(t[:3, :3] * ((high - low) / 2))
                parents.append(f.parentJoint)
        self.parents = np.array(parents)
        self.centers, self.axes = np.array(centers), np.array(axes)

        # Upper bound from shoulder to joint 7. Over each 2-link span only the
        # intervening roll changes its length. Parallel components stay fixed.
        pin.forwardKinematics(m, self.data, self.home)
        transforms = self.data.oMi
        self.shoulder = transforms[2].translation.copy()
        self.flange_reach = np.linalg.norm(transforms[7].translation - transforms[6].translation)
        for i in (3, 5):
            axis = transforms[i].rotation @ pin.computeJointJacobian(m, self.data, self.home, i)[3:, i-1]
            before = transforms[i].translation - transforms[i-1].translation
            after = transforms[i+1].translation - transforms[i].translation
            transverse = np.linalg.norm(np.cross(before, axis)) + np.linalg.norm(np.cross(after, axis))
            self.flange_reach += np.hypot((before + after) @ axis, transverse)
        self.grip_to_flange = grip.inverse().translation.copy()

    def _solve(self, target, q):
        """Damped local Jacobian IK, with a bounded step and the physical joint stops."""
        m, data = self.model, self.data
        q = q.copy()
        for _ in range(40):
            pin.forwardKinematics(m, data, q)
            current = pin.updateFramePlacement(m, data, self.frame)
            error = pin.log6(current.actInv(target)).vector
            if np.linalg.norm(error[:3]) < .004 and np.linalg.norm(error[3:]) < .035:
                return q
            jac = pin.computeFrameJacobian(m, data, q, self.frame, pin.LOCAL)
            system = jac @ jac.T
            system.flat[::7] += .0004
            dq = jac.T @ solve(system, error, assume_a='pos', check_finite=False)
            q = np.clip(q + dq / max(1., np.max(np.abs(dq)) / .30), self.low, self.high)
        return None

    def _clear(self, cabinet_from_base, obstacles):
        # FK already corresponds to the converged grasp or approach waypoint.
        mats = np.array([p.homogeneous for p in self.data.oMi])
        mats = (cabinet_from_base @ mats)[self.parents]
        rotations = mats[:, :3, :3]
        centers = (rotations @ self.centers[:, :, None])[:, :, 0] + mats[:, :3, 3]
        half = np.abs(rotations @ self.axes).sum(axis=2)
        return separated(np.stack((centers - half, centers + half), axis=1), obstacles)

    def path(self, base_from_cabinet, obstacles, center, mouth_x):
        """Enter through the mouth, reach the body, lift 15 mm and retrace to outside."""
        cabinet_from_base = np.linalg.inv(base_from_cabinet)
        rotation = base_from_cabinet[:3, :3]
        origin = base_from_cabinet[:3, 3]
        n = max(2, int(np.ceil((center[0] - mouth_x) / .04)) + 1)
        xs = np.linspace(mouth_x, center[0], n)
        inward = np.tile(center, (n, 1))
        inward[:, 0] = xs
        waypoints = np.vstack([inward, inward[::-1] + [0., 0., .015]]) @ rotation.T + origin
        # A straight entry and two oblique hand orientations all use the same
        # through-mouth path. Angle the wrist when approaching from the side.
        toward = rotation.T @ (waypoints[n-1] - self.shoulder)
        bearing = np.clip(np.arctan2(toward[1], toward[0]), -.85, .85)
        for heading in (bearing, 0., -0.45):
            c, s = np.cos(heading), np.sin(heading)
            orient = rotation @ np.array([[c, -s, 0.], [s, c, 0.], [0., 0., 1.]])
            flange = waypoints + orient @ self.grip_to_flange
            if np.max(np.linalg.norm(flange - self.shoulder, axis=1)) > self.flange_reach + .004:
                continue
            q = self.home.copy()
            q[0] = np.arctan2(*(waypoints[0] - self.shoulder)[:2][::-1])
            for point in waypoints:
                q = self._solve(pin.SE3(orient, point), q)
                if q is None or not self._clear(cabinet_from_base, obstacles):
                    break
            else:
                return True
        return False


class ShelfBottleLayout(CabinetPouringPickBottleEnv):
    """Sample an open-cabinet layout with a reachable second-shelf bottle."""
    _layout_yaw_used = True

    def __init__(self, *, random_seed=None, **kwargs):
        self.run_seed = secrets.randbits(32) if random_seed is None else int(random_seed)
        super().__init__(**kwargs)

    def _initialize_episode(self, env_idx, options):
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
        requested = float(rng.uniform(YAW_MIN, YAW_MAX))
        limit = left_limit_deg(xy, self.reference_handle_offset)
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
        for cabinet_draw in range(1, MAX_PLACEMENT_DRAWS + 1):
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
                return offset
        raise ValueError(f"No screened shelf grasp found within the trial budget, seed {self.run_seed}.")


class CabinetPouringOverview(ShelfBottleLayout):
    has_target = True
    place_center_xy = tuple(LAYOUT["table_bottle"]["center_xy_m"])
    place_radius = LAYOUT["table_bottle"]["support_radius_m"]
    cap_place_center_xy = tuple(LAYOUT["loose_cap"]["center_xy_m"])
    cap_place_radius = LAYOUT["loose_cap"]["radius_m"]
    target_center_xy = tuple(LAYOUT["bowl"]["center_xy_m"])
    bowl_center_radius = LAYOUT["bowl"]["radius_m"]
    placement_region = "bottle"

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


def register():
    if ENV_ID not in gym.registry:
        original = gym.spec("CabinetPouringPickBottle-Sharpa-v1")
        gym.register(ENV_ID, entry_point=CabinetPouringOverview, kwargs=dict(original.kwargs),
                     disable_env_checker=original.disable_env_checker)
    return ENV_ID


def desktop():
    from sapien import internal_renderer as ui
    from sapien.utils.viewer import Viewer
    from sapien.utils.viewer.control_window import ControlWindow

    with closing(gym.make(register(), sim_backend="physx_cpu", control_mode="pd_joint_pos",
                          reconfiguration_freq=0, render_mode="rgb_array")) as env:
        base = env.unwrapped
        class InspectionControls(ControlWindow):
            def get_ui_windows(self):
                def move(slider):
                    q = torch.full_like(base.cabinet.qpos, np.deg2rad(slider.value))
                    base.cabinet.set_qpos(q)
                    base.cabinet.set_qvel(torch.zeros_like(q))

                angle = np.rad2deg(base.cabinet.qpos.item())
                slider = (ui.UISliderFloat().Label("Door (deg)").Min(0.)
                          .Max(float(np.rad2deg(base.door_open_qpos[0]))).Value(float(angle)).Callback(move))
                return [ui.UIWindow().Label("Cabinet overview").Pos(12, 12).Size(335, 92).append(
                    ui.UIDisplayText().Text("Space: new layout    O / C: open / close"), slider)]

        def reset():
            env.reset()
            ctrl, qpos = base.agent.controller, base.agent.robot.qpos
            print("[Overview] New layout. SPACE: reset. Hold O / C: open / close door.", flush=True)
            return ctrl.from_action_dict({k: qpos[:, v.active_joint_indices].clone()
                                          for k, v in ctrl.controllers.items()})

        hold = reset()
        with closing(Viewer(resolutions=(1440, 900), plugins=[InspectionControls()])) as viewer:
            viewer.set_scene(base.scene.sub_scenes[0])
            viewer.window.set_camera_parameters(.03, 100., .73)
            viewer.set_camera_pose(sapien_utils.look_at([-.97, -1.83, 1.56], [-.14, -.025, .22]).sp)
            while not viewer.closed:
                start = time.monotonic()
                viewer.render()
                if viewer.closed:
                    break
                win = viewer.window
                if win.key_press("space"):
                    hold = reset()
                direction = int(win.key_down("o")) - int(win.key_down("c"))
                if direction:
                    base.cabinet.set_qvel(torch.full_like(base.cabinet.get_qvel(), .7 * direction))
                env.step(hold)
                time.sleep(max(0., base.control_timestep - (time.monotonic() - start)))


if __name__ == "__main__":
    desktop()
