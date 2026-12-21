"""Compute conservative whole-cell masks for the furniture working sides in world millimetres."""
from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull
from scipy.spatial.transform import Rotation

from tools.variation.rectangular_audit import GAP_MM, SUPPORT_MM
from tools.variation.display_camera import camera_spec

ROLES = ("rack", "rail")
PLACEMENT_CENTER = np.array([-130.0, -60.0])
PLACEMENT_HALF = np.array([225.0, 135.0])



def yaw_sweep(points, step_degrees=0.5):
    angles = np.arange(-30, 30 + step_degrees / 2, step_degrees)
    cloud = np.vstack([Rotation.from_euler("z", a, degrees=True).apply(points) for a in angles])
    error = np.max(np.linalg.norm(points[:, :2], axis=1)) * (1 - np.cos(np.radians(step_degrees / 2)))
    return cloud[ConvexHull(cloud).vertices], error


def swept_parts(data):
    vertices = {k: np.asarray(v) * 1000 for k, v in data["collision_hulls_m"].items()}
    panel = vertices["panel"]
    upright = []
    for dx, dy, tilt in itertools.product((-12, 12), (-1, 1), (-1.5, 0, 1.5)):
        upright.append(Rotation.from_euler("x", 90 + tilt, degrees=True).apply(panel)
                       + [dx, dy, data["slot_z_m"] * 1000])
    rack, rack_error = yaw_sweep(np.vstack([vertices["rack"], *upright]))
    rack_error += max(np.linalg.norm(panel[:, 1:], axis=1)) * (1 - np.cos(np.radians(0.75)))
    screw = vertices["screw"]
    ring = np.arange(360) * np.pi / 180
    # The circumscribed ring covers every orientation of the wing during tightening.
    radius = max(np.linalg.norm(screw[:, :2], axis=1)) / np.cos(np.radians(0.5))
    wing = np.vstack([np.column_stack((radius * np.cos(ring), radius * np.sin(ring),
                                       np.full(len(ring), z))) for z in (min(screw[:, 2]), max(screw[:, 2]))])
    rail, rail_error = yaw_sweep(np.vstack([vertices["rail"], wing + [-110, 0, -3.5]]) + [0, 0, 6])
    return {"rack": (rack, rack_error), "rail": (rail, rail_error)}


def camera_planes(cam):
    eye = 1000 * np.asarray(cam["eye_in_world_m"])
    forward = 1000 * np.asarray(cam["target_in_world_m"]) - eye
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, cam["image_up_in_world"])
    right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    tan_half = np.tan(np.deg2rad(cam["vertical_fov_deg"] / 2))
    return eye, [("near", forward, 1000 * cam["near_m"]), ("far", -forward, -1000 * cam["far_m"]),
                 ("left", forward * tan_half * cam["width"] / cam["height"] + right, 0),
                 ("right", forward * tan_half * cam["width"] / cam["height"] - right, 0),
                 ("bottom", forward * tan_half + up, 0), ("top", forward * tan_half - up, 0)]


def limits(role, cloud, error, data, gap):
    centre, half = 1000 * np.asarray(data["table_center_half_m"])
    camera=camera_spec("coarse")
    measured=data["camera"]
    if ((measured["width"],measured["height"])!=(camera["width"],camera["height"])
            or any(not np.allclose(measured[k],camera[k],atol=1e-7,rtol=0) for k in
                   ("eye_in_world_m","target_in_world_m","image_up_in_world","vertical_fov_deg","near_m","far_m"))):
        raise ValueError("Historical furniture screening camera differs from the shared coarse camera")
    eye, planes = camera_planes(camera)
    linear = []
    for axis, name in enumerate(("x", "y")):
        base = np.eye(3)[axis]
        linear.append(("table/min_" + name, base, centre[axis] - half[axis] + SUPPORT_MM))
        linear.append(("table/max_" + name, -base, -centre[axis] - half[axis] + SUPPORT_MM))
    for label, normal, offset in planes:
        linear.append(("camera/" + label, normal, eye @ normal + offset))
    # Preserve each original work side and a legal independent receiving panel anywhere in
    # the painted area. Its rear/front support lines bound the whole panel and seated rail.
    sign = 1 if role == "rack" else -1
    boundary = PLACEMENT_CENTER[1] + sign * PLACEMENT_HALF[1]
    linear.append(("assembly_lane/clearance", np.array([0., sign, 0.]), sign * boundary + gap))
    # Project from the registered camera eye to the table. Every initial/assembled
    # silhouette stays on its own side of this separating plane through the eye.
    # Bound the actual 45 mm-high seated wing plus panel conservatively at this line.
    z_assembly = 45.0
    silhouettes = [eye[1] + (boundary-eye[1])*eye[2]/(eye[2]-z) for z in (0, z_assembly)]
    line = max(silhouettes) if sign == 1 else min(silhouettes)
    normal = np.array([0., sign, sign * (line-eye[1])/eye[2]])
    linear.append(("assembly_lane/visibility", normal, sign * line + 1e-6))
    supports = [(label, n[:2], offset - np.min(cloud @ n) + np.linalg.norm(n) * error)
                for label, n, offset in linear]
    hand = "left" if role == "rack" else "right"
    arm = data["arm"][hand]
    root = 1000 * np.asarray(arm["root_m"])
    target_z = 170.5 if role == "rack" else 8.0
    # Tag the operative points separately from projected solid extents.
    return supports, root, np.sqrt((arm["radius_m"] * 1000)**2 - (target_z - root[2])**2)


def solve(role, constraints, lattice):
    supports, root, radius = constraints
    ys = np.arange(-1210,1211,lattice)
    widths = []
    for y in ys:
        if (y - root[1]) ** 2 > radius ** 2:
            widths.append((1,0));continue
        reach_x = np.sqrt(radius ** 2 - (y-root[1]) ** 2)
        lo, hi = root[0] - reach_x, root[0] + reach_x
        for label, normal, limit in supports:
            a,b = normal
            if abs(a)>1e-12:
                bound=(limit-b*y)/a
                if a>0:lo=max(lo,bound)
                else:hi=min(hi,bound)
            elif b*y<limit:
                hi=lo-1;break
        widths.append((int(np.ceil(lo/lattice))*lattice, int(np.floor(hi/lattice))*lattice))
    bounds=np.array(widths)
    valid=np.where(bounds[:,0]<bounds[:,1])[0]
    best_area=0;best=None
    for j,start in enumerate(valid[:-1]):
        ends=valid[j+1:]
        # For convex constraints on a rectangle, the endpoints of either vertical
        # edge suffice; x-low(y) is convex, x-high(y) concave.
        west=np.maximum(bounds[start,0],bounds[ends,0]);east=np.minimum(bounds[start,1],bounds[ends,1])
        areas=(east-west)*(ys[ends]-ys[start]);ix=areas.argmax()
        if areas[ix]>best_area:
            best_area=int(areas[ix]);best=[int(west[ix]),int(ys[start]),int(east[ix]),int(ys[ends[ix]])]
    if best is None: raise ValueError("No nondegenerate rectangle for " + role)
    outer=[]
    for side in range(4):
        test=best.copy();test[side]+=(-1 if side<2 else 1)*lattice
        corners=np.array(list(itertools.product((test[0],test[2]),(test[1],test[3]))))
        values={name:float(np.min(corners@normal-limit)) for name,normal,limit in supports}
        values["arm/operative_point"]=float(radius-np.max(np.linalg.norm(corners-root[:2],axis=1)))
        outer.append({"edge":("xmin","ymin","xmax","ymax")[side],"outside_mm":test[side],
                      "violations":{k:v for k,v in values.items() if v<0}})
    return {"bounds_mm":best,"area_mm2":best_area,"outward":outer}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--calibration", type=Path,required=True)
    parser.add_argument("--output", type=Path,required=True)
    args=parser.parse_args()
    data=json.loads(args.calibration.read_text())
    result={"type":"conservative_geometric_candidates","surface_gap_mm":GAP_MM,
            "coordinate_lattice_mm":1,"roles":{}}
    for role,(cloud,error) in swept_parts(data).items():
        c=limits(role,cloud,error,data,GAP_MM)
        result["roles"][role]=solve(role,c,1)
    result["scope"]="Maximum area within the documented fixed assembly-lane separating half-spaces. The exact coupled physical optimum remains unverified."
    args.output.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
if __name__=="__main__":main()
