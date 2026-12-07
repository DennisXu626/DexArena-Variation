"""World-XY centre domains in metres, local UV coordinates and projected collision checks."""
from numbers import Real

import numpy as np


class UnavailableLayout(ValueError):
    """The requested layout has no supported placement under these conditions."""

    def __init__(self, message, code="unavailable"):
        super().__init__(message)
        self.code = code


def number(value):
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, Real) or not np.isfinite(value):
        raise ValueError("Coordinates and angles must be finite numbers")
    return float(value)


def pair(value):
    if not isinstance(value, (list, tuple, np.ndarray)) or np.shape(value) != (2,):
        raise ValueError("Expected two coordinates")
    return np.asarray([number(v) for v in value])


class Draw:
    """Resolve fixed or independently sampled coordinates and retain the complete replay request."""
    def __init__(self, request, rng):
        if not isinstance(request, dict):
            raise ValueError("A profile row must be an object")
        self.request = dict(request)
        self.rng = rng
        self.used = set()
        self.applied = {}
        self.bounds = {}
        self.sampled = False

    def parameter(self, name, low, high):
        self.used.add(name)
        self.sampled |= name not in self.request and low != high
        value = number(self.request[name]) if name in self.request else self.rng.uniform(low, high)
        if not low <= value <= high:
            raise UnavailableLayout(f"{name}={value} outside [{low}, {high}]")
        self.applied[name] = float(value)
        return float(value)

    def xy(self, role, bounds):
        low, high = np.asarray(bounds, dtype=float).reshape(2, 2)
        if np.any(high <= low):
            raise UnavailableLayout(f"No positive-area {role} region", f"empty_domain:{role}")
        uv_key, xy_key = role + "_uv", role + "_xy_m"
        self.used.update((uv_key, xy_key))
        if xy_key in self.request:
            if uv_key in self.request:
                raise ValueError(f"Specify either {xy_key} or {uv_key}")
            xy = pair(self.request[xy_key])
            uv = (xy - low) / (high - low)
            if np.any((xy < low - 3e-8) | (xy > high + 3e-8)):
                raise UnavailableLayout(f"{xy_key}={xy.tolist()} outside {bounds}")
            uv = np.clip(uv, 0, 1)
        else:
            self.sampled |= uv_key not in self.request
            uv = pair(self.request[uv_key]) if uv_key in self.request else self.rng.random(2)
            if np.any((uv < 0) | (uv > 1)):
                raise UnavailableLayout(f"{uv_key} must be in [0,1] on each axis")
        # Apply the same bounded coordinates that a later replay will use.
        xy = low + uv * (high - low)
        self.applied[uv_key] = uv.tolist()
        self.bounds[role] = [low.tolist(), high.tolist()]
        return xy

    def finish(self):
        unknown = self.request.keys() - self.used
        if unknown:
            raise ValueError(f"Unknown profile fields: {sorted(unknown)}")


def rotation(yaw):
    a = np.deg2rad(yaw)
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s], [s, c]])


def footprint(xy, yaw, bounds):
    x, y, X, Y = bounds
    return np.array([[x,y], [X,y], [X,Y], [x,Y]]) @ rotation(yaw).T + xy


def clear_table(outlines, table, gap=0.0):
    """Separating axes for convex polygons; positive gap gives a conservative clearance."""
    low, high = np.array(table).reshape(2, 2)
    for name, points in outlines.items():
        if (points < low - 1e-7).any() or (points > high + 1e-7).any():
            raise UnavailableLayout(f"{name} extends beyond the tabletop", f"table:{name}")
    items = list(outlines.items())
    for k, (name, a) in enumerate(items):
        for other, b in items[k+1:]:
            sides = np.concatenate([np.roll(p, -1, axis=0) - p for p in (a, b)])
            norms = np.linalg.norm(sides, axis=1)
            sides = sides[norms > 1e-10] / norms[norms > 1e-10, None]
            axes = np.stack((-sides[:, 1], sides[:, 0]), axis=1)
            pa, pb = a @ axes.T, b @ axes.T
            separation = np.maximum(pa.min(0) - pb.max(0), pb.min(0) - pa.max(0))
            if separation.max() <= gap - 1e-9:
                raise UnavailableLayout(f"{name} and {other} lack {gap:g} m of projected clearance",
                                        f"clearance:{name}/{other}")
