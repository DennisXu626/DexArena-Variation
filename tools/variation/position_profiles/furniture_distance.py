"""Certified bounds on distance between convex PhysX furniture parts (world metres)."""
from itertools import combinations
from dataclasses import dataclass

import numpy as np

from tools.variation.rectangular_audit import GAP_MM


@dataclass
class Shape:
    pose: np.ndarray
    kind: str
    extent: np.ndarray

    def support(self, direction):
        local = self.pose[:3, :3].T @ direction
        if self.kind == "box":
            vertex = self.extent * np.sign(local)
        elif self.kind == "cylinder":
            half, radius = self.extent
            rad = np.linalg.norm(local[1:])
            vertex = np.r_[half * np.sign(local[0]), radius * local[1:] / rad if rad else [0., 0.]]
        else:
            vertex = self.extent[np.argmax(self.extent @ local)]
        return self.pose[:3, :3] @ vertex + self.pose[:3, 3]

    def bounds(self):
        frame = self.pose[:3, :3]
        origin = self.pose[:3, 3]
        if self.kind == "box":
            size = np.abs(frame) @ self.extent
        elif self.kind == "cylinder":
            axis = frame[:, 0]
            size = np.abs(axis) * self.extent[0] + np.sqrt(np.maximum(0., 1-axis**2)) * self.extent[1]
        else:
            vertices = self.extent @ frame.T + origin
            return vertices.min(axis=0), vertices.max(axis=0)
        return origin-size, origin+size


def native_parts(actor):
    if hasattr(actor, "links"):
        return [part for link in actor.links for part in native_parts(link)]
    import sapien
    body = actor._bodies[0] if hasattr(actor, "_bodies") else actor._objs[0]
    shapes = body.get_collision_shapes()
    specs = []
    for shape in shapes:
        local = shape.local_pose.to_transformation_matrix().astype(float)
        if isinstance(shape, sapien.physx.PhysxCollisionShapeBox):
            kind, extent = "box", np.array(shape.half_size, dtype=float)
        elif isinstance(shape, sapien.physx.PhysxCollisionShapeCylinder):
            kind, extent = "cylinder", np.array([shape.half_length, shape.radius], dtype=float)
        elif isinstance(shape, sapien.physx.PhysxCollisionShapeConvexMesh):
            kind, extent = "mesh", np.asarray(shape.vertices, dtype=float) * np.asarray(shape.scale)
        else:
            raise ValueError(f"Unsupported furniture collision geometry {type(shape).__name__}")
        specs.append((actor, local, kind, extent))
    return specs


def world_parts(specs, index=0):
    poses = {}
    parts = []
    for actor, local, kind, extent in specs:
        if id(actor) not in poses:
            poses[id(actor)] = actor.pose.to_transformation_matrix()[index].detach().cpu().numpy().astype(float)
        parts.append(Shape(poses[id(actor)] @ local, kind, extent))
    return parts


def _simplex(points):
    """Closest point to the origin and its active simplex; enumerate faces in 3D."""
    best = (float("inf"), None, None)
    for size in range(1, min(4, len(points)) + 1):
        for face in combinations(range(len(points)), size):
            vertices = points[list(face)]
            if size == 1:
                weights = np.ones(1)
            else:
                edges = (vertices[1:] - vertices[0]).T
                part = np.linalg.lstsq(edges, -vertices[0], rcond=None)[0]
                weights = np.r_[1. - sum(part), part]
            if np.min(weights) < -1e-13:
                continue
            weights = np.maximum(weights, 0)
            weights /= sum(weights)
            point = weights @ vertices
            norm2 = point @ point
            if norm2 < best[0]:
                best = (norm2, vertices[weights > 1e-13], point)
    return best[1], best[2]


def distance_bounds(a, b, tolerance=1e-9):
    """GJK returns a certified separating plane lower bound and feasible upper bound."""
    def support(d):
        return a.support(d) - b.support(-d)
    direction = b.pose[:3, 3] - a.pose[:3, 3]
    if np.linalg.norm(direction) == 0:
        direction = np.array([1., 0., 0.])
    simplex = np.array([support(direction)])
    point = simplex[0]
    lower = 0.
    for _ in range(96):
        upper = np.linalg.norm(point)
        if upper <= tolerance:
            return 0., float(upper)
        closest = support(-point)
        lower = max(lower, float(point @ closest / upper))
        if upper - lower <= tolerance:
            return min(lower, float(upper)), float(upper)
        simplex, point = _simplex(np.vstack([simplex, closest]))
    upper = float(np.linalg.norm(point))
    return min(lower, upper), upper


def pair_distance(left, right, previous_upper=float("inf")):
    """Check all part pairs, pruning by proven AABB distances exceeding the current best upper bound."""
    candidates = []
    boxes_l = [s.bounds() for s in left]
    boxes_r = [s.bounds() for s in right]
    for i, (low, high) in enumerate(boxes_l):
        for j, (low2, high2) in enumerate(boxes_r):
            bound = np.linalg.norm(np.maximum(0, np.maximum(low - high2, low2 - high)))
            candidates.append((bound, i, j))
    best_upper = best_lower = float(previous_upper)
    for bound, i, j in sorted(candidates):
        if bound >= best_upper:
            break
        lo, hi = distance_bounds(left[i], right[j])
        best_lower = min(best_lower, lo)
        best_upper = min(best_upper, hi)
    if not left or not right or not np.isfinite(best_upper):
        raise ValueError("Furniture object has no supported collision parts")
    return best_lower, best_upper


def classify(bounds):
    lower, upper = bounds
    threshold = GAP_MM / 1000.
    if upper < threshold:
        return "below"
    if lower >= threshold:
        return "clear"
    return "unresolved"
