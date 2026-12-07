"""Reference arithmetic for the audit, independent of the sampled layout and its pose log."""
from functools import lru_cache
import json
from pathlib import Path

import numpy as np


@lru_cache(maxsize=None)
def catalogue(relative_path):
    root = Path(__file__).resolve().parents[3]
    return json.loads((root / "tasks" / relative_path).read_bytes())


def point(values, role, bounds):
    if role + "_xy_m" in values:
        return np.array(values[role + "_xy_m"], dtype=float)
    low, high = np.asarray(bounds, dtype=float).reshape(2, 2)
    u, v = values[role + "_uv"]
    return np.array([low[0] * (1 - u) + high[0] * u, low[1] * (1 - v) + high[1] * v])


def rotate(xy, degrees):
    angle = np.deg2rad(degrees)
    x, y = xy
    return np.array([x * np.cos(angle) - y * np.sin(angle), x * np.sin(angle) + y * np.cos(angle)])


def rectangle(lo, hi):
    return np.asarray([lo, [hi[0], lo[1]], hi, [lo[0], hi[1]]])


def separation(a, b):
    edges = np.concatenate([np.roll(p, -1, axis=0) - p for p in (a, b)])
    edges = edges[np.linalg.norm(edges, axis=1) > 1e-9]
    axes = edges[:, [1, 0]] * [-1, 1] / np.linalg.norm(edges, axis=1)[:, None]
    x, y = a @ axes.T, b @ axes.T
    return float(np.maximum(x.min(0) - y.max(0), y.min(0) - x.max(0)).max())
