"""Decode published centre boxes and the original furniture cell catalogue."""
import numpy as np

from .reference import catalogue, point, rotate


def expected(stage, mode, values):
    rack = [[-.195, .225], [.035, .670]]
    rail = [[-.270, -.695], [-.025, -.300]]
    cell = None
    if values["component"] == "native_cell":
        groups = catalogue("furniture_assembly/position_workspace.json")["tasks"][stage]["groups"]
        index = values["cell"]
        for group in groups:
            if index < len(group["centers_m"]):
                c = np.array(group["centers_m"][index])
                h = np.array(group["half_m"])
                cell = np.stack((c - h, c + h))
                break
            index -= len(group["centers_m"])
        if cell is None:
            raise ValueError("Cell missing from the published catalogue")
        if stage == "LayFlatPanel":
            rack = cell[:, :2]
    rack_yaw = values["rack_yaw_deg"]
    if cell is not None and stage == "LayFlatPanel":
        rack_yaw = group["yaw_deg"][0]
    result = {"rack": [*point(values, "rack", rack), rack_yaw]}
    if stage != "LayFlatPanel":
        yaw = values["panel_yaw_deg"] if cell is None else group["yaw_deg"][0]
        radians = np.radians(7 if mode == "rectangular" else yaw)
        c, s = abs(np.cos(radians)), abs(np.sin(radians))
        half = np.array([.225 - .190*c - .095*s, .135 - .190*s - .095*c])
        center = np.array([-.130, -.060])
        lo, hi = center - half, center + half
        if cell is not None:
            lo, hi = np.maximum(lo, cell[0, :2]), np.minimum(hi, cell[1, :2])
        panel = point(values, "panel", (lo, hi))
        result["panel"] = [*panel, yaw]
    else:
        result["panel"] = result["rack"].copy()
    if stage == "InsertRail" and cell is not None:
        delta = point(values, "rail_local", cell[:, 2:])
        result["rail"] = [*(panel + rotate(delta, yaw)), group["yaw_deg"][1]]
    elif stage == "FastenScrew":
        result["rail"] = [*(panel + rotate([.025, 0], yaw)), yaw]
    else:
        result["rail"] = [*point(values, "rail", rail), values["rail_yaw_deg"]]
    return result
