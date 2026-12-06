"""Resolve the published spawn boxes, receiving disc and original settled-state donors."""
import numpy as np
from scipy.spatial.transform import Rotation

from .reference import catalogue, point


def expected(stage, mode, values):
    recorded = values["component"] == "recorded"
    pick = stage == "PickBolt"
    if recorded or not pick:
        data = (catalogue("nut_bolt/shared_pick_layouts.json") if pick else
                catalogue("nut_bolt/shared_receiving_layouts.json")[stage])
        i = data["presets"][values["preset"]] if recorded else values["donor_index"]
        donor = data["layouts"][i]
    nut_box = [[-.085, -.425], [.161, -.119]]
    if pick:
        if recorded:
            return {"bolt": [*donor["bolt_spawn_xy_m"], donor["bolt_spawn_yaw_deg"]],
                    "nut": [*donor["table_nut_xy_m"], donor["free_nut_yaw_deg"]]}
        return {"bolt": [*point(values, "bolt", [[-.362, -.566], [-.184, 1.014]]), values["bolt_yaw_deg"]],
                "nut": [*point(values, "nut", nut_box), values["nut_yaw_deg"]]}
    bounds = ([[-.196, -.076], [-.044, .076]] if mode == "wide" else [[-.171, -.054], [-.069, .056]])
    axis = donor["upright_bolt_xy_m"] if recorded else point(values, "axis", bounds)
    yaw = donor["upright_bolt_yaw_deg"]
    result = {"axis": [*axis, yaw], "platform": [*axis, 0.]}
    if stage == "SeatNut":
        xy = donor["table_nut_xy_m"] if recorded else point(values, "nut", nut_box)
        w, x, y, z = donor["free_nut_handoff"][1:5]
        heading = Rotation.from_quat([x, y, z, w]).as_euler("xyz", degrees=True)[2]
        result["nut"] = [*xy, heading]
    else:
        result["threaded_nut"] = [*axis, yaw + donor["threaded_nut_relative_yaw_deg"]]
    return result
