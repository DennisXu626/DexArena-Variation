"""Geometry and single-scene controls shared by the rectangular task variants."""
import json
from pathlib import Path

import numpy as np
import torch

SPEC = json.loads(Path(__file__).with_name("layout.json").read_text(encoding="utf-8"))
CAB = SPEC["cabinet"]
ORIGIN = np.array(CAB["origin_cm"]) / 100
EDGES = np.array(CAB["edges_cm"]) / 100
u, v = EDGES
ROOT_POLYGON_M = np.array([ORIGIN, np.array(CAB["handle_polygon_tip_cm"]) / 100,
                           ORIGIN + u, ORIGIN + u + v, ORIGIN + v])
edges = np.roll(ROOT_POLYGON_M, -1, axis=0) - ROOT_POLYGON_M
INWARD_NORMALS = np.column_stack([edges[:, 1], -edges[:, 0]]) / np.linalg.norm(edges, axis=1)[:, None]
REFERENCE_YAW = CAB["reference_yaw_deg"]
YAW_MIN, YAW_MAX = CAB["yaw_deg"]


class UnavailableLayout(ValueError):
    """The requested layout failed its physical screen."""


def table_xy(name, uv):
    return np.asarray(SPEC[name]["center_m"]) + (2 * uv - 1) * SPEC[name]["half_side_m"]


def inside_table(name, xy):
    center = xy.new_tensor(SPEC[name]["center_m"])
    # One float32 rounding unit permits explicitly requested boundary points.
    return ((xy - center).abs() <= SPEC[name]["half_side_m"] + torch.finfo(xy.dtype).eps).all(-1)


def largest_grid_rectangle(valid, depths, lateral):
    """Largest positive-area rectangle whose grid nodes all passed, in cm."""
    best_area, bounds = 0., None
    for i in range(len(depths) - 1):
        if not valid[i].any():
            continue
        columns = valid[i].copy()
        for j in range(i + 1, len(depths)):
            columns &= valid[j]
            if not columns.any():
                break
            changes = np.diff(np.r_[False, columns, False].astype(np.int8))
            for a, b in zip(np.flatnonzero(changes == 1), np.flatnonzero(changes == -1) - 1):
                area = (depths[j] - depths[i]) * (lateral[b] - lateral[a])
                if area > best_area:
                    best_area = area
                    bounds = np.array([[depths[i], lateral[a]], [depths[j], lateral[b]]])
    return bounds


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
