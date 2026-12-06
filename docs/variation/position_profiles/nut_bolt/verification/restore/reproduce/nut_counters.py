"""Measure native stages from a pinned application checkout with an external, read-only probe."""
from contextlib import closing
from hashlib import sha256
from importlib import import_module
import inspect
import json
from pathlib import Path
import subprocess, sys

import gymnasium as gym
from tools.variation.position_profiles.compare_steps import sample

family=sys.argv[1]
names={'furniture': ('furniture_assembly','FurnitureAssembly', [('lay_flat_panel','LayFlatPanel'),('insert_rail','InsertRail'),('fasten_screw','FastenScrew')]),
       'office': ('office_desk','OfficeDesk',[('open_laptop','OpenLaptop'),('type_keys','TypeKeys'),('click_mouse','ClickMouse')]),
       'pipette':('pipette_transfer','PipetteTransfer',[('aspirate_liquid','AspirateLiquid'),('dispense_liquid','DispenseLiquid')]),
       'nut_bolt':('nut_bolt','NutBolt',[('pick_bolt','PickBolt'),('seat_nut','SeatNut'),('turn_nut','TurnNut')])}
package, prefix, stages = names[family]
rows=[]
for suffix, stage in stages:
    mod=import_module(f'tasks.{package}.{package}_{suffix}')
    assert Path(mod.__file__).resolve().is_relative_to(Path.cwd())
    uid=prefix+stage+'-Sharpa-v1'
    with closing(gym.make(uid,sim_backend='physx_cpu',num_envs=1,render_backend='none',
                          obs_mode='state_dict',control_mode='pd_joint_pos',reconfiguration_freq=0)) as env:
        b=env.unwrapped
        for seed in (0,5,17):
            obs,info=env.reset(seed=seed)
            row=dict(stage=stage,profile='native',uid=uid,seed=seed)
            rows.append(dict(**row,moment="reset",state=b.get_state_dict()["screwing_task_state"].tolist()))
            arm=b.agent
            hold=arm.controller.from_action_dict({k:arm.robot.qpos[:,c.active_joint_indices].clone() for k,c in arm.controller.controllers.items()})
            obs,r,t,u,info=env.step(hold)
            rows.append(dict(**row,moment="hold",state=b.get_state_dict()["screwing_task_state"].tolist()))
source=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
Path(sys.argv[2]).write_text(json.dumps(dict(source=source,family=family,rows=rows),separators=(',',':'))+'\n')
print(family,len(rows),'native snapshots',sum(len(r['state'][0]) for r in rows),'channel digests')
