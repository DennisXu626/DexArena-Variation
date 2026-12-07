"""Five co-present objects placed as three workstations, shared across the two hands."""
from functools import lru_cache
from numbers import Integral

import numpy as np
import torch

from tasks.pipette_transfer import pipette_transfer_aspirate_liquid, pipette_transfer_dispense_liquid
from tasks.pipette_transfer.position_layout import STAND_BASE_HALF_XY_M, DISH_COLLISION_RADIUS_LIMIT_M, stand_dish_gap_m
from tasks.pipette_transfer.position_workspace import shared_table, workspace
from tasks.pipette_transfer.pipette_transfer_long import PIPETTE_MIN_STAND_CUP_GAP
from . import pipette_guide
from .geometry import UnavailableLayout, clear_table, footprint

STAGES = {s: f"PipetteTransfer{s}-Sharpa-v1" for s in ("AspirateLiquid", "DispenseLiquid")}
LEGACY_TASK_WIDTHS = (4,)
OVERVIEW = "AspirateLiquid"
REQUEST_FIELDS = {'component', 'cell'} | {
    role + suffix for role in ('stand', 'cup', 'rack') for suffix in ("_xy_m", "_uv", "_yaw_deg")
}
TABLE = [[-.4245, -1.209], [.7845, 1.209]]
# The four rack feet extend 11 mm past the 57.5 mm half-span of the grids.
RACK_FOOT_HALF_SPAN = .0575 + .011


def workspace_mode(stage):
    return "shared_table"


@lru_cache(maxsize=1)
def joint_cells():
    # Intersect all three catalogues in physical millimetres. A complete cell
    # then has both short-task route screens and the dual-workstation screen.
    _, long_cells, _, half, _ = workspace("Long")
    _, aspirate, _, ha, _ = workspace("AspirateLiquid")
    _, dispense, _, hd, _ = workspace("DispenseLiquid")
    rows = []
    for yaw, centers in long_cells.items():
        a = set(map(tuple, aspirate[yaw]))
        d = set(map(tuple, dispense[yaw]))
        rows.extend((yaw, xyz, min(half, ha, hd)) for xyz in centers
                    if tuple(xyz[:4]) in a and tuple(xyz[[0,1,4,5]]) in d)
    return rows


def layout(stage, profile, draw):
    draw.used.add("component")
    component = draw.request.get("component")
    if component is None:
        component = ("joint_cell" if profile == "wide" and not draw.request and draw.rng.integers(2) else "table")
    draw.applied["component"] = component
    names = ("stand", "cup", "rack")
    if component == "table":
        bounds = {k: np.asarray(v).reshape(2, 2) / 1000 for k, v in shared_table()["rect_mm"].items()}
        yaw = draw.parameter("stand_yaw_deg", 60, 120)
    elif component == "joint_cell" and profile == "wide":
        catalog = joint_cells()
        draw.used.add("cell")
        index = draw.request.get("cell", None)
        if index is None:
            draw.sampled = True
            index = int(draw.rng.integers(len(catalog)))
        if isinstance(index, bool) or not isinstance(index, Integral) or not 0 <= index < len(catalog):
            raise UnavailableLayout("Unknown joint cell")
        yaw, center, half = catalog[index]
        yaw = draw.parameter("stand_yaw_deg", yaw, yaw)
        draw.applied["cell"] = int(index)
        bounds = {name: np.stack((xy - half, xy + half)) / 1000
                  for name, xy in zip(names, center.reshape(3, 2))}
    else:
        raise UnavailableLayout("Unknown component for the selected profile")
    xy = {k: draw.xy(k, bounds[k]) for k in names}
    if stand_dish_gap_m(xy["stand"], xy["cup"], yaw) < PIPETTE_MIN_STAND_CUP_GAP:
        raise UnavailableLayout("Stand and cup lack the required clearance")
    sx, sy = STAND_BASE_HALF_XY_M
    circle = np.arange(32) * (2 * np.pi / 32)
    radius = DISH_COLLISION_RADIUS_LIMIT_M / np.cos(np.pi / 32)
    outlines = {"stand": footprint(xy["stand"], yaw, [-sx,-sy,sx,sy]),
                "cup": xy["cup"] + radius * np.column_stack((np.cos(circle),np.sin(circle))),
                "rack": footprint(xy["rack"], 0, [-RACK_FOOT_HALF_SPAN] * 2 + [RACK_FOOT_HALF_SPAN] * 2)}
    clear_table(outlines, TABLE, PIPETTE_MIN_STAND_CUP_GAP)
    return {"stand_yaw_deg": float(yaw), **{k + "_xy_m": v.tolist() for k, v in xy.items()}}


def transfer_channels(source, target, candidate):
    from .handoff import physical_objects
    state, channels = physical_objects(source, candidate)
    start = source.profile_records[0]["layout"]
    end = target.profile_records[0]["layout"]
    if any(not np.allclose(start[key], end[key], atol=2e-6, rtol=0) for key in start):
        raise UnavailableLayout("Reset both workstations to the same fixed coordinates")
    parking = source.eval.parking_state()
    if not parking["returned"].item():
        raise UnavailableLayout("Pipette must be returned, stationary and clear of the hand at transfer")
    if not parking["released"].item():
        raise UnavailableLayout("Pipette plunger must be released at transfer")
    axis, wall = tube_guide_margins(source)
    if not (axis and wall):
        raise UnavailableLayout(f"Test tube must clear both guide grids at transfer (axis={axis}, wall={wall})")
    # The aspiration task's native success stays true after dispensing. Only
    # the parked state between the two real presses can start the receiver.
    phase, first, second = state["pipette_task_state"][0, :3].tolist()
    if phase != 1 or first != 1 or second != 0:
        raise UnavailableLayout("Pipette transfer requires completed aspiration and no dispense press")
    candidate["pipette_task_state"] = state["pipette_task_state"].clone()
    return channels + [("pipette_task_state", None)], "Five objects and six evaluator channels; receiver arm start retained."


def tube_guide_margins(env):
    """Check the full axis crossing and the measured collision wall at both grid slabs."""
    measurement = pipette_guide.measure(env)
    return measurement["axis_inside"], measurement["wall_inside"]


def restore_batch(env, state, selected):
    """Combine the singleton aliases written by older multi-scene Pipette snapshots."""
    if env.num_envs == 1 or not isinstance(state, dict):
        return state
    result = dict(state)
    for section, roles in (("actors", ("sample_cup", "test_tube", "tube_rack", "pipette_stand")),
                           ("articulations", ("pipette",))):
        entries = dict(state.get(section, {}))
        for role in roles:
            aliases = {i: entries.pop(f"{role}_{i}") for i in range(env.num_envs) if f"{role}_{i}" in entries}
            if not aliases:
                continue
            if any(i not in aliases for i in selected):
                raise ValueError(f"Incomplete legacy {role} rows for the selected environments")
            parts = [torch.as_tensor(aliases[i], device=env.device) for i in selected]
            if any(part.ndim != 2 or part.shape[0] != 1 for part in parts):
                raise ValueError(f"Legacy {role} aliases must be single rows")
            batch = torch.cat(parts)
            if role in entries and not torch.equal(torch.as_tensor(entries[role], device=env.device), batch):
                raise ValueError(f"Legacy {role} aliases disagree with the batched state")
            entries[role] = batch
        if section in state:
            result[section] = entries
    return result


class ApplyLayout:
    def _load_scene(self, options):
        super()._load_scene(options)
        if self.num_envs > 1:
            # Both the merged view and its one-row constituents are registered by
            # the native builder. Only the merged view has one row per scene.
            registry = self.scene.state_dict_registry
            for role in ("sample_cup", "test_tube", "tube_rack", "pipette_stand", "pipette"):
                objects = registry.articulations if role == "pipette" else registry.actors
                for i in range(self.num_envs):
                    self.remove_from_state_dict_registry(objects[f"{role}_{i}"])

    def _initialize_episode(self, env_idx, options):
        if self.profile_rows:
            self._workspace_fixed = self.profile_rows
        super()._initialize_episode(env_idx, options)

    def _forget_native_profile_record(self, i):
        self._workspace_records.pop(i, None)

    def _publish_profile_record(self, i, record, info):
        native = dict(version="position-profile-1", env_idx=i, **{k: record[k] for k in
                      ("profile","seed","draw_index","mode","layout")})
        self._workspace_records[i] = native
        info.setdefault("workspace_episode", {})[str(i)] = dict(native)

    def profile_objects(self, i):
        return {k: (getattr(self, k), i) for k in ("pipette_stand","pipette","sample_cup","tube_rack","test_tube")}
