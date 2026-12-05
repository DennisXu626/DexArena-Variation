"""Analytic palm-pose retargeting, independent of task success predicates."""
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
from table_xy_common import array


def chain(env):
    robot = env.agent.robot
    names = env.agent.arm_joint_names
    active = [joint.name for joint in robot.get_active_joints()]
    ids = [active.index(name) for name in names]
    poses = np.stack([array(robot.joints_map[name].global_pose.raw_pose[0]) for name in names])
    pose = array(env.agent.palm_link.pose.raw_pose[0])
    rot = Rotation.from_quat(pose[[4,5,6,3]]).as_matrix()
    return {'origins': poses[:,:3],
        'axes': Rotation.from_quat(poses[:,[4,5,6,3]]).as_matrix()[:,:,0],
        'home': array(robot.qpos[0,ids]).astype(float),
        'limits': array(robot.get_qlimits()[0,ids]).astype(float), 'ids': ids,
        'tips': np.array([[0,0,0],[.08,0,0],[0,.08,0]])@rot.T+pose[:3]}


def forward(c, q):
    rot = np.eye(3); translation = np.zeros(3); axes = []; origins = []
    for origin, axis, angle in zip(c['origins'],c['axes'],q-c['home']):
        origins.append(rot@origin+translation); axes.append(rot@axis)
        turn = Rotation.from_rotvec(axis*angle).as_matrix()
        translation += rot@(origin-turn@origin); rot = rot@turn
    points = c['tips']@rot.T+translation
    jac = np.stack([np.cross(axis,points-origin).ravel()
                    for axis,origin in zip(axes,origins)],axis=1)
    return points, jac


def solve(c, goal, initial):
    cache = {}
    def calc(q):
        if 'q' not in cache or not np.array_equal(cache['q'],q):
            pts,jac = forward(c,q); cache.update(q=q.copy(),pts=pts,jac=jac)
        return cache
    result = least_squares(lambda q: (calc(q)['pts']-goal).ravel(),
        np.clip(initial,*c['limits'].T), jac=lambda q: calc(q)['jac'],
        bounds=c['limits'].T,max_nfev=40,ftol=1e-7,xtol=1e-7,gtol=1e-7)
    return result.x, float(np.linalg.norm(calc(result.x)['pts']-goal,axis=1).max())
