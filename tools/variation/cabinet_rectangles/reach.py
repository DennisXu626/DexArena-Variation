"""Kinematic screen for an upright, capped bottle on the second cabinet shelf."""

import numpy as np
import pinocchio as pin
from scipy.linalg import solve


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
