"""Read back explicit layouts, native buffers and runtime collision geometry.

Short static holding tests are not a task-success certificate.
"""
import argparse
import hashlib
from itertools import product
import json
import os
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from table_xy_common import TASKS,array,configure,physical_state,software,source_manifest
from table_xy_layout import install_layout,remove_layout


def collision_geometry(actor):
    import sapien.physx as physx
    chunks=[];shapes=[];unknown=[]
    for entity in actor._objs:
        component=entity.find_component_by_type(physx.PhysxRigidDynamicComponent)
        if component is None:component=entity.find_component_by_type(physx.PhysxRigidStaticComponent)
        if component is None:continue
        for shape in component.get_collision_shapes():
            name=type(shape).__name__;pose=shape.get_local_pose()
            if hasattr(shape,'get_vertices'):
                points=np.asarray(shape.get_vertices(),dtype=float)*np.asarray(shape.get_scale())
            elif hasattr(shape,'get_half_size'):
                points=np.array(list(product(*[(-v,v) for v in shape.get_half_size()])))
            elif hasattr(shape,'get_radius') and hasattr(shape,'get_half_length'):
                radius=shape.get_radius();half=shape.get_half_length()
                points=np.array(list(product((-(half+radius),half+radius),(-radius,radius),(-radius,radius))))
            else:
                unknown.append({'type':name,'geometry_methods':[n for n in dir(shape) if n.startswith('get_')]});continue
            quat=np.asarray(pose.q);rot=Rotation.from_quat(quat[[1,2,3,0]]).as_matrix()
            points=points@rot.T+np.asarray(pose.p);chunks.append(points)
            shapes.append({'type':name,'local_bounds_m':[points.min(0).tolist(),points.max(0).tolist()]})
    if not chunks:return {'shapes':shapes,'unknown':unknown,'complete':False}
    points=np.vstack(chunks)
    return {'shapes':shapes,'unknown':unknown,'complete':not unknown,
        'local_bounds_m':[points.min(0).tolist(),points.max(0).tolist()]}


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True)
    p.add_argument('--baseline',type=Path,required=True);args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=False);native=configure()
    anchor=json.loads(args.baseline.read_text())['points'][0]['restored_initial']['actors']
    debris=[anchor[f'debris_{i}'][:2] for i in range(1,4)]
    report={'status':'running','backend':'physx_cpu','num_envs':1,'job':os.getenv('SLURM_JOB_ID'),
        'source_sha256':source_manifest(),'software':software(),
        'checker_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'stages':{}}
    def flush():(args.output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    flush();import gymnasium as gym;import torch
    for stage,task in TASKS.items():
        rows=[];report['stages'][stage]=rows
        env=gym.make(task,num_envs=1,sim_backend='physx_cpu',obs_mode='state',render_mode=None,robot_init_qpos_noise=0)
        try:
            e=env.unwrapped;env.reset(seed=7)
            robot=array(e.agent.robot.qpos).copy();table=array(e.table_scene.table.pose.raw_pose).copy()
            native_bin=e._bin_layout_xy.__func__;native_start=e._place_scene_start.__func__
            if not report.get('geometry'):
                report['geometry']={name:collision_geometry(actor) for name,actor in
                    [('pan',e.pan),('bin',e.bin),('debris',e.debris[0]),('table',e.table_scene.table)]}
            for name,pan_xy,bin_xy in [('native_fixed',native.DUSTPAN_POS,native.BIN_POS),
                ('pan_shift',np.array(native.DUSTPAN_POS)+[-.03,0],native.BIN_POS),
                ('bin_shift',native.DUSTPAN_POS,np.array(native.BIN_POS)+[.03,0])]:
                install_layout(env,pan_xy=pan_xy,bin_xy=bin_xy,debris_xy=debris,case_id=name)
                _,info=env.reset(seed=7,options={'reconfigure':True});before=physical_state(e)
                assert np.max(np.abs(np.array(before['actors']['pan'][:2])-pan_xy))<1e-6
                assert np.max(np.abs(np.array(before['actors']['bin'][:2])-bin_xy))<1e-6
                assert np.max(np.abs(array(e.agent.robot.qpos)-robot))<1e-6
                assert np.max(np.abs(array(e.table_scene.table.pose.raw_pose)-table))<1e-6
                for actor in [e.pan,*e.debris]:
                    assert np.linalg.norm(array(actor.pose.q[0])-[1,0,0,0])<1e-6
                rest=array(e.agent.robot.qpos[0]);zero_success=bool(info['success'][0])
                for _ in range(40):_,_,_,_,info=env.step(torch.as_tensor(rest,dtype=torch.float32,device=e.device)[None])
                after=physical_state(e)
                pan_shift=float(np.linalg.norm(np.array(after['actors']['pan'][:2])-np.array(before['actors']['pan'][:2])))
                row={'id':name,'initial':before,'after_40_steps':after,'zero_step_success':zero_success,
                    'pan_xy_drift_m':pan_shift,'robot_table_initial_unchanged':True,
                    'predicates_after_hold':{k:array(v).tolist() for k,v in info.items()
                        if torch.is_tensor(v) and v.numel()<12}}
                assert not zero_success
                assert pan_shift<.005
                if stage=='dump':assert int(info['n_in_pan'][0])==3, 'native pan-local load slipped out'
                rows.append(row);flush();print(stage,name,'initialized/held',flush=True)
            rejected=[]
            for kwargs in ({'pan_xy':[float('nan'),0]}, {'debris_xy':[[0,0],[0,0],[0,0]]}):
                try:install_layout(env,**kwargs)
                except ValueError:rejected.append(True)
                else:raise AssertionError('invalid initialization accepted')
            remove_layout(env)
            assert e._bin_layout_xy.__func__ is native_bin and e._place_scene_start.__func__ is native_start
            report.setdefault('interface_checks',{})[stage]={'invalid_rejected':len(rejected),'native_methods_restored':True}
        finally:env.close()
    report['status']='completed';report['geometry_complete']=all(v['complete'] for v in report['geometry'].values());flush()


if __name__=='__main__':main()
