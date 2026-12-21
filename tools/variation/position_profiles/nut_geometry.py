"""Continuous extrema of the actual native reset solids, world mm."""
from math import cos, sin, sqrt, pi
import numpy as np

COS = cos(pi/6)
SIN = sin(pi/6)
NUT_R = np.hypot(22*COS+3,22*.55)
HEAD_Z = 24*COS+1
BOLT_X_MIN = -40*COS-24*SIN
BOLT_Y = 40*SIN+24*COS
# Conservative arc correction between the 2° headings used by nut_screen.
BOLT_SWEEP_PAD_MM = 62*(1-cos(pi/180))
BOLT_SWEEP_Y_MM = BOLT_Y + BOLT_SWEEP_PAD_MM
TUBE_SIDES = 64
NUT_SWEEP_Y_MM = NUT_R / cos(pi/TUBE_SIDES)
ALIGN_X = -40*COS+24*SIN
TIP = tuple((40+.75*i,40+.75*(i+1),15*(.8-.55*i/19)) for i in range(20))
BOLT_X_MAX = max(np.hypot(hi,r) for _,hi,r in TIP)


def validate_rectangles(data, parent, scope):
    """Check an integer-mm subset at each step from screening to the final layout."""
    boxes = data.get("world_mm")
    if (data.get("scope") != scope or data.get("units") != "mm" or
            data.get("order") != ["xmin", "ymin", "xmax", "ymax"] or
            not isinstance(boxes, dict) or boxes.keys() != parent.keys()):
        raise ValueError("Invalid Nut and Bolt range or parent")
    for role, (a, b, c, d) in parent.items():
        rect = boxes[role]
        if not isinstance(rect, list) or len(rect) != 4 or not all(type(n) is int for n in rect):
            raise ValueError("Expected four integer millimetre coordinates")
        x, y, X, Y = rect
        if not (a <= x < X <= c and b <= y < Y <= d):
            raise ValueError(f"{role} must stay within its parent rectangle")
    return boxes


def check_placement_gap(boxes, centre_y_mm, radius_mm, gap_mm):
    """The robot sees +Y on its left. Keep both swept footprints clear at spawn."""
    if boxes["bolt"][1] - BOLT_SWEEP_Y_MM < centre_y_mm + radius_mm + gap_mm:
        raise ValueError("Swept bolt too close to the placement disc")
    if boxes["nut"][3] + NUT_SWEEP_Y_MM > centre_y_mm - radius_mm - gap_mm:
        raise ValueError("Swept nut too close to the placement disc")


def _head_sq(dx,dy,dz,c,s,relax):
    # Project the arm onto the local bolt axis, then onto its transverse
    # hexagon. Only the near upper edge and its two endpoints can be closest.
    axis=dx*c+dy*s
    across=np.abs(dy*c-dx*s)
    # The real shaft and the tapered tip are both inside this extrusion.
    axial=(np.maximum(0,np.maximum(axis-40,-55-axis)) if relax else axis-40)
    height=24*COS
    u=np.clip(((across-12)*12-dz*height+height*height)/(24**2),0,1)
    lateral=np.minimum(across,12)+12*u
    return axial**2+(across-lateral)**2+(dz-height*(1-u))**2


def pick_distance(role,x,y,root,relax=False):
    """A selectable point on the real end face. Extrusion is for upper bounds only."""
    dx,dy=np.asarray(x)-root[0],np.asarray(y)-root[1]
    if role=="nut":
        # Every wall top contains its sector of the circle at apothem
        # plus half thickness. Face-normal alignment attains the bound.
        return np.hypot(np.hypot(dx,dy)-(22*COS+3),root[2]-17)
    dz=root[2]-HEAD_Z
    if relax:
        return np.sqrt(np.maximum(_head_sq(dx,dy,dz,COS,-SIN,True),
                                  _head_sq(dx,dy,dz,COS,SIN,True)))
    angles=np.linspace(-pi/6,pi/6,60001)
    dsq=_head_sq(dx[...,None],dy[...,None],dz,np.cos(angles),np.sin(angles),False)
    return np.sqrt(np.max(dsq,axis=-1))+np.hypot(40.,24.)*pi/(6*60000)


def separation_witness(gap):
    # Any yaw of the nut can be reduced modulo 60°. A real upper corner
    # faces the lowest-Y head vertex at yaw +30° (or its mirror).
    vertical=HEAD_Z-17
    height=BOLT_Y+NUT_R+sqrt(gap*gap-vertical**2)
    test=int(np.ceil(height)-1)
    return dict(offset_x_mm=ALIGN_X,test_dy_mm=test,required_dy_mm=test+1,
                head_z_mm=HEAD_Z,nut_z_mm=17,
                distance_mm=float(np.hypot(test-BOLT_Y-NUT_R,vertical)),
                nut_yaw_deg=float(30-np.degrees(np.arctan2(12.1,22*COS+3))))
