"""Read millimetre workstation boxes and the intersection of the native route catalogues."""
from functools import lru_cache
import numpy as np

from .reference import catalogue, point, rectangle, separation


@lru_cache(maxsize=1)
def cells():
    data = catalogue("pipette_transfer/workspace_cells.json")
    tasks = data["tasks"]
    result = []
    for yaw, centers in tasks["Long"]["cells"].items():
        aspiration = set(map(tuple, tasks["AspirateLiquid"]["cells"][yaw]))
        dispensing = set(map(tuple, tasks["DispenseLiquid"]["cells"][yaw]))
        for center in centers:
            if tuple(center[:4]) in aspiration and tuple(center[:2] + center[4:]) in dispensing:
                result.append((int(yaw), np.array(center).reshape(3, 2), data["half_mm"]))
    return result


def expected(stage, mode, values):
    names = ("stand", "cup", "rack")
    if values["component"] == "joint_cell":
        yaw, centers, half = cells()[values["cell"]]
        bounds = {k: np.stack((c - half, c + half)) / 1000 for k, c in zip(names, centers)}
    else:
        raw = catalogue("pipette_transfer/shared_table_bounds.json")["rect_mm"]
        bounds = {k: np.asarray(v).reshape(2, 2) / 1000 for k, v in raw.items()}
        yaw = values["stand_yaw_deg"]
    result = {k: [*point(values, k, bounds[k]), yaw if k == "stand" else 0] for k in names}
    result["test_tube"] = result["rack"].copy()
    result["pipette"] = [*result["stand"][:2], 0]
    return result


def cup_rack_gap(request):
    """Signed separating-axis projection of the published conservative envelopes."""
    angles = np.deg2rad(np.arange(0, 360, 360 / 32))
    cup = np.asarray(request["cup_xy_m"]) + (.059 / np.cos(np.pi / 32)) * np.column_stack((np.cos(angles), np.sin(angles)))
    rack = np.asarray(request["rack_xy_m"]) + rectangle([-.0685, -.0685], [.0685, .0685])
    return separation(cup, rack)
