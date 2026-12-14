"""Fit a world-axis rectangle to an intersection of certified whole-cell masks."""

import numpy as np


def maximum_rectangle(mask, x_edges, y_edges):
    """Maximize physical area, breaking ties by (xmin, ymin, xmax, ymax).

    Rows follow increasing Y, columns increasing X. A true entry certifies
    its entire closed cell under the conditions used to construct the mask.
    Edges are integer world millimetres so tied areas compare exactly.
    """
    mask = np.asarray(mask)
    x_edges, y_edges = np.asarray(x_edges), np.asarray(y_edges)
    if (mask.dtype != bool or mask.ndim != 2 or
            mask.shape != (len(y_edges) - 1, len(x_edges) - 1)):
        raise ValueError("Expected a boolean cell mask indexed by Y then X")
    for edges in (x_edges, y_edges):
        if edges.ndim != 1 or edges.dtype.kind not in "iu" or np.any(np.diff(edges.astype(float)) <= 0):
            raise ValueError("Grid edges must be strictly increasing integer millimetres")
    x_edges, y_edges = list(map(int, x_edges)), list(map(int, y_edges))
    # For every bottom/top pair, a maximal rectangle occupies a complete
    # contiguous run of columns. The stack enumerates those runs in O(X*Y).
    starts = np.zeros(mask.shape[1], dtype=np.intp)
    best_area, best_box = 0, None
    for row, valid in enumerate(mask):
        starts[~valid] = row + 1
        stack = []
        for col in range(len(valid) + 1):
            bottom = int(starts[col]) if col < len(valid) else row + 1
            left = col
            while stack and stack[-1][1] < bottom:
                left, start_row = stack.pop()
                area = (x_edges[col] - x_edges[left]) * (y_edges[row + 1] - y_edges[start_row])
                box = (x_edges[left], y_edges[start_row], x_edges[col], y_edges[row + 1])
                if area > best_area or (area == best_area and box < best_box):
                    best_area, best_box = area, box
            if bottom <= row and (not stack or stack[-1][1] != bottom):
                stack.append((left, bottom))
    return {"rectangle_mm": best_box, "area_mm2": best_area,
            "whole_cells": int(mask.sum()), "grid_cells": int(mask.size)}


def sample_rectangle(box):
    """Name corners, edges and interior points. Coordinates use world millimetres."""
    xmin, ymin, xmax, ymax = box

    def divisions(low, high, spacing):
        return np.linspace(low, high, max(1, int(np.ceil((high - low) / spacing))) + 1)

    groups = {}
    for name, x in (("xmin", xmin), ("xmax", xmax)):
        groups[name] = [(x, float(y)) for y in divisions(ymin, ymax, 30)]
    for name, y in (("ymin", ymin), ("ymax", ymax)):
        groups[name] = [(float(x), y) for x in divisions(xmin, xmax, 30)]
    def interior(low, high):
        inside = divisions(low, high, 50)[1:-1]
        return inside if len(inside) else [(low + high) / 2]

    groups["interior"] = [(float(x), float(y)) for x in interior(xmin, xmax)
                          for y in interior(ymin, ymax)]
    return groups
