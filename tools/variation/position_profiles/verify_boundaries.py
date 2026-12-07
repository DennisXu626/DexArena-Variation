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
import torch

from . import families, register
from .geometry import UnavailableLayout, rotation
from .review import evidence_directory
from .reference import rectangle, separation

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


def readback(base, family, reference, request, record, shapes, table):
    # Only missing draw choices come from the sampler. A supplied field always wins.
    sampled = {k: v for k, v in record["coordinates"].items() if k not in request}
    expected = reference.expected(base.stage, base.profile, {**sampled, **request})
    actors = base.profile_objects(0)
    observed = {name: actor.pose.raw_pose[i].detach().cpu().tolist()
                for name, (actor, i) in actors.items() if actor is not None}
    groups = GROUPS[base.stage]
    roots, errors, failures = {}, {}, []
    for role, target in expected.items():
        pose = observed[groups[role][0] if role in groups else role]
        xy, yaw = xy_heading(pose, role == "bolt")
        roots[role] = [*xy.tolist(), yaw]
        delta = [float(xy[0] - target[0]), float(xy[1] - target[1]), float((yaw - target[2] + 180) % 360 - 180)]
        errors[role] = delta
        for axis, err, tol in zip(("X", "Y", "yaw"), delta, (XY_TOL_M, XY_TOL_M, YAW_TOL_DEG)):
            if not abs(err) < tol:
                failures.append(f"{role}.{axis} error {err:.8g}")
    if observed != record["poses_xyz_wxyz"]:
        failures.append("published actor pose differs from the live actor")
    footprints = {}
    for role, names in groups.items():
        live = np.vstack([outline(*actors[name]) for name in names])
        if family == "office":
            # The published laptop sweep also covers the lid's path after reset.
            x, y, heading = roots[role]
            sweep = np.asarray(shapes[role]) @ rotation(heading).T + [x, y]
            live = np.vstack((live, sweep))
        footprints[role] = hull(live)
    if base.stage == "LayFlatPanel":
        footprints["receiving zone"] = rectangle([-.355, -.195], [.095, .075])
    minimum = .020 if family == "pipette" else 0.
    edges = {k + "/table": float(min((p - table[0]).min(), (table[1] - p).min())) for k, p in footprints.items()}
    gaps = {a + "/" + b: separation(footprints[a], footprints[b]) for a, b in combinations(footprints, 2)}
    for readings, threshold in ((edges, 0.), (gaps, minimum)):
        for pair, actual in readings.items():
            if not actual >= threshold - 1e-7:
                failures.append(f"{pair} measured {actual:.8g} m below {threshold:g} m")
    nearest = {**edges, **gaps}
    pair = min(nearest, key=nearest.get)
    return dict(expected_xy_m_yaw_deg=json.dumps(expected), actual_xy_m_yaw_deg=json.dumps(roots),
                actual_xyz_wxyz=json.dumps(observed), role_errors_xy_m_yaw_deg=json.dumps(errors),
                resolved=json.dumps(record["coordinates"]), sampled_defaults=json.dumps(sampled),
                table_margins_m=json.dumps(edges), pair_clearances_m=json.dumps(gaps),
                required_table_margin_m=0., required_pair_clearance_m=minimum,
                nearest_pair=pair, projected_gap_m=nearest[pair],
                max_xy_error_m=max(np.hypot(*v[:2]) for v in errors.values()),
                max_yaw_error_deg=max(abs(v[2]) for v in errors.values())), failures


def rejection_code(stage, mode, request):
    if stage == "LayFlatPanel":
        uv = np.asarray(request["rack_uv"])
        low, high = np.asarray([[-.195, .225], [.035, .670]])
        xy = low + uv * (high - low)
        half = np.array([.210, .075])
        rack = rectangle(-half, half) @ rotation(request["rack_yaw_deg"]).T + xy
        return ("clearance:rack/receiving zone" if separation(rack, rectangle([-.355, -.195], [.095, .075])) < -1e-9 else "")
    if stage in ("InsertRail", "FastenScrew") and mode == "wide":
        projected = np.abs(rotation(request["panel_yaw_deg"])) @ [.190, .095]
        return "" if np.all(projected < [.225, .135]) else "empty_domain:panel"
    if stage in ("SeatNut", "TurnNut") and mode == "wide":
        return "axis_disc" if np.linalg.norm(np.array(request["axis_uv"]) * 2 - 1) > 1 + 1e-7 else ""
    return ""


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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=families())
    parser.add_argument("directory", type=Path)
    parser.add_argument("--sample", help="Run one ledger ID: stage/profile/kind/role/case (use - for an empty role)")
    args = parser.parse_args(argv)
    reference = import_module(".reference_" + args.family, __package__)
    spec = import_module("tools.variation.position_profiles." + args.family)
    table = np.asarray(spec.GEOM["table"] if args.family == "office" else TABLE)
    args.directory.mkdir(exist_ok=True, parents=True)
    with (evidence_directory(args.family) / "operator_points.csv").open() as f:
        named = list(csv.DictReader(f))
    out, geometry = [], {}
    for stage in spec.STAGES:
        center = json.loads(next(r for r in named if r["stage"] == stage and r["case"] == "center")["point_json"])
        for mode in ("wide", "rectangular"):
            if args.sample and not args.sample.startswith(f"{stage}/{mode}/"):
                continue
            uid = register(args.family, mode, stage)
            with closing(gym.make(uid, **KW)) as env:
                base = env.unwrapped
                _, info = env.reset(seed=17, options={"profile_layout": {"0": center}})
                nominal = info["profile_layout"]["0"]
                shapes = nominal_geometry(base, spec, args.family)
                geometry[uid] = dict(stage=stage, profile=mode, groups=GROUPS[stage], shapes=shapes, table=table.tolist(),
                                     nominal=nominal, constructor=KW)
                trials = [(kind, role, label, seed, point, rejection_code(stage, mode, point) if point else "")
                          for kind, role, label, seed, point in cases(args.family, stage, mode, center)]
                for named_point in named:
                    if named_point["stage"] == stage and mode in named_point["profiles"].split():
                        trials.append(("operator", "", named_point["case"], int(named_point["seed"]),
                                       json.loads(named_point["point_json"]), ""))
                for trial in json.loads((evidence_directory(args.family) / "joint_requests.json").read_text()):
                    if trial["stage"] == stage and mode in trial["profiles"]:
                        trials.append(("joint", "", trial["case"], 17, trial["request"], "" if trial["expected"] else trial["expected_reason"]))
                for kind, role, label, seed, point, wanted_reason in trials:
                    sample_id = "/".join((stage, mode, kind, role or "-", label))
                    if args.sample and sample_id != args.sample:
                        continue
                    expected = not wanted_reason
                    kw = {"seed": seed}
                    if point:
                        kw["options"] = {"profile_layout": {"0": point}}
                    row = dict(sample_id=sample_id, request=json.dumps(point), expected_reason=wanted_reason, uid=uid, stage=stage, profile=mode, env_idx=0, kind=kind, role=role, case=label,
                               seed=seed, constructor=json.dumps(KW), reset=json.dumps(kw),
                               xy_tolerance_m=XY_TOL_M, yaw_tolerance_deg=YAW_TOL_DEG,
                               expected_accept=bool(expected))
                    if args.family == "pipette" and all(k + "_xy_m" in point for k in ("cup", "rack")):
                        row["request_cup_rack_envelope_gap_m"] = reference.cup_rack_gap(point)
                    if not expected:
                        before = base.get_state().clone(), deepcopy(base.profile_records), base._profile_streams.copy()
                    try:
                        _, info = env.reset(**kw)
                    except ValueError as exc:
                        reason = exc.code if isinstance(exc, UnavailableLayout) else "invalid_request"
                        restored = not expected and (torch.equal(base.get_state(), before[0]) and
                                   base.profile_records == before[1] and base._profile_streams == before[2])
                        ok = not expected and reason == wanted_reason and restored
                        row.update(accepted=False, result="expected rejection" if ok else "mismatch", reason=str(exc),
                                   actual_reason=reason, rollback=restored)
                    else:
                        record = info["profile_layout"]["0"]
                        measured, issues = readback(base, args.family, reference, point, record, shapes, table)
                        same = True
                        if kind == "seed_replay":
                            _, second = env.reset(**kw)
                            same = record == second["profile_layout"]["0"]
                        if not same:
                            issues.append("same-seed replay differs")
                        if not expected:
                            issues.append("expected rejection: " + wanted_reason)
                        ok = not issues and measured["max_xy_error_m"] < XY_TOL_M
                        row.update(accepted=True, result="expected acceptance" if ok else "mismatch",
                                   reason=", ".join(issues) if issues else ("" if ok else "XY norm exceeds tolerance"),
                                   **measured)
                    if "cup-rack " in label and " envelope" in label:
                        intended = float(label.split()[1]) / 1000
                        if abs(row["request_cup_rack_envelope_gap_m"] - intended) > 1e-7:
                            row.update(result="mismatch", reason="fixture clearance differs from its stated value")
                    if row["result"] == "mismatch":
                        print(sample_id, row["reason"], flush=True)
                    out.append(row)
    if not out:
        parser.error("No requests match the selected sample")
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
