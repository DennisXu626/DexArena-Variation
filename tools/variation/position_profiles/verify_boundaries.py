"""Reset a stage at fixed points and compare acceptance, world poses and projected separation."""
import argparse
from contextlib import closing
from copy import deepcopy
import csv
from importlib import import_module
from itertools import combinations, product
import json
from pathlib import Path

import gymnasium as gym
import numpy as np
from scipy.spatial import ConvexHull
from scipy.spatial.transform import Rotation
import sapien

from . import families, register
from .geometry import rotation
from .review import evidence_directory

KW = dict(num_envs=1, sim_backend="physx_cpu", render_backend="none", obs_mode="state",
          control_mode="pd_joint_pos", reconfiguration_freq=0)
UV = [(0,0), (0,1), (1,0), (1,1), (.5,0), (.5,1), (0,.5), (1,.5), (.5,.5)]
GROUPS = {
    "LayFlatPanel": {"rack": ("rack", "panel"), "rail": ("rail",)},
    "InsertRail": {"rack": ("rack",), "panel": ("panel",), "rail": ("rail",)},
    "FastenScrew": {"rack": ("rack",), "panel": ("panel", "rail")},
    "OpenLaptop": {k: (k,) for k in ("laptop", "keyboard", "mouse")},
    "AspirateLiquid": {"stand": ("pipette_stand", "pipette"), "cup": ("sample_cup",), "rack": ("tube_rack", "test_tube")},
    "PickBolt": {"bolt": ("bolt",), "nut": ("nut",)},
    "SeatNut": {"axis": ("bolt",), "nut": ("nut",)},
    "TurnNut": {"axis": ("bolt", "threaded_nut")},
}
GROUPS["TypeKeys"] = GROUPS["ClickMouse"] = GROUPS["OpenLaptop"]
GROUPS["DispenseLiquid"] = GROUPS["AspirateLiquid"]
TABLE = np.array([[-.4245, -1.209], [.7845, 1.209]])
XY_TOL_M, YAW_TOL_DEG = 3e-5, .002


def xy_heading(pose, tilted=False):
    rot = Rotation.from_quat([*pose[4:], pose[3]]).as_matrix()
    axis = rot[:, 2 if tilted else 0]
    return np.asarray(pose[:2]), float(np.degrees(np.arctan2(axis[1], axis[0])))


def rectangle(lo, hi):
    return np.asarray([lo, [hi[0], lo[1]], hi, [lo[0], hi[1]]])


def separation(a, b):
    edges = np.concatenate([np.roll(p, -1, axis=0) - p for p in (a, b)])
    edges = edges[np.linalg.norm(edges, axis=1) > 1e-9]
    axes = edges[:, [1, 0]] * [-1, 1] / np.linalg.norm(edges, axis=1)[:, None]
    x, y = a @ axes.T, b @ axes.T
    return float(np.maximum(x.min(0) - y.max(0), y.min(0) - x.max(0)).max())


def hull(points):
    unique = np.unique(np.asarray(points).round(8), axis=0)
    return unique[ConvexHull(unique).vertices]


def shape_vertices(shape):
    if hasattr(shape, "vertices"):
        return np.asarray(shape.vertices) * np.asarray(shape.scale)
    if hasattr(shape, "half_size"):
        half = np.asarray(shape.half_size)
        return np.array(list(product(*zip(-half, half))))
    # SAPIEN cylinders and capsules use local X for their axis.
    circle = np.arange(96) * (2 * np.pi / 96)
    if isinstance(shape, sapien.physx.PhysxCollisionShapeCylinder):
        return np.vstack([np.column_stack((np.full_like(circle, x), shape.radius * np.cos(circle),
                                          shape.radius * np.sin(circle))) for x in (-shape.half_length, shape.half_length)])
    if hasattr(shape, "radius"):
        cap = getattr(shape, "half_length", 0.)
        return np.vstack([np.column_stack((np.full_like(circle, shape.radius * np.sin(phi) + shift),
                          shape.radius * np.cos(phi) * np.cos(circle), shape.radius * np.cos(phi) * np.sin(circle)))
                          for phi in np.linspace(-np.pi / 2, np.pi / 2, 25) for shift in (-cap, cap)])
    raise ValueError("Missing projected geometry for " + type(shape).__name__)


def outline(actor, row):
    clouds = []
    components = [(link._objs[row], link.pose) for link in actor.links] if hasattr(actor, "links") else [
        (actor._bodies[row], actor.pose)]
    for component, pose in components:
        transform = pose.to_transformation_matrix()[row].cpu().numpy()
        for shape in component.get_collision_shapes():
            world = transform @ shape.local_pose.to_transformation_matrix()
            clouds.append(shape_vertices(shape) @ world[:3, :3].T + world[:3, 3])
    return np.vstack(clouds)[:, :2] if clouds else np.empty((0, 2))


def nominal_geometry(base, spec, family):
    groups = GROUPS[base.stage]
    actors = base.profile_objects(0)
    shapes = {}
    for role, names in groups.items():
        actor, row = actors[names[0]]
        xy, yaw = xy_heading(actor.pose.raw_pose[row].tolist(), role == "bolt")
        if family == "office":
            # Mesh-derived envelopes include the complete reference lid sweep. Mouse offset is in the mesh.
            shapes[role] = (np.asarray(spec.GEOM[role]) @ rotation(-180 if role == "mouse" else 0).T).tolist()
            continue
        points = hull(np.vstack([outline(*actors[name]) for name in names]))
        shapes[role] = ((points - xy) @ rotation(yaw)).tolist()
    return shapes


def required_poses(family, stage, layout):
    if family in ("furniture", "office"):
        return {k: (v[:2], v[2] + (180 if k == "mouse" else 0)) for k, v in layout.items()}
    if family == "pipette":
        return {k: (layout[k + "_xy_m"], layout.get(k + "_yaw_deg")) for k in GROUPS[stage]}
    if stage == "PickBolt":
        return {"bolt": (layout["bolt_spawn_xy_m"], layout["bolt_spawn_yaw_deg"]),
                "nut": (layout["table_nut_xy_m"], layout["free_nut_yaw_deg"])}
    targets = {"axis": (layout["upright_bolt_xy_m"], layout["upright_bolt_yaw_deg"])}
    if stage == "SeatNut":
        targets["nut"] = (layout["table_nut_xy_m"], None)
    return targets


def readback(base, family, spec, record, shapes, table):
    roots, footprints = {}, {}
    xy_errors, yaw_errors = [], []
    expected = required_poses(family, base.stage, record["layout"])
    for role, names in GROUPS[base.stage].items():
        pose = record["poses_xyz_wxyz"][names[0]]
        xy, yaw = xy_heading(pose, role == "bolt")
        xy_errors.append(float(np.linalg.norm(xy - expected[role][0])))
        if expected[role][1] is not None:
            yaw_errors.append(abs((yaw - expected[role][1] + 180) % 360 - 180))
        roots[role] = [*xy.tolist(), yaw]
        footprints[role] = np.asarray(shapes[role]) @ rotation(yaw).T + xy
    if base.stage == "LayFlatPanel":
        footprints["receiving zone"] = rectangle(spec.CENTER - spec.ZONE, spec.CENTER + spec.ZONE)
    gaps = {k + "/table": float(min((p - table[0]).min(), (table[1] - p).min())) for k, p in footprints.items()}
    gaps.update({a + "/" + b: separation(footprints[a], footprints[b]) for a, b in combinations(footprints, 2)})
    pair = min(gaps, key=gaps.get)
    return roots, max(xy_errors), max(yaw_errors, default=0.), pair, gaps[pair]


def expected_accepts(spec, stage, mode, request):
    if stage == "LayFlatPanel":
        uv = np.asarray(request["rack_uv"])
        low, high = np.asarray(spec.RACK)
        xy = low + uv * (high - low)
        half = np.asarray(spec.lay.RACK_BASE_HALF[:2])
        rack = rectangle(-half, half) @ rotation(request["rack_yaw_deg"]).T + xy
        return separation(rack, rectangle(spec.CENTER - spec.ZONE, spec.CENTER + spec.ZONE)) >= -1e-9
    if stage in ("InsertRail", "FastenScrew") and mode == "wide":
        projected = np.abs(rotation(request["panel_yaw_deg"])) @ spec.PANEL
        return bool(np.all(projected < spec.ZONE))
    if stage in ("SeatNut", "TurnNut") and mode == "wide":
        return np.linalg.norm(np.array(request["axis_uv"]) * 2 - 1) <= 1 + 1e-7
    return True


def cases(family, stage, profile, center):
    for seed in (0, 5, 17):
        yield "seed_replay", "", str(seed), seed, {}
    for role in GROUPS[stage]:
        uv, angle = role + "_uv", role + "_yaw_deg"
        limit = (7 if role == "panel" else 30)
        for j, value in enumerate(UV):
            pt = dict(center, **{uv: list(value)})
            if angle in pt:
                pt[angle] += (0, 1, -1)[j % 3] * limit
            yield "boundary", role, f"B{j+1}", 17, pt
        for kind, span in (("interpolation", (.2, .8)), ("extrapolation", (.85, 1.))):
            for j, u in enumerate(np.linspace(*span, 3)):
                yield kind, role, str(j + 1), 17, dict(center, **{uv: [float(u), .65]})
        for j, value in enumerate(UV):
            yield "xy_only", role, f"X{j+1}", 17, dict(center, **{uv: list(value)})
        if angle in center:
            span = 20 if role == "panel" and profile == "wide" else limit
            for j, offset in enumerate((-span, 0, span)):
                yield "yaw_only", role, f"Y{j+1}", 17, dict(center, **{angle: center[angle] + offset})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=families())
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    spec = import_module("tools.variation.position_profiles." + args.family)
    table = np.asarray(spec.GEOM["table"] if args.family == "office" else TABLE)
    args.directory.mkdir(exist_ok=True, parents=True)
    with (evidence_directory(args.family) / "operator_points.csv").open() as f:
        named = list(csv.DictReader(f))
    out, geometry = [], {}
    for stage in spec.STAGES:
        center = json.loads(next(r for r in named if r["stage"] == stage and r["case"] == "center")["point_json"])
        for mode in ("wide", "rectangular"):
            uid = register(args.family, mode, stage)
            with closing(gym.make(uid, **KW)) as env:
                base = env.unwrapped
                _, info = env.reset(seed=17, options={"profile_layout": {"0": center}})
                nominal = info["profile_layout"]["0"]
                shapes = nominal_geometry(base, spec, args.family)
                geometry[uid] = dict(stage=stage, profile=mode, groups=GROUPS[stage], shapes=shapes, table=table.tolist(),
                                     nominal=nominal, constructor=KW)
                trials = [(kind, role, label, seed, point, not point or expected_accepts(spec, stage, mode, point))
                          for kind, role, label, seed, point in cases(args.family, stage, mode, center)]
                for named_point in named:
                    if named_point["stage"] == stage and mode in named_point["profiles"].split():
                        trials.append(("operator", "", named_point["case"], int(named_point["seed"]),
                                       json.loads(named_point["point_json"]), True))
                for trial in json.loads((evidence_directory(args.family) / "joint_requests.json").read_text()):
                    if trial["stage"] == stage and mode in trial["profiles"]:
                        trials.append(("joint", "", trial["case"], 17, trial["request"], trial["expected"]))
                for kind, role, label, seed, point, expected in trials:
                    kw = {"seed": seed}
                    if point:
                        kw["options"] = {"profile_layout": {"0": point}}
                    row = dict(uid=uid, stage=stage, profile=mode, env_idx=0, kind=kind, role=role, case=label,
                               seed=seed, constructor=json.dumps(KW), reset=json.dumps(kw),
                               xy_tolerance_m=XY_TOL_M, yaw_tolerance_deg=YAW_TOL_DEG,
                               expected_accept=bool(expected))
                    try:
                        _, info = env.reset(**kw)
                    except ValueError as exc:
                        row.update(accepted=False, result="expected rejection" if not expected else "mismatch", reason=str(exc))
                    else:
                        record = info["profile_layout"]["0"]
                        poses, dx, da, pair, gap = readback(base, args.family, spec, record, shapes, table)
                        same = True
                        if kind == "seed_replay":
                            _, second = env.reset(**kw)
                            same = record == second["profile_layout"]["0"]
                        ok = expected and dx < XY_TOL_M and da < YAW_TOL_DEG and same
                        row.update(accepted=True, result="expected acceptance" if ok else "mismatch",
                                   actual_xy_m_yaw_deg=json.dumps(poses), actual_xyz_wxyz=json.dumps(record["poses_xyz_wxyz"]),
                                   resolved=json.dumps(record["coordinates"]), nearest_pair=pair, projected_gap_m=gap,
                                   max_xy_error_m=dx, max_yaw_error_deg=da, reason="" if ok else "acceptance, pose or seed mismatch")
                    out.append(row)
    fields = dict.fromkeys(k for row in out for k in row)
    with (args.directory / "points.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(out)
    (args.directory / "geometry.json").write_text(json.dumps(geometry, indent=2) + "\n")
    passed = sum(r["result"] != "mismatch" for r in out)
    print("Matched acceptance and readback", passed, "/", len(out))
    return int(passed != len(out))


if __name__ == "__main__":
    raise SystemExit(main())
