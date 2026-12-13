"""Independent pose arithmetic for the rectangular Pipette readback."""
import json
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull

from .reference import catalogue, point, rectangle, rotate, separation


def expected(stage, mode, values):
    if mode != "rectangular":
        raise ValueError(f"Unsupported Pipette profile {mode}")
    bounds = catalogue("pipette_transfer/rectangular_bounds.json")["rect_mm"]
    centres = {k:point(values,k,np.asarray(r).reshape(2,2)/1000) for k,r in bounds.items()}
    yaw, rack_yaw = values["stand_yaw_deg"], values["rack_yaw_deg"]
    hole = values["tube_hole"]
    local = .035*np.array([hole%3-1,hole//3-1])
    # The native root is 220 mm up the axis from the physical gun tip.
    slope = np.tan(np.deg2rad(values["pipette_tilt_xy_deg"]))
    delta = np.asarray(values["pipette_tip_offset_xy_m"]) + .220*slope/np.sqrt(1+slope@slope)
    gun = centres["stand"] + rotate(delta,yaw)
    return {"stand":[*centres["stand"],yaw],"rack":[*centres["rack"],rack_yaw],"cup":[*centres["cup"],0.],
            "test_tube":[*(centres["rack"]+rotate(local,rack_yaw)),0.],"pipette":[*gun,0.]}


def cup_rack_gap(request):
    path = Path(__file__).parents[3]/"docs/variation/position_profiles/pipette/screen/geometry-input.json"
    vertices = np.asarray(json.loads(path.read_bytes())["collision_hulls"]["cup"])[:,:2]
    cup = np.asarray(request["cup_xy_m"])+vertices[ConvexHull(vertices).vertices]
    rack = rectangle([-.0685,-.0685],[.0685,.0685])
    rack = np.asarray(request["rack_xy_m"])+np.array([rotate(v,request.get("rack_yaw_deg",0)) for v in rack])
    return separation(cup,rack)
