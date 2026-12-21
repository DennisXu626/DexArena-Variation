"""Sample and replay measured Pipette workstations, in scene metres."""
from collections.abc import Mapping
from functools import lru_cache
import json
from numbers import Real
from pathlib import Path
from sys import float_info

import numpy as np

from .position_layout import stand_dish_gap_m


SHARED_TASKS = {"AspirateLiquid", "DispenseLiquid"}
SHARED_POSITIONS = ("stand", "cup", "rack")


@lru_cache(maxsize=1)
def shared_table():
    return json.loads(Path(__file__).with_name("shared_table_bounds.json").read_bytes())


def shared_layout(item, minimum_gap):
    spec = shared_table()
    if isinstance(item, str) and item in spec["presets"]:
        item = spec["presets"][item]
    fields = {"stand_yaw_deg", *(obj + "_xy_m" for obj in SHARED_POSITIONS)}
    if not isinstance(item, Mapping) or set(item) != fields:
        raise ValueError("shared-table placement requires all three station XYs and stand yaw")

    positions = {}
    for name, bounds in spec["rect_mm"].items():
        pair = item[name + "_xy_m"]
        if (not isinstance(pair, (list, tuple)) or len(pair) != 2
                or any(isinstance(x, bool) or not isinstance(x, Real)
                       or not -float_info.max <= x <= float_info.max for x in pair)):
            raise ValueError(f"workspace {name} requires two finite scene coordinates")
        positions[name] = list(map(float, pair))
        if any(not lo / 1000 - 1e-9 <= value <= hi / 1000 + 1e-9
               for lo, value, hi in zip(bounds[:2], pair, bounds[2:])):
            raise ValueError(f"workspace {name} is outside the shared-table rectangle")

    yaw = item["stand_yaw_deg"]
    if isinstance(yaw, bool) or not isinstance(yaw, Real):
        raise ValueError("shared-table stand yaw must be one of the recorded headings")
    if yaw in spec["regular_yaw_deg"]:
        reference = spec["reference_mm"]
        moved = sum(any(abs(value - mm / 1000) > 1e-9
                        for value, mm in zip(positions[name], reference[name]))
                    for name in SHARED_POSITIONS)
        if moved > 1:
            raise ValueError("regular shared-table placements keep two stations at their references")
    elif not any(yaw == row[-1] and np.allclose(
        [positions[name] for name in SHARED_POSITIONS],
        np.asarray(row[:-1]).reshape(-1, 2) / 1000, atol=1e-9, rtol=0
    ) for row in spec["near_layouts_mm_deg"]):
        raise ValueError("near shared-table placement must match a frozen layout and heading")
    if stand_dish_gap_m(positions["stand"], positions["cup"], yaw) < minimum_gap - 1e-9:
        raise ValueError("stand and sample dish do not clear the minimum gap")
    return public_row(SHARED_POSITIONS, list(positions[name] for name in SHARED_POSITIONS), int(yaw))


def sample_shared_table(stream, minimum_gap):
    spec = shared_table()
    moving = SHARED_POSITIONS[int(stream.integers(len(SHARED_POSITIONS)))]
    bounds = spec["rect_mm"][moving]
    reference = spec["reference_mm"]
    yaw = int(stream.choice(spec["regular_yaw_deg"]))
    for _ in range(64):
        value = stream.uniform(bounds[:2], bounds[2:])
        points = [value if name == moving else reference[name] for name in SHARED_POSITIONS]
        item = public_row(SHARED_POSITIONS, np.asarray(points) / 1000, yaw)
        if stand_dish_gap_m(item["stand_xy_m"], item["cup_xy_m"], yaw) >= minimum_gap - 1e-9:
            return item
    raise RuntimeError("no shared-table sample met the stand-to-dish clearance")


@lru_cache(maxsize=3)
def workspace(task):
    source = json.loads(Path(__file__).with_name('workspace_cells.json').read_bytes())
    group = source['tasks'][task]
    cells = {int(yaw): np.asarray(rows, dtype=np.int32) for yaw, rows in group['cells'].items()}
    return group['objects'], cells, group['presets'], source['half_mm'], source['version']


def public_row(objects, values, yaw):
    xy = np.asarray(values).reshape(len(objects), 2)
    return {'stand_yaw_deg': yaw, **{name + '_xy_m': point.tolist() for name, point in zip(objects, xy)}}


def resolve(task, item):
    objects, cells, presets, half, _ = workspace(task)
    if isinstance(item, str) and item in presets:
        return public_row(objects, np.asarray(presets[item]) / 1000, 90)
    fields = {'stand_yaw_deg', *(obj + '_xy_m' for obj in objects)}
    if not isinstance(item, Mapping) or set(item) != fields:
        raise ValueError('workspace_placement requires a known preset or all active placement fields')
    yaw = item['stand_yaw_deg']
    if isinstance(yaw, bool) or not isinstance(yaw, Real) or yaw not in cells:
        raise ValueError('unsupported workspace stand yaw')
    coords = []
    for name in objects:
        pair = item[name + '_xy_m']
        if (not isinstance(pair, (list, tuple)) or len(pair) != 2 or
                any(isinstance(x, bool) or not isinstance(x, Real) or not -float_info.max <= x <= float_info.max for x in pair)):
            raise ValueError(f'workspace {name} requires two finite scene coordinates')
        coords.extend(map(float, pair))
    if not np.any(np.all(np.abs(cells[yaw] - np.asarray(coords) * 1000) <= half + 1e-5, axis=1)):
        raise ValueError('outside screened joint Pipette workspace')
    return public_row(objects, coords, int(yaw))


def sample(task, stream):
    objects, cells, _, half, _ = workspace(task)
    # Every box at one yaw has the same volume (also on the dual-arm rig).
    yaw = int(stream.choice(list(cells)))
    row = cells[yaw][stream.integers(len(cells[yaw]))]
    return public_row(objects, (row + stream.uniform(-half, half, size=len(row))) / 1000, yaw)
