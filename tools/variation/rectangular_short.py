"""Common finite boundary design and unanimous voting for the four position families.

The current round fixes quarter_points=False before results are inspected.
All lengths are world millimetres. Only identical physical inputs share a run.
"""
from fractions import Fraction
from itertools import combinations
from math import dist

SIDES = ("xmin", "xmax", "ymin", "ymax")
BACKENDS = ("cpu", "cuda")
QUARTER_POINTS = False


def _bounds(rect):
    x, y, X, Y = (Fraction(str(v)) for v in rect)
    if not (x < X and y < Y):
        raise ValueError("Expected a positive XY rectangle")
    return x, y, X, Y


def design(rect, *, quarter_points=QUARTER_POINTS):
    """Use exact fractions first, then serialize numeric XY in increasing order."""
    if type(quarter_points) is not bool:
        raise TypeError("Declare the optional long-edge policy before execution")
    x, y, X, Y = _bounds(rect)
    edges = {}
    for side, a, b in zip(SIDES, ((x, y), (X, y), (x, y), (x, Y)),
                          ((x, Y), (X, Y), (X, y), (X, Y))):
        steps = 4 if quarter_points and max(v-u for u, v in zip(a, b)) >= 400 else 2
        edges[side] = [[float(u + (v-u)*Fraction(i, steps)) for u, v in zip(a, b)]
                       for i in range(steps+1)]
    return edges


def unique_points(rect, *, quarter_points=QUARTER_POINTS):
    """Four corners, four exact midpoints, then any predeclared quarter points."""
    sides = list(design(rect, quarter_points=quarter_points).values())
    pts = [edge[j] for edge in sides[:2] for j in (0, -1)]
    pts.extend(edge[len(edge)//2] for edge in sides)
    pts.extend(edge[j] for edge in sides if len(edge) == 5 for j in (1, 3))
    if len({tuple(p) for p in pts}) != len(pts):
        raise ValueError("Insufficient numerical precision for the selected points")
    return pts


def spacing_mm(rect, *, quarter_points=QUARTER_POINTS):
    return min(dist(a, b) for a, b in combinations(unique_points(rect, quarter_points=quarter_points), 2))


def tally(votes):
    """A single backend in a single frozen group. U blocks retention, F requires repair."""
    votes = tuple(votes)
    if not votes or any(v not in ("P", "F", "U") for v in votes):
        raise ValueError("Expected a nonempty group of P/F/U votes")
    n = len(votes)
    return dict(N=n, P=votes.count("P"), F=votes.count("F"), U=votes.count("U"),
                threshold=n, passed=all(v == "P" for v in votes))


def judge(members, votes, *, special=False, expected=3, unresolved=()):
    """Use preregistered IDs. A missing row never reduces the denominator."""
    ids = tuple(members)
    if expected not in (3, 5) or len(ids) != (1 if special else expected) or len(set(ids)) != len(ids):
        raise ValueError("Incomplete or repeated positions in a boundary group")
    result = {backend: tally(votes.get(i, {}).get(backend, "U") for i in ids) for backend in BACKENDS}
    result["unresolved"] = list(unresolved)
    result["passed"] = not result["unresolved"] and all(result[k]["passed"] for k in BACKENDS)
    return result
