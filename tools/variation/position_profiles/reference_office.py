"""Independent UV decoding against the published world-XY centre domain."""
from pathlib import Path
import json

import numpy as np

from .reference import catalogue, point

def expected(stage, mode, values):
    devices = catalogue("office_desk/shared_desk_bounds.json")["devices"]
    root = Path(__file__).parent
    final = json.loads((root / "office_rectangles.json").read_bytes())["rectangles_mm"]
    result = {}
    with np.load(root / "office_screen.npz", allow_pickle=False) as mask:
        for role in devices:
            yaw = values[role + "_yaw_deg"]
            bounds = np.asarray(final[role], dtype=float).reshape(2, 2) / 1000
            if mode == "wide":
                edges = mask[role + "_angles"]
                layers = (edges[:-1] <= yaw) & (yaw <= edges[1:])
                j, i = np.nonzero(mask[role + "_all"][layers].any(axis=0))
                bounds = np.array([[mask["x"][i.min()], mask["y"][j.min()]],
                                   [mask["x"][i.max() + 1], mask["y"][j.max() + 1]]]) / 1000
            x, y = point(values, role, bounds)
            result[role] = [x, y, yaw + (180 if role == "mouse" else 0)]
    return result
