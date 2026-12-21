"""Check each real flat-board placement against the other furniture stations."""
from functools import lru_cache
from itertools import product
import json
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation
from tools.variation.rectangular_audit import GAP_MM
from .furniture_distance import Shape, classify, pair_distance
from .furniture_joint_checks import image_points, polygon_gap
from .geometry import UnavailableLayout

ROOT=Path(__file__).resolve().parents[3]/'docs/variation/position_profiles/furniture/rectangular'


@lru_cache(maxsize=1)
def calibration():
    shapes=json.loads((ROOT/'slot-collision-shapes.json').read_bytes());rails=json.loads((ROOT/'rail-collision-shapes.json').read_bytes())
    raw=dict(rack=shapes['rack'],panel=shapes['panel'],cross=rails['InsertRail']['shapes'],wing=rails['FastenScrew']['shapes'])
    result={}
    for name,r in raw.items():
        result[name]=[]
        for s in r:
            mat=np.eye(4);mat[:3,3]=np.asarray(s['xyz_mm'])/1000;mat[:3,:3]=s['rotation']
            result[name].append(Shape(mat,s['kind'],np.asarray(s['extent_mm'])/1000))
    return result,json.loads((ROOT/'calibration.json').read_bytes())['arm']


def transform(xyz,yaw):
    m=np.eye(4);m[:3,:3]=Rotation.from_euler('z',yaw,degrees=True).as_matrix();m[:3,3]=xyz
    return m


def at(raw,frame):
    return [Shape(frame@s.pose,s.kind,s.extent) for s in raw]


def silhouette(s,n):
    if s.kind=='mesh':v=s.extent
    elif s.kind=='box':v=np.asarray(list(product((-1,1),repeat=3)))*s.extent
    else:
        h,r=s.extent;a=2*np.pi*np.arange(n)/n;r=r/np.cos(np.pi/n)
        v=np.vstack([np.column_stack((np.full(n,x),r*np.cos(a),r*np.sin(a))) for x in (-h,h)])
    return image_points(1000*(v@s.pose[:3,:3].T+s.pose[:3,3]))[0]


def verify_pair(a,b,name):
    gap=pair_distance(a,b)
    if classify(gap)!='clear':
        raise UnavailableLayout(f'{name} clearance interval {np.asarray(gap)*1000} mm; requires {GAP_MM:g} mm', 'clearance:'+name)
    for n in (64,512):
        pa=[silhouette(s,n) for s in a];pb=[silhouette(s,n) for s in b]
        if all(polygon_gap(i,j)>1e-8 for i,j in product(pa,pb)):
            return
    raise UnavailableLayout(f'{name} has no certified positive coarse-camera silhouette gap', 'visibility:'+name)


def verify_panel(stage,layout,board):
    parts,arms=calibration();x,y,yaw=board;panel_frame=transform((x,y,.009),yaw)
    rx,ry,ra=layout['rack'];rack=at(parts['rack'],transform((rx,ry,0),ra));panel=at(parts['panel'],panel_frame)
    if stage=='InsertRail':
        sx,sy,sa=layout['rail'];rail=at(parts['cross'],transform((sx,sy,.006),sa))
        verify_pair(panel,rail,'panel/loose rail');verify_pair(rack,panel,'rack/panel')
    else:
        rail=at(parts['wing'],panel_frame@transform((.025,0,.007),0))
        verify_pair(rack,panel+rail,'rack/seated assembly')
    right=np.array(arms['right']['root_m']);radius=arms['right']['radius_m']
    for point in ((-.190,0,.001),(.170,0,.001),(-.085,0,.0395)):
        target=panel_frame[:3,:3]@point+panel_frame[:3,3]
        if np.linalg.norm(target-right)>radius:
            raise UnavailableLayout('Actual slot or wing target exceeds right-arm static reach','reach:receiving-target')
