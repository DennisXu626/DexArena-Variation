"""Decode the published desk bounds, fixed outer neighbours and native reversed mouse frame."""
import numpy as np

from .reference import catalogue, point


def expected(stage, mode, values):
    devices = catalogue("office_desk/shared_desk_bounds.json")["devices"]
    result = {}
    for role, device in devices.items():
        bounds = np.asarray(device["rect_mm"]).reshape(2, 2) / 1000
        if values["component"] == "outer" and role != "laptop":
            x, y, yaw = devices["laptop"]["neighbours_m_deg"]["regular"][role]
        else:
            if values["component"] == "outer":
                bounds[:, 0] = [.145, .180]
            x, y = point(values, role, bounds)
            yaw = values[role + "_yaw_deg"]
        result[role] = [x, y, yaw + (180 if role == "mouse" else 0)]
    return result
