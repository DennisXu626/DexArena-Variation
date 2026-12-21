"""One-factor Long yaw limits at the XY centre. CPU reset and five stationary controls."""
import argparse
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path

import gymnasium as gym
import numpy as np

from scipy.spatial import ConvexHull

from . import families, register
from .verify_boundaries import TABLE, shape_vertices
from .request_audit import rectangles
from .review_points import boundaries, check, observe_hold


def footprint(actor, row):
    # Read all collision shapes in their real link frames. Primitive curves use
    # the same angular discretization as the published boundary diagnostics.
    parts = [(link._objs[row], link.pose) for link in actor.links] if hasattr(actor, "links") else [
        (actor._bodies[row], actor.pose)]
    clouds = []
    for body, pose in parts:
        frame = pose.to_transformation_matrix()[row].cpu().numpy()
        for shape in body.get_collision_shapes():
            world = frame @ shape.local_pose.to_transformation_matrix()
            clouds.append(shape_vertices(shape) @ world[:3, :3].T + world[:3, 3])
    if not clouds:
        return None
    xyz = np.vstack(clouds)
    xy = xyz[:, :2]
    margin = min(np.min(xy - TABLE[0]), np.min(TABLE[1] - xy))
    hull = xy[ConvexHull(xy).vertices]
    return dict(shape_count=len(clouds), table_edge_mm=float(margin * 1000),
                bottom_z_mm=float(xyz[:, 2].min() * 1000),
                footprint_mm=(hull * 1000).round(4).tolist())


def state(base):
    joints, geometry = {}, {}
    for name, (actor, i) in base.profile_objects(0).items():
        if name in ("platform", "threaded_nut"):
            continue  # Parked helpers in the Long start.
        geometry[name] = footprint(actor, i)
        if hasattr(actor, "qpos"):
            joints[name] = actor.qpos[i].detach().cpu().double().tolist()
    robot = base.agent.robot.qpos[0].detach().cpu().double().numpy()
    if not np.isfinite(robot).all():
        raise ValueError("Nonfinite robot joints")
    return dict(task_qpos=joints, robot_qpos=robot.tolist(), geometry=geometry)


def probes(family):
    _, centre, _ = next(boundaries(family, rectangles(family)))
    yield "yaw.reference", centre
    for field, neutral in centre.items():
        if field.endswith("_yaw_deg"):
            for side, sign in (("low", -1), ("high", 1)):
                yield field[:-8] + ".yaw." + side, dict(centre, **{field: neutral + sign*30})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=families())
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    uid = register(args.family, "rectangular", "Long")
    kw = dict(num_envs=1, sim_backend="physx_cpu", render_backend="none", obs_mode="state",
              control_mode="pd_joint_pos", reconfiguration_freq=0)
    result = dict(uid=uid, constructor=kw, family=args.family, checks=[])
    with closing(gym.make(uid, **kw)) as env:
        for name, point in probes(args.family):
            row = check(env, args.family, "Long", name, 717, deepcopy(point))
            if not row["passed"]:
                raise ValueError(row)
            row["reset_state"] = state(env.unwrapped)
            row["after_five_holds"] = observe_hold(env, row)
            row["held_state"] = state(env.unwrapped)
            result["checks"].append(row)
            print(name, max(row["yaw_error_deg"].values()), flush=True)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    args.output.write_bytes((json.dumps(result, allow_nan=False) + "\n").encode())


if __name__ == "__main__":
    main()
