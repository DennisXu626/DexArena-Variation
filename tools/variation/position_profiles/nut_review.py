"""Small, no-action operator entry regression for the rectangular profile."""
import argparse
import csv
import hashlib
import json
import platform
from contextlib import closing
from importlib.metadata import version
from pathlib import Path

import gymnasium as gym
import numpy as np
from scipy.spatial.transform import Rotation

from . import register
from .nut_bolt import BOLT, NUT, STAGES, axis_inside
from .review import evidence_directory

ROOT = evidence_directory("nut_bolt")
SAMPLE = ROOT / "rectangular/paired/long/rim/cpu/west-01.json"


def inspect(phase, obs):
    actual = {}
    layout = obs["layout"]
    for kind, key, role in (("bolt","bolt_spawn","bolt"),("nut","table_nut","nut"),("axis","upright_bolt","bolt")):
        if key+"_xy_m" not in layout:
            continue
        pose = obs["poses_xyz_wxyz"][role]
        r = Rotation.from_quat(np.roll(pose[3:],-1)).as_matrix()
        v = r[:,2 if kind=="bolt" else 0]
        yaw = float(np.rad2deg(np.arctan2(v[1],v[0])))
        target = layout[("free_nut" if kind=="nut" else key)+"_yaw_deg"]
        np.testing.assert_allclose(pose[:2],layout[key+"_xy_m"],rtol=0,atol=1e-6)
        if abs((yaw-target+180)%360-180)>0.001:
            raise ValueError((phase,kind,yaw,target))
        xy = np.asarray(layout[key+"_xy_m"])
        if kind=="axis":
            if not axis_inside(xy,target):raise ValueError("Axis outside native disc")
        else:
            low,high=BOLT if kind=="bolt" else NUT
            if np.any(xy<low-1e-9) or np.any(xy>high+1e-9):raise ValueError("Outside review range")
        actual[kind]=dict(xy_m=pose[:2],yaw_deg=yaw)
    required={"PickBolt":{"bolt","nut"},"Long":{"bolt","nut"},"SeatNut":{"nut","axis"},"TurnNut":{"axis"}}
    if set(actual)!=required[phase]:raise ValueError("Missing body")
    return actual


def examples(stage):
    with (ROOT/"operator_points.csv").open(encoding="utf-8-sig",newline="")as stream:
        for row in csv.DictReader(stream):
            if row["stage"]==stage:
                yield row["case"],int(row["seed"]),json.loads(row["point_json"])
    for i,angle in enumerate((-30.,30.)):
        if stage in ("PickBolt","Long"):
            x=dict(bolt_xy_m=BOLT[i].tolist(),bolt_yaw_deg=angle,nut_xy_m=NUT[1-i].tolist(),nut_yaw_deg=-angle)
        else:
            x=dict(axis_xy_m=[-.12,0.],axis_yaw_deg=angle,donor_index=0)
            if stage=="SeatNut":x.update(nut_xy_m=NUT[i].tolist(),nut_yaw_deg=angle)
        yield "corner"+str(i),717,x


def run(backend):
    result=dict(backend=backend,system=platform.platform(),seed=717,scenes=1,actions=0,
                sdk={k:version(k) for k in ('torch','sapien','gymnasium','mani_skill')},
                config_sha256=hashlib.sha256(Path(__file__).with_name("nut_review_bounds.json").read_bytes()).hexdigest(),
                stages={})
    for phase in STAGES:
        uid=register("nut_bolt","rectangular",phase)
        rows=[]
        with closing(gym.make(uid,num_envs=1,sim_backend=backend,render_backend="none",render_mode=None,
                obs_mode="state",control_mode="pd_joint_pos",reconfiguration_freq=0))as env:
            if env.unwrapped.backend.sim_backend!=backend:raise RuntimeError("Different physical backend")
            accepted=[("default",None,None),("seeded",717,None),("next",None,None),("repeat",717,None),*examples(phase)]
            for name,seed,point in accepted:
                _,info=env.reset(seed=seed,options={} if point is None else {"profile_layout":{"0":point}})
                rec=info["profile_layout"]["0"]
                if rec["request"]!=(point or {}):raise ValueError("Request mismatch")
                rows.append(dict(name=name,seed=seed,actual=inspect(phase,rec),record=rec))
            if rows[1]["actual"]!=rows[3]["actual"]or rows[1]["actual"]==rows[2]["actual"]:
                raise ValueError("Seed stream mismatch")
            p=accepted[-1][-1]
            invalid=[]
            if phase=="Long":
                # The archived camera trial starts at Y = 21.36 mm, inside the excluded band.
                invalid.append(json.loads(SAMPLE.read_bytes())["request"])
            for key,val in p.items():
                if key.endswith("yaw_deg"):
                    invalid.append(dict(p,**{key:181. if key=="axis_yaw_deg" else 30.01}))
                if key.endswith("xy_m"):
                    bounds={"bolt_xy_m":BOLT,"nut_xy_m":NUT}.get(key)
                    if bounds is None:
                        invalid.append(dict(p,axis_xy_m=[-.021,0.]))
                    else:
                        for j in range(2):
                            for end in range(2):
                                xy=list(val)
                                xy[j]=float(bounds[end,j]+(.001 if end else -.001))
                                invalid.append(dict(p,**{key:xy}))
            failures=[]
            for bad in invalid:
                try:env.reset(seed=717,options={"profile_layout":{"0":bad}})
                except ValueError as exc:failures.append(dict(point=bad,reason=str(exc)))
                else:raise ValueError(("Out of range request accepted",bad))
            _,done=env.reset(seed=717)
            if inspect(phase,done["profile_layout"]["0"])!=rows[1]["actual"]:
                raise ValueError("Seed failed after rejection")
            result['stages'][phase]=dict(uid=uid,accepted=rows,rejected=failures,recovery=True)
            print(phase,len(rows),len(failures),flush=True)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--backend',default="physx_cpu",choices=("physx_cpu","physx_cuda"))
    args=p.parse_args()
    data=run(args.backend)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open("x",encoding="utf-8",newline="\n")as out:
        json.dump(data,out,indent=2,allow_nan=False)
