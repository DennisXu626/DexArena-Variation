"""Independent collision-bottom and table support checks for archived CPU observations."""
import math

import numpy as np
from scipy.spatial import ConvexHull, QhullError

from .support_reference import compare

from tools.variation.rectangular_audit import SUPPORT_MM
from .verify_boundaries import TABLE


# Collision shapes are sampled, and after release the solver permits slight settling.
BOTTOM_TOLERANCE_MM = .1
JOINTS = {"furniture": {"rail": 1}, "office": {"laptop": 1, "keyboard": 77, "mouse": 3},
          "pipette": {"pipette": 1}, "nut_bolt": {}}


def bottoms(family, stage, request, held):
    """Native collision bottom heights in mm. Held targets apply to Long yaw probes only."""
    if family == "furniture":
        from tasks.furniture_assembly import furniture_assembly_insert_rail as rail
        from tasks.furniture_assembly import furniture_assembly_lay_flat_panel as panel

        targets = dict(rack=0., rail=0., panel=0.)
        if stage in ("Long", "LayFlatPanel"):
            a = math.radians(request.get("panel_slot_lean_deg", 0))
            half = panel.PANEL_HALF
            extent = half[1] * math.cos(a) + half[2] * abs(math.sin(a))
            targets["panel"] = 1000 * (panel.RACK_SLOT_FLOOR_Z if held else panel.PANEL_IN_SLOT_Z - extent)
        if stage == "FastenScrew":
            targets["rail"] = 1000 * (panel.PANEL_HALF[2] + rail.RAIL_SEATED_Z_LOCAL - rail.RAIL_HALF[2])
        return targets
    if family == "office":
        # Fixed root offsets above the desk for the native three assets.
        return dict(laptop=4., keyboard=2., mouse=1.)
    if family == "pipette":
        # The guide carries the gun above the desk. The tube settles to the desk in its well.
        # 19 mm is the axis centre of the parked end face. The lowest point
        # of the 3.5 mm radius collision rim is lower by r * sin(inclination).
        slope = np.linalg.norm(np.tan(np.deg2rad(request.get("pipette_tilt_xy_deg", [0., 0.]))))
        rim = 19. - 3.5 * slope / math.hypot(1., slope)
        return dict(pipette_stand=0., tube_rack=0., sample_cup=0.,
                    test_tube=0. if held else 3., pipette=12. if held else rim)
    if family == "nut_bolt":
        if stage in ("Long", "PickBolt"):
            clearance = 0. if held else 1.
            return dict(bolt=clearance, nut=clearance)
        from tasks.nut_bolt.nut_bolt_long import NutBoltLongEnv as nut

        top = 1000 * nut.platform_start_z
        targets = dict(bolt=0., platform=top - 2000 * nut.platform_half_height)
        targets.update(dict(nut=0.) if stage == "SeatNut" else dict(threaded_nut=top))
        return targets
    raise ValueError(family)


def check_support(family, row, held=False, *, archived=False):
    if (type(row["seed"]) is not int or type(row.get("native_reset_seed")) is not int
            or row["native_reset_seed"] != row["seed"]):
        raise ValueError("Inconsistent native reset seed")
    state = row["held_state" if held else "reset_state"]
    geometry = state["geometry"]
    expected = bottoms(family, row["stage"], row["request"], held)
    if geometry.keys() != expected.keys() or state["task_qpos"].keys() != JOINTS[family].keys():
        raise ValueError("Incomplete collision geometry or joints")
    for key, count in dict(robot=58 if row["stage"] == "Long" else 29, **JOINTS[family]).items():
        values = state["robot_qpos"] if key == "robot" else state["task_qpos"][key]
        if np.shape(values) != (count,) or not np.isfinite(values).all():
            raise ValueError(f"Invalid joints for {key}")
    result = {}
    for actor, target in expected.items():
        shape = geometry[actor]
        xy = np.asarray(shape["footprint_mm"], float)
        if (type(shape["shape_count"]) is not int or shape["shape_count"] <= 0 or xy.ndim != 2 or xy.shape[1] != 2
                or len(xy) < 3 or not np.isfinite(xy).all()):
            raise ValueError(f"Invalid collision footprint for {actor}")
        pose = row["after_five_holds"][actor]["xyz_wxyz"] if held else row["poses_xyz_wxyz"][actor]
        origin = np.asarray(pose[:2], float) * 1000
        try:
            planes = ConvexHull(xy).equations
        except QhullError as exc:
            raise ValueError(f"Degenerate footprint for {actor}") from exc
        if (not np.isfinite(origin).all() or np.max(planes[:, :2] @ origin + planes[:, 2]) > .001):
            raise ValueError(f"Detached collision footprint for {actor}")
        edge = float(min(np.min(xy - 1000 * TABLE[0]), np.min(1000 * TABLE[1] - xy)))
        # Archived hulls use 0.0001 mm precision. The rectangular support inset is 5 mm.
        if edge < SUPPORT_MM or not math.isclose(edge, shape["table_edge_mm"], abs_tol=.001):
            raise ValueError(f"Invalid table support for {actor}")
        error = abs(shape["bottom_z_mm"] - target)
        if not error < BOTTOM_TOLERANCE_MM:
            raise ValueError(f"Invalid collision height for {actor}")
        result[actor] = dict(expected_bottom_mm=target, bottom_error_mm=error, table_edge_mm=edge)
    compare(family, row, held, archived)
    return result
