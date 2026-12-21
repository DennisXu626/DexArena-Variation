"""Exact rack-local cross/lean coupling from the five native PhysX rack shapes."""
from functools import lru_cache
from itertools import product
import json
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull

from .geometry import UnavailableLayout

SOURCE = Path(__file__).resolve().parents[3] / 'docs/variation/position_profiles/furniture/rectangular/slot-collision-shapes.json'


def yz_polygon(shape):
    extent=np.array(shape['extent_mm'])
    if shape['kind']=='box':
        vertices=np.array(list(product((-1.,1.),repeat=3)))*extent
    elif shape['kind']=='mesh':
        vertices=extent
    else:
        raise ValueError('Unexpected rack or panel collision primitive')
    xyz=vertices@np.array(shape['rotation']).T+shape['xyz_mm']
    yz=np.unique(xyz[:,1:],axis=0)
    return yz[ConvexHull(yz).vertices]


@lru_cache(maxsize=1)
def section():
    record=json.loads(SOURCE.read_bytes())
    rack=[(float(s['xyz_mm'][1]),yz_polygon(s)) for s in record['rack']]
    panel=[yz_polygon(s) for s in record['panel']]
    return rack,panel,record['rack_slot_z_mm']


def interval_in_contact(moving,stationary):
    """Closed interval of horizontal shifts having nonempty convex intersection."""
    w=np.vstack([np.roll(v,-1,axis=0)-v for v in (moving,stationary)])
    normals=np.column_stack((-w[:,1],w[:,0]));normals/=np.linalg.norm(normals,axis=1)[:,None]
    a=moving@normals.T;b=stationary@normals.T
    left=b.min(0)-a.max(0);right=b.max(0)-a.min(0);ny=normals[:,0]
    vertical=np.abs(ny)<1e-10
    if np.any((left[vertical]>0)|(right[vertical]<0)):
        return None
    small=left[~vertical]/ny[~vertical];big=right[~vertical]/ny[~vertical]
    lo=np.minimum(small,big).max();hi=np.maximum(small,big).min()
    return (float(lo),float(hi)) if lo<=hi else None


@lru_cache(maxsize=2048)
def cross_range_mm(lean_deg):
    rack,panel,height=section();theta=np.deg2rad(90+lean_deg)
    rot=np.array([[np.cos(theta),np.sin(theta)],[-np.sin(theta),np.cos(theta)]])
    low,high=-1.,1.
    for src in panel:
        posed=src@rot+[0.,height]
        for wall_y,box in rack:
            contact=interval_in_contact(posed,box)
            if contact is None:continue
            if wall_y<0:low=max(low,contact[1])
            elif wall_y>0:high=min(high,contact[0])
            elif contact[0]<1 and contact[1]>-1:
                raise UnavailableLayout('Native slot floor intersects the panel')
    return float(low),float(high)


def slot_pose(draw,parameters):
    along,cross,lean=parameters
    # Supplying just the table layout historically selects the nominal slot.
    if draw.request and not any(k in draw.request for k in parameters):
        return [0.,0.,0.]
    dx=draw.parameter(along,-parameters[along],parameters[along]);limit=parameters[lean]
    if cross in draw.request:
        dy=draw.parameter(cross,-parameters[cross],parameters[cross])*1000
        if lean in draw.request:
            tilt=draw.parameter(lean,-limit,limit)
        else:
            # With a fixed horizontal shift, zero tilt is always legal. All rack
            # contacts sit below the panel centre; either limiting side moves
            # monotonically with the corresponding sign of tilt in this range.
            ends=[]
            for sign in (-1,1):
                lo,hi=0.,limit
                for _ in range(22):
                    mid=(lo+hi)/2;start,end=cross_range_mm(sign*mid)
                    if start<=dy<=end:lo=mid
                    else:hi=mid
                ends.append(sign*lo)
            tilt=draw.parameter(lean,*ends)
        start,end=cross_range_mm(tilt)
        if not start-1e-9<=dy<=end+1e-9:
            overlap=max(start-dy,dy-end)
            raise UnavailableLayout(f'Slot cross {dy:.6f} mm at {tilt:.6f}° overlaps native collision geometry by '
                                    f'{overlap:.6f} mm along rack Y; valid [{start:.6f}, {end:.6f}] mm', 'slot:penetration')
    else:
        tilt=draw.parameter(lean,-limit,limit)
        start,end=cross_range_mm(tilt)
        dy=draw.parameter(cross,start/1000,end/1000)*1000
    return [dx,dy/1000,tilt]
