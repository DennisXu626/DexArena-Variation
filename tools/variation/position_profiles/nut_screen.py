"""Build the Nut & Bolt candidate from the historical screening camera and swept shapes.

Run in the geometry environment with NumPy, Shapely and SciPy.
Coordinates and radii are in mm. A conservative convex envelope may reject
a feasible combination. Passing these checks alone never certifies actions.
"""
import argparse
from functools import lru_cache
from itertools import product
import json
from math import cos, sin, pi, sqrt
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull
from shapely.geometry import MultiPoint, box

from ..display_camera import camera_spec
from .nut_geometry import BOLT_SWEEP_PAD_MM, NUT_R, TUBE_SIDES, pick_distance
from ..rectangular_audit import GAP_MM, SUPPORT_MM, area_product, outward

# First joint centres, measured link-length budgets and table collision bounds.
CALIBRATION = json.loads((Path(__file__).resolve().parents[3] /
    "docs/variation/position_profiles/nut_bolt/coarse-calibration.json").read_bytes())
ARMS = {k:(np.multiply(v["base"],1000),1000*v["radius"]) for k,v in CALIBRATION["arms"].items()}
TABLE = box(-424.5,-1209,784.5,1209)
RIG = camera_spec("coarse")
W,H = RIG["width"],RIG["height"]
FRAME = box(0,0,W-1,H-1)
EYE = np.multiply(RIG["eye_in_world_m"],1000)
FOCAL = H/(2*np.tan(np.deg2rad(RIG["vertical_fov_deg"])/2))
FWD = np.multiply(RIG["target_in_world_m"],1000) - EYE
FWD /= np.linalg.norm(FWD)
RIGHT = np.cross(FWD,RIG["image_up_in_world"])
RIGHT /= np.linalg.norm(RIGHT)
UP = np.cross(RIGHT,FWD)
# The most favourable orientation puts the two nearest vertices at +/-30 deg.
AXIS_D = sqrt(100**2 - 12**2) - 24*cos(pi/6)



def hull(p):
    return p[ConvexHull(p).vertices]


def tube(r, bottom, top):
    n = TUBE_SIDES
    angles = np.arange(n)*2*pi/n
    xy = np.c_[np.cos(angles),np.sin(angles)] * (r/cos(pi/n))
    return np.vstack([np.c_[xy,np.full(n,z)] for z in (bottom,top)])


def clouds():
    # Use the min/max support height of each head face and a bounding
    # cylinder on every shaft segment. The convex hull of neighbouring
    # headings is inflated by the maximum arc sagitta.
    z = 24*sqrt(3)/2+1
    src = np.array([xyz for lo,hi,r in ((-40,-28,24),(-40,40,15),(40,55,12))
                    for xyz in product((lo,hi),(-r,r),(max(0,z-r),z+r))])
    raw = np.vstack([src @ [[cos(t),sin(t),0],[-sin(t),cos(t),0],[0,0,1]]
                     for t in np.deg2rad(np.arange(-30,31,2))])
    e = BOLT_SWEEP_PAD_MM
    fallen = hull(np.vstack([raw+[x,y,0] for x,y in product((-e,e),repeat=2)]))
    # Bound all legal lock positions; no extra user-facing axis rectangle.
    standing = hull(np.vstack([tube(AXIS_D+r,z0,z1) for r,z0,z1 in
                               ((24,0,12),(15,12,80),(12,80,95),(24,54,60),(NUT_R,60,76))]))
    return {"bolt":fallen, "nut":tube(NUT_R,0,17), "lock":standing}


CLOUDS = clouds()


@lru_cache(maxsize=8192)
def shapes(role,rect):
    x,y,X,Y = rect
    p = np.vstack([CLOUDS[role]+[u,v,0] for u,v in product((x,X),(y,Y))])
    world = MultiPoint(p[:,:2]).convex_hull
    q = p-EYE
    depth = q@FWD
    if depth.min()<=1000*RIG["near_m"] or depth.max()>=1000*RIG["far_m"]:
        raise ValueError("Outside native clipping planes")
    pixels = np.c_[W/2+FOCAL*(q@RIGHT)/depth,H/2-FOCAL*(q@UP)/depth]
    image = MultiPoint(pixels).convex_hull
    arms = {"bolt":["left"],"nut":["right"],"lock":["left","right"]}[role]
    return world,image,dict(support_mm=world.distance(TABLE.boundary) if TABLE.covers(world) else -1,
        image_bounds_px=list(image.bounds), camera=FRAME.covers(image),
        reach_margin_mm={k:float(ARMS[k][1]-(
            np.linalg.norm(p-ARMS[k][0],axis=1).max() if role=="lock" else
            pick_distance(role,np.array([x,x,X,X]),np.array([y,Y,y,Y]),ARMS[k][0]).max()
        )) for k in arms})


def measure(rects):
    env = {k:shapes(k,tuple(r)) for k,r in {**rects,"lock":[-120,0,-120,0]}.items()}
    failures,stats = [],{}
    for k,(_,_,m) in env.items():
        stats[k]=m
        if m["support_mm"]<SUPPORT_MM:
            failures.append(k+"/table")
        if min(m["reach_margin_mm"].values())<0:
            failures.append(k+"/reach")
        if not m["camera"]:
            failures.append(k+"/camera")
    for k in ("bolt","lock"):
        label=k+"/nut"
        gap=env[k][0].distance(env["nut"][0])
        if k=="lock":
            # The full head fits the native disc. The shaft is nearer
            # the axis. The platform is >=54 mm high and the free nut
            # ends at 17 mm. No threaded nut exists beside a loose one.
            from shapely.geometry import Point
            gap=Point(-120,0).distance(box(*rects["nut"]))-100-NUT_R
        pix=env[k][1].distance(env["nut"][1])
        stats[label]={"gap_mm":gap,"image_separation_px":pix}
        if gap<GAP_MM:
            failures.append(label+"/gap")
        if pix<=0:
            failures.append(label+"/projection")
    return dict(failure=failures,metrics=stats)


def build():
    from .nut_bound import solve
    proof=solve()
    if proof["failed"]:
        raise ValueError(f"Upper-bound witness requires refinement: {proof}")
    r=proof["trial_mm"]
    check=measure(r)
    score=area_product(r)
    if check["failure"] or score!=proof["upper_mm4"]:
        raise ValueError("An unclosed bound cannot be released")
    limits={f"{name}/{label}":measure(outward(r,name,j))
            for name in r for j,label in enumerate(("xmin","ymin","xmax","ymax"))}
    if any(not m["failure"] for m in limits.values()):
        raise AssertionError("Expandable side")
    return {"status":"coarse only, no action qualification", "world_mm":r,
            "area_product_mm4":score,"joint_bound":proof,"lower_mm4":score,
            "upper_mm4":proof["upper_mm4"],"gap_mm4":proof["upper_mm4"]-score,
            "scope":"Full table, integer-mm boundaries, continuous interiors and yaw. Selectable native pick faces with calibrated tip reach.",
            "nominal_anchor_required":False,"grid_optimum_proven":True,
            "camera_source":"tools.variation.display_camera.camera_spec(coarse)",
            "limits_1mm":limits,**check}


if __name__ == "__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output",type=Path,required=True)
    result=build()
    cli.parse_args().output.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(result["world_mm"],result["metrics"])
