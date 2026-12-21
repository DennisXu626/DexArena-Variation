"""Independent oracle for fixed operator requests. Never infer a target from the reset reply."""
import json
import math
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation


HERE = Path(__file__).resolve().parent
TASKS = HERE.parents[2] / "tasks"
XY_LIMIT = 1e-5
DEG_LIMIT = .002


def rectangles(family):
    path, key = {
        "furniture": (HERE / "furniture_rectangles.json", "rectangles_mm"),
        "office": (HERE / "office_rectangles.json", "rectangles_mm"),
        "pipette": (TASKS / "pipette_transfer/rectangular_bounds.json", "rect_mm"),
        "nut_bolt": (HERE / "nut_review_bounds.json", "world_mm"),
    }[family]
    return {k: (np.asarray(v, float).reshape(2, 2) / 1000).tolist()
            for k, v in json.loads(path.read_bytes())[key].items()}


def point(request, role, bounds):
    xy, uv = (role + tag for tag in ("_xy_m", "_uv"))
    if (xy in request) == (uv in request):
        raise ValueError(f"{role} needs exactly one coordinate representation")
    value = np.asarray(request[xy] if xy in request else request[uv], dtype=float)
    if value.shape != (2,) or not np.isfinite(value).all():
        raise ValueError(f"Invalid {role} coordinates")
    lo, hi = np.asarray(bounds[role])
    if uv in request:
        if np.any((value < 0) | (value > 1)):
            raise ValueError(f"{role} outside unit square")
        value = lo + value * (hi - lo)
    if np.any((value < lo - 1e-12) | (value > hi + 1e-12)):
        raise ValueError(f"{role} outside rectangle")
    return value


def rotated(offset, degrees):
    vector = complex(*offset) * np.exp(1j * math.radians(degrees))
    return np.array([vector.real, vector.imag])


def targets(family, stage, req):
    """Return separately checkable layout fields, world centres and headings."""
    bounds = rectangles(family)
    layout, centres, yaw = {}, {}, {}
    if family in ("office", "furniture"):
        roles = list(bounds)
        if family == "furniture":
            if stage == "FastenScrew":
                roles.remove("rail")
            if stage in ("InsertRail", "FastenScrew"):
                from tasks.furniture_assembly import furniture_assembly_lay_flat_panel as panel
                a = math.radians(req["panel_yaw_deg"])
                spans = np.abs([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
                half = np.asarray(panel.PLACE_REGION_HALF_SIZE) - spans @ panel.PANEL_HALF[:2]
                bounds["panel"] = np.array(panel.PLACE_CENTER) + np.array([-half, half])
                roles.append("panel")
        for role in roles:
            centres[role] = point(req, role, bounds)
            angle = req[role + "_yaw_deg"]
            layout[role] = [*centres[role], angle]
            yaw[role] = angle + (180 if role == "mouse" else 0)
        if family == "furniture" and stage in ("LayFlatPanel", "Long"):
            slot = [req.get("panel_slot_" + k, 0) for k in ("along_m", "cross_m", "lean_deg")]
            layout["slot"] = slot
            centres["panel"] = centres["rack"] + rotated(slot[:2], yaw["rack"])
            yaw["panel"] = yaw["rack"]
        if stage == "FastenScrew":
            from tasks.furniture_assembly.furniture_assembly_insert_rail import RAIL_SEATED_X_LOCAL
            centres["rail"] = centres["panel"] + rotated((RAIL_SEATED_X_LOCAL, 0), yaw["panel"])
            yaw["rail"] = yaw["panel"]
    elif family == "pipette":
        from tasks.pipette_transfer.rectangular_layout import HOLE_PITCH_M
        for role, actor in (("cup", "sample_cup"), ("stand", "pipette_stand"), ("rack", "tube_rack")):
            layout[role + "_xy_m"] = centres[actor] = point(req, role, bounds)
            if role != "cup":
                layout[role + "_yaw_deg"] = yaw[actor] = req[role + "_yaw_deg"]
        hole = layout["tube_hole"] = req["tube_hole"]
        if type(hole) is not int or not 0 <= hole <= 8:
            raise ValueError("Invalid well number")
        offset = (hole % 3 - 1, hole // 3 - 1)
        centres["test_tube"] = centres["tube_rack"] + HOLE_PITCH_M * rotated(offset, yaw["tube_rack"])
        shift = layout["pipette_tip_offset_xy_m"] = req.get("pipette_tip_offset_xy_m", [0, 0])
        tilt = layout["pipette_tilt_xy_deg"] = req.get("pipette_tilt_xy_deg", [0, 0])
        slope = np.tan(np.deg2rad(tilt))
        # Native gun pivot to tip is 220 mm.
        local = shift + .220 * slope / np.linalg.norm(np.r_[slope, 1.])
        centres["pipette"] = centres["pipette_stand"] + rotated(local, yaw["pipette_stand"])
        yaw.update(sample_cup=0, test_tube=0)
    elif family == "nut_bolt":
        donor = {}
        if stage in ("PickBolt", "Long"):
            layout["bolt_spawn_xy_m"] = centres["bolt"] = point(req, "bolt", bounds)
            layout["bolt_spawn_yaw_deg"] = yaw["bolt"] = req["bolt_yaw_deg"]
        else:
            from tasks.nut_bolt.nut_bolt_long import NutBoltLongEnv
            c, r = np.array(NutBoltLongEnv.bolt_place_center_xy), NutBoltLongEnv.bolt_place_radius
            bounds["axis"] = [c-r, c+r]
            rows = json.loads((TASKS / "nut_bolt/shared_receiving_layouts.json").read_bytes())[stage]["layouts"]
            idx = req["donor_index"]
            if type(idx) is not int or not 0 <= idx < len(rows):
                raise ValueError("Invalid donor")
            donor = rows[idx]
            layout["upright_bolt_xy_m"] = centres["bolt"] = point(req, "axis", bounds)
            layout["upright_bolt_yaw_deg"] = yaw["bolt"] = req.get("axis_yaw_deg", donor["upright_bolt_yaw_deg"])
            centres["platform"] = centres["bolt"]
        if stage == "TurnNut":
            layout["threaded_nut_relative_yaw_deg"] = donor["threaded_nut_relative_yaw_deg"]
            centres["threaded_nut"] = centres["bolt"]
            yaw["threaded_nut"] = yaw["bolt"] + layout["threaded_nut_relative_yaw_deg"]
        else:
            layout["table_nut_xy_m"] = centres["nut"] = point(req, "nut", bounds)
            yaw["nut"] = req["nut_yaw_deg"] if "nut_yaw_deg" in req else donor["free_nut_yaw_deg"]
            layout["free_nut_yaw_deg"] = yaw["nut"]
    return layout, centres, yaw


def errors(family, stage, request, record):
    layout, targets_xy, angles = targets(family, stage, request)
    for k, expected in layout.items():
        value = np.asarray(record["layout"][k], dtype=float)
        if value.shape != np.shape(expected) or not np.isfinite(value).all() or not np.allclose(
                expected, value, rtol=0, atol=1e-9):
            raise ValueError(f"Resolved {k} differs from request")
    delta, yaw = {}, {}
    for actor, target in targets_xy.items():
        pose = np.asarray(record["poses_xyz_wxyz"][actor], dtype=float)
        if (pose.shape != (7,) or not np.isfinite(pose).all()
                or abs(np.linalg.norm(pose[3:]) - 1) > 1e-4):
            raise ValueError(f"Invalid {actor} pose")
        delta[actor] = float(np.max(np.abs(target - pose[:2])))
        axes = Rotation.from_quat(np.roll(pose[3:], -1)).as_matrix()
        if actor in angles:
            axis = 2 if actor == "bolt" and "bolt_spawn_xy_m" in layout else 0
            x, y = axes[:2, axis]
            if math.hypot(x, y) < 1e-6:
                raise ValueError(f"Undefined heading for {actor}")
            yaw[actor] = abs((math.degrees(math.atan2(y, x)) - angles[actor] + 180) % 360 - 180)
        if actor == "panel" and "slot" in layout:
            roll = math.degrees(math.atan2(axes[2, 1], axes[2, 2]))
            yaw["panel_lean"] = abs(roll - 90 - layout["slot"][2])
    return delta, yaw


def audit(family, stage, seed, request, record):
    """Fail closed. Missing actors, malformed responses and non-finite values are failures."""
    try:
        if (record["mode"] != "fixed" or record["request"] != request
                or record["seed"] != seed or record["stage"] != stage):
            raise ValueError("Reset metadata differs from request")
        delta, yaw = errors(family, stage, request, record)
        return dict(xy_component_error_m=delta, yaw_error_deg=yaw,
                    passed=bool(max(delta.values()) < XY_LIMIT and max(yaw.values()) < DEG_LIMIT))
    except (KeyError, IndexError, TypeError, ValueError, OverflowError) as error:
        return dict(passed=False, mismatch=str(error))


def outside(family, case, request, reason):
    role = case.split(".")[0]
    key = role + "_xy_m"
    if key not in request or "outside" not in reason or key not in reason:
        return False
    lo, hi = np.asarray(rectangles(family)[role])
    value = np.asarray(request[key])
    return bool(value.shape == (2,) and np.isfinite(value).all()
                and math.isclose(float(np.max([lo-value, value-hi])), .001, abs_tol=1e-12))
