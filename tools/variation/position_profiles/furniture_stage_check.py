"""Exercise the final rectangular profile, without issuing robot actions."""
from argparse import ArgumentParser
import csv
from hashlib import sha256
import json
from pathlib import Path

import gymnasium as gym
import numpy as np
import sapien
import torch
from scipy.spatial.transform import Rotation

from . import register
from .furniture import STAGES, check_reserved_station
from .furniture_candidate import ROOT, current, operator_rectangles


def host_hash(path):
    return sha256(path.read_bytes().replace(b"\r\n",b"\n")).hexdigest()


def verify(stage,record,bounds=None):
    if record["stage"]!=stage or record["profile"]!="rectangular":
        raise ValueError("Unexpected profile")
    poses=record["poses_xyz_wxyz"]
    positions=record["layout"]
    if bounds is None:
        bounds=operator_rectangles()
    for role,box in bounds.items():
        if role=="rail" and stage=="FastenScrew":
            if role in positions:
                raise ValueError("The engaged rail cannot be requested separately")
            continue
        x,y,yaw=positions[role]
        if not (box[0]-1e-8<=x*1000<=box[2]+1e-8 and box[1]-1e-8<=y*1000<=box[3]+1e-8
                and abs(yaw)<=30):
            raise ValueError("Invalid stage rectangle or yaw")
        check_reserved_station(role,[x,y],yaw)
    for role in positions.keys() & {"rack","rail","panel"}:
        x,y,yaw=positions[role]
        p=np.array(poses[role])
        angle=Rotation.from_quat(p[[4,5,6,3]]).as_euler("xyz",degrees=True)[2]
        if not np.allclose([x,y,yaw],[p[0],p[1],angle],atol=1e-5,rtol=0):
            raise ValueError(f"Different {role} readback")
    return record


def fixed(stage):
    bounds=operator_rectangles()
    rack,rail=bounds["rack"],bounds["rail"]
    point=dict(rack_xy_m=[rack[2]/1000,rack[3]/1000],rack_yaw_deg=-30)
    if stage!="FastenScrew":
        point.update(rail_xy_m=[rail[2]/1000,rail[1]/1000],rail_yaw_deg=30)
    if stage in ("LayFlatPanel","Long"):
        point.update(panel_slot_along_m=0.,panel_slot_cross_m=0.,panel_slot_lean_deg=0.)
    else:
        point.update(panel_xy_m=[-.13,-.06],panel_yaw_deg=5.)
    return point


def run(stage,backend):
    uid=register("furniture","rectangular",stage)
    with gym.make(uid,num_envs=1,sim_backend=backend,render_backend="none",obs_mode="state",
                  control_mode="pd_joint_pos",reconfiguration_freq=0) as task:
        def reset(seed=None,point=None):
            options={} if point is None else {"profile_layout":{"0":point}}
            _,info=task.reset(seed=seed,options=options)
            row=verify(stage,info["profile_layout"]["0"])
            if row["request"]!=(point or {}) or int(task.unwrapped.elapsed_steps[0])!=0:
                raise ValueError("Changed request or unexpected control")
            return row
        default=reset()
        first=reset(717)
        second=reset()
        if (any(o["mode"]!="random" for o in (default,first,second))
                or first["layout"]==second["layout"] or first!=reset(717)):
            raise ValueError("Unexpected random stream")
        point=fixed(stage)
        explicit=reset(717,point)
        uv={**point,"rack_uv":[0.,0.],"rack_yaw_deg":30.}
        del uv["rack_xy_m"]
        if stage!="FastenScrew":
            uv.update(rail_uv=[0.,1.],rail_yaw_deg=-30.)
            del uv["rail_xy_m"]
        normalized=reset(717,uv)
        if explicit["mode"]!="fixed" or normalized["mode"]!="fixed":
            raise ValueError("Unexpected requested mode")
        x,y=point["rack_xy_m"]
        negative=[{"rack_xy_m":[x,y+.001]},{"rack_yaw_deg":30.1},{"rack_uv":[.5,.5]}]
        if stage!="FastenScrew":
            x,y=point["rail_xy_m"]
            negative.extend([{"rail_xy_m":[x,y-.001]},{"rail_yaw_deg":-30.1}])
        if stage in ("LayFlatPanel","Long"):
            negative.append({"panel_slot_along_m":.013})
        else:
            negative.append({"panel_xy_m":[0.,0.]})
        failures=[]
        for change in negative:
            try:
                task.reset(seed=717,options={"profile_layout":{"0":{**point,**change}}})
            except ValueError as exc:
                failures.append(dict(change=change,message=str(exc)))
            else:
                raise ValueError(f"Unexpected acceptance {change}")
        restored=reset(717,point)
        if restored!=explicit:
            raise ValueError("A rejected request changed the reset")
        cases={}
        if stage=="Long":
            with (ROOT.parent/"operator_points.csv").open(encoding="utf-8",newline="") as src:
                for row in csv.DictReader(src):
                    if row["stage"]==stage and "rectangular" in row["profiles"].split():
                        cases[row["case"]]=reset(int(row["seed"]),json.loads(row["point_json"]))
        return dict(uid=uid,device=str(task.unwrapped.device),default=default,random=[first,second],
                    explicit=explicit,normalized=normalized,rejections=failures,fixed_replayed=True,operator_cases=cases)


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--output",required=True,type=Path)
    parser.add_argument("--backend",choices=("physx_cpu","physx_cuda"),default="physx_cpu")
    args=parser.parse_args()
    location=Path(__file__).parent
    sources={p.name:host_hash(p) for p in (location/n for n in
             ("furniture.py","furniture_candidate.py","furniture_rectangles.json","furniture_stage_check.py","geometry.py","runtime.py"))}
    result=dict(family="furniture",formal=False,backend=args.backend,num_envs=1,controls=0,
                source_lf_sha256=sources,sapien=sapien.__version__,torch=torch.__version__,
                coarse=current()["original"],stage=operator_rectangles(),resets={})
    for stage in STAGES:
        result["resets"][stage]=run(stage,args.backend)
        print(stage,"checked",flush=True)
    args.output.parent.mkdir(exist_ok=True,parents=True)
    args.output.write_bytes((json.dumps(result,indent=2,allow_nan=False)+"\n").encode())


if __name__=="__main__":
    main()
