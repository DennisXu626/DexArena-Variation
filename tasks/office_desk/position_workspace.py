"""Sample the shared-desk rectangles or replay an explicit layout."""

from hashlib import sha256
import json
import math
from collections.abc import Mapping
from functools import lru_cache
from numbers import Integral, Real
from pathlib import Path
from sys import float_info

import numpy as np


@lru_cache(maxsize=1)
def shared_desk_bounds():
    return json.loads(Path(__file__).with_name("shared_desk_bounds.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def rectangular_workspace():
    path = Path(__file__).resolve().parents[2] / "tools/variation/position_profiles/office_rectangles.json"
    raw = path.with_name("office_approved.json").read_bytes()
    preview = validate_preview(json.loads(path.with_name("office_preview.json").read_bytes()), raw)
    return validate_final(json.loads(path.read_bytes()), preview)


def validate_final(data, preview):
    """Manual endpoints use whole millimetres inside the historical 5 mm preview."""
    bounds = data.get("rectangles_mm")
    if (data.get("purpose") != "teleoperation-final"
            or any(data.get(k) != preview[k] for k in ("frame", "units", "order", "approved_history_sha256"))
            or not isinstance(bounds, dict) or bounds.keys() != preview["rectangles_mm"].keys()):
        raise ValueError("Unrecognized final Office range or parent")
    for device, (a, b, c, d) in preview["rectangles_mm"].items():
        rect = bounds[device]
        if not isinstance(rect, list) or len(rect) != 4 or not all(type(n) is int for n in rect):
            raise ValueError("Expected four integer millimetre coordinates")
        x, y, u, v = rect
        if not (a <= x < u <= c and b <= y < v <= d):
            raise ValueError("Final Office rectangle must stay within its preview")
    return data


def validate_preview(data, history_bytes):
    """Keep the estimated teleoperation range separate from the approved physical history."""
    from tools.variation.rectangular_release import candidate_rectangles
    history = json.loads(history_bytes)
    parent = candidate_rectangles(history["original_mm"], history["approved"], expected_counts=history["counts"])
    bounds = data["rectangles_mm"]
    if (data.get("purpose") != "teleoperation-preview" or data.get("units") != "mm"
            or data.get("order") != ["xmin", "ymin", "xmax", "ymax"]
            or data.get("approved_history_sha256") != sha256(history_bytes).hexdigest()
            or set(bounds) != set(parent)):
        raise ValueError("Unrecognized Office teleoperation range or parent")
    for device, (a, b, c, d) in parent.items():
        x, y, u, v = bounds[device]
        offsets = (x-a, y-b, c-u, d-v)
        if (not all(type(n) in (float, int) and math.isfinite(n) for n in bounds[device])
                or not (x < u and y < v) or any(s < 0 or s % 5 for s in offsets)):
            raise ValueError("Preview must stay within reviewed bounds on the 5 mm grid")
    return data


@lru_cache(maxsize=3)
def workspace_table(device):
    bounds = shared_desk_bounds()
    spec = rectangular_workspace()
    table = dict(bounds["devices"][device], rect_mm=spec["rectangles_mm"][device])
    x, y, X, Y = np.asarray(table["rect_mm"]) / 1000
    cx, cy = (x + X) / 2, (y + Y) / 2
    presets = {"near": [x, cy, 0], "far": [X, cy, 0], "left": [cx, Y, 0],
               "right": [cx, y, 0], "reference": [cx, cy, 0]}
    return dict(table, version=spec["version"], yaw_deg=(-30., 30.), presets=presets)


def cell_at(table, xy, yaw):
    """Return the accepted rectangle (mm), allowing only float32 edge roundoff."""
    rect = table["rect_mm"]
    x, y, X, Y = (mm / 1000 for mm in rect)
    if (table["yaw_deg"][0] <= yaw <= table["yaw_deg"][1]
            and x - 2e-8 <= xy[0] <= X + 2e-8 and y - 2e-8 <= xy[1] <= Y + 2e-8):
        return rect
    return None


class OfficeWorkspace:
    def __init__(self, device, num_envs):
        self.device = device
        self.table = workspace_table(device)
        self.seeds = [0] * num_envs
        self.counts = [0] * num_envs
        self.episodes = [None] * num_envs

    def fixed(self, request, device=None):
        device = self.device if device is None else device
        table = workspace_table(device)
        if isinstance(request, str):
            try:
                x, y, yaw = table["presets"][request]
            except KeyError as exc:
                raise ValueError(f"Unknown {device} workspace preset {request!r}") from exc
            return (x, y), yaw
        xy_field = f"{device}_xy_m"
        yaw_field = f"{device}_yaw_offset_deg"
        if not isinstance(request, Mapping) or set(request) != {xy_field, yaw_field}:
            raise ValueError(f"Office workspace needs {xy_field} and {yaw_field}")
        xy, yaw = request[xy_field], request[yaw_field]
        if (
            not isinstance(xy, (tuple, list))
            or len(xy) != 2
            or any(isinstance(x, bool) or not isinstance(x, Real) or not -float_info.max <= x <= float_info.max for x in xy)
            or isinstance(yaw, bool)
            or not isinstance(yaw, Real)
            or cell_at(table, xy, yaw) is None
        ):
            raise ValueError(f"Outside screened {device} workspace")
        return tuple(map(float, xy)), float(yaw)

    def draw(self, seed, index, count, device=None):
        device = self.device if device is None else device
        table = workspace_table(device)
        role_index = ("laptop", "keyboard", "mouse").index(device)
        rng = np.random.default_rng(np.random.SeedSequence([int(seed), index, count, role_index, 0x4F4646]))
        yaw = float(rng.uniform(*table["yaw_deg"]))
        x, y, X, Y = table["rect_mm"]
        xy = rng.uniform((x, y), (X, Y)) / 1000
        return tuple(map(float, xy)), yaw

    def fixed_scene(self, request):
        devices = rectangular_workspace()["rectangles_mm"]
        if isinstance(request, str):
            return {name: self.fixed(request if name == self.device else "reference", name)
                    for name in devices}, 90.
        if not isinstance(request, Mapping):
            raise ValueError("Expected a device placement mapping")
        known = {name + suffix for name in devices for suffix in ("_xy_m", "_yaw_offset_deg")}
        if self.device != "laptop":
            known.add("passive_lid_deg")
        if set(request) - known:
            raise ValueError("Unknown workspace fields")
        lid = request.get("passive_lid_deg", 90.)
        if isinstance(lid, bool) or not isinstance(lid, Real) or not 85. <= lid <= 100.:
            raise ValueError("Passive laptop opening must lie in [85, 100] degrees")
        scene = {}
        for name in devices:
            pair = {k: request[k] for k in (name+"_xy_m", name+"_yaw_offset_deg") if k in request}
            scene[name] = self.fixed(pair if pair or name == self.device else "reference", name)
        return scene, float(lid)

    def prepare(self, selected, seed, options):
        """Build the entire request transactionally, committing only after native reset succeeds."""
        seeds = self.seeds.copy()
        counts = self.counts.copy()
        records = self.episodes.copy()
        if seed is not None:
            values = [seed] if isinstance(seed, Integral) else list(seed)
            if len(values) == 1:
                values *= len(seeds)
            if len(values) != len(seeds) or any(not isinstance(v, Integral) or v < 0 for v in values):
                raise ValueError(
                    "Workspace reseeding needs an integer or one non-negative integer per environment"
                )
            seeds, counts = list(map(int, values)), [0] * len(seeds)
        if "workspace_placement" in options:
            if "position_layout" in options or "reset_to_env_states" in options:
                raise ValueError(
                    "workspace_placement conflicts with position_layout or state restoration"
                )
            requests = options["workspace_placement"]
            if not isinstance(requests, Mapping) or set(requests) != set(map(str, selected)):
                raise ValueError("workspace_placement needs one string key per selected environment")
            fixed = {i: self.fixed_scene(requests[str(i)]) for i in selected}
        else:
            fixed = None
        if "position_layout" in options or "reset_to_env_states" in options:
            for i in selected:
                records[i] = None
            return options, (seeds, counts, records)
        layout, scenes = {}, {}
        for i in selected:
            if fixed is None:
                poses = {role: self.draw(seeds[i], i, counts[i], role)
                         for role in rectangular_workspace()["rectangles_mm"]}
                lid = 90.
            else:
                poses, lid = fixed[i]
            xy, yaw = poses[self.device]
            scenes[str(i)] = {name: [*pair, angle] for name, (pair, angle) in poses.items()}
            if self.device != "laptop":
                scenes[str(i)]["passive_lid_deg"] = lid
            layout[str(i)] = (xy, math.radians(yaw))
            records[i] = dict(
                version=self.table["version"],
                seed=seeds[i],
                draw_index=counts[i],
                mode="fixed" if fixed is not None else "random",
                devices=scenes[str(i)],
                xy_m=xy,
                yaw_offset_deg=yaw,
            )
            if fixed is None:
                counts[i] += 1
        return {**options, "position_layout": layout, "_workspace_devices": scenes}, (seeds, counts, records)
