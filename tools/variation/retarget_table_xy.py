"""Retarget recorded arm poses to explicit Table XY layouts and run real actions.

No mid-episode object relocation. Same task, physics, robot and success rules.
Only finite successful rollouts may support later region fitting.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import pickle
import time
import numpy as np
from scipy.spatial.transform import Rotation
from table_xy_common import (TASKS,array,configure,demos,physical_state,software,source_manifest,tool_manifest)
from table_xy_kinematics import chain,forward,solve
from table_xy_layout import install_layout
from inspect_table_xy_transport import transport_events


def actor_path(raw, name):
    return np.array([np.asarray(frame['actors'][name]).reshape(-1,13)[0,:7] for frame in raw])


def joint_path(raw, dof):
    return np.array([next(np.asarray(value).reshape(-1,13+2*dof)[0,13:13+dof]
        for value in frame['articulations'].values()
        if not isinstance(value,dict) and np.asarray(value).shape[-1]==13+2*dof) for frame in raw])


def pick_phases(paths):
    events,independent=transport_events(paths)
    if not independent:
        raise ValueError('reference transports multiple debris together; choose a separate-transport demonstration')
    for i,event in enumerate(events):
        event['lift']=event['depart']
        event['start'] = 0 if i==0 else events[i-1]['drop']
    return events


def main():
    p=argparse.ArgumentParser();p.add_argument('--stage',choices=('pick','dump'),required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--plan',type=Path,required=True)
    p.add_argument('--demo-index',type=int,default=0);p.add_argument('--demo-source')
    p.add_argument('--tail-hold',type=int,default=20);p.add_argument('--repeat',type=int,default=1)
    p.add_argument('--object-progress',action='store_true')
    p.add_argument('--rigid-dump-frame',action='store_true')
    p.add_argument('--pour-boost-deg',type=float,default=0.)
    p.add_argument('--pour-dwell',type=int,default=0)
    p.add_argument('--pour-progress',action='store_true')
    p.add_argument('--pour-outlet-clearance',type=float)
    p.add_argument('--cube-yaw-correction',action='store_true')
    p.add_argument('--cube-quarter-turn',action='store_true')
    args=p.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    native=configure(); candidates=demos(args.stage)
    if args.demo_source:
        folder,meta=next(item for item in candidates if item[0].name==args.demo_source)
    elif args.stage=='pick':
        selected=None
        for item in candidates[args.demo_index:]:
            candidate_raw=pickle.loads((item[0]/'raw_states.pkl').read_bytes())
            candidate_paths=[actor_path(candidate_raw,f'debris_{i}') for i in range(3)]
            if transport_events(candidate_paths)[1]:selected=item;break
        if selected is None:raise ValueError('no separate-transport reference available')
        folder,meta=selected
    else:folder,meta=candidates[args.demo_index]
    pick_folder,pick_meta=demos('pick')[0]
    pick_raw=pickle.loads((pick_folder/'raw_states.pkl').read_bytes())
    anchor_debris=[np.asarray(pick_raw[0]['actors'][f'debris_{i}']).reshape(-1,13)[0,:2].tolist() for i in range(3)]
    raw=pickle.loads((folder/'raw_states.pkl').read_bytes())
    actions=np.load(folder/'episode.npz')['actions']
    pan_path=actor_path(raw,'dustpan'); debris_paths=[actor_path(raw,f'debris_{i}') for i in range(3)]
    qpath=joint_path(raw,actions.shape[-1]); phases=pick_phases(debris_paths) if args.stage=='pick' else []
    plan=json.loads(args.plan.read_text()); points=[v for v in plan['points'] if args.stage in v['stages']]
    report={'status':'running','stage':args.stage,'backend':'physx_cpu','num_envs':1,
        'job':os.getenv('SLURM_JOB_ID'),'software':software(),'source_sha256':source_manifest(),
        'tool_sha256':tool_manifest(),
        'checker_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'plan_sha256':hashlib.sha256(args.plan.read_bytes()).hexdigest(),
        'source':str(folder),'recorded_meta':meta,'points':[],
        'fresh_scene_per_point':True,'object_progress':args.object_progress,
        'rigid_dump_frame':args.rigid_dump_frame,'pick_phases':phases,
        'pour_boost_deg':args.pour_boost_deg,'pour_dwell_steps':args.pour_dwell,
        'pour_progress_endpoint':args.pour_progress,
        'pour_outlet_clearance_m':args.pour_outlet_clearance,
        'cube_yaw_correction':args.cube_yaw_correction,
        'cube_quarter_turn':args.cube_quarter_turn,
        'anchor_debris_xy_m':anchor_debris,'tail_hold':args.tail_hold,'action_repeat':args.repeat,
        'limitations':['One migrated action per tested layout; no continuum or robustness guarantee',
                      'IK is not a collision certificate; actual task and final physical state are recorded']}
    def flush(): (args.output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    flush();import gymnasium as gym;import torch
    source_env=gym.make(TASKS[args.stage],num_envs=1,sim_backend='physx_cpu',obs_mode='state',
        render_mode=None,robot_init_qpos_noise=0,control_mode=meta['control_mode'])
    try:
        source_env.reset(seed=meta.get('episode_seed',7))
        source_bin=array(source_env.unwrapped.bin.pose.p[0])[:2].copy()
        source_rim_z=float(array(source_env.unwrapped.bin.pose.p[0])[2]+source_env.unwrapped.bin_ext[2]-source_env.unwrapped.bin_lift)
    finally:source_env.close()
    for point in points:
        row={'id':point['id'],'object':point.get('object'),'offset_cm':point.get('offset_cm',[0,0]),
            'status':'pending','task_success':False,'long_validate':point.get('long_validate',True)}
        report['points'].append(row);flush();env=None
        try:
            env=gym.make(TASKS[args.stage],num_envs=1,sim_backend='physx_cpu',obs_mode='state',
                render_mode=None,robot_init_qpos_noise=0,control_mode=meta['control_mode'])
            e=env.unwrapped
            pan=np.array(native.DUSTPAN_POS,dtype=float);bin_xy=np.array(native.BIN_POS,dtype=float)
            debris=np.array(anchor_debris)
            name=point.get('object');delta=np.array(point.get('offset_cm',[0,0]))/100
            if name=='pan':pan+=delta
            elif name=='bin':bin_xy+=delta
            elif name and name.startswith('debris_'):debris[int(name.split('_')[1])-1]+=delta
            override=point.get('layout',{})
            pan=np.array(override.get('pan_xy',pan));bin_xy=np.array(override.get('bin_xy',bin_xy))
            debris=np.array(override.get('debris_xy',debris))
            requested=install_layout(env,pan_xy=pan,bin_xy=bin_xy,debris_xy=debris,case_id=point['id'])
            env.reset(seed=7,options={'reconfigure':True})
            c=chain(e);initial=physical_state(e)
            row.update(status='generating',requested=requested,initial=initial,
                robot_reference_initial_maxdiff=float(np.max(np.abs(qpath[0]-array(e.agent.robot.qpos[0])))))
            flush()
            new_actions=actions.copy();errors=[];previous=None;last_ref=None
            source_pan=pan_path[0,:3].copy();target_pan=np.array(initial['actors']['pan'][:3]);target_pan[2]=source_pan[2]
            # Static bin is absent from raw dynamic states: seeded reset is the
            # calibrated source for its historical world location.
            row['source_bin_xy_m']=source_bin.tolist();row['source_pan_pose']=pan_path[0].tolist()
            yaw=Rotation.from_quat(pan_path[0,[4,5,6,3]]).as_euler('xyz')[2]
            turn=Rotation.from_euler('z',-yaw)
            source_tilts=np.arccos(np.clip(1-2*(pan_path[:,4]**2+pan_path[:,5]**2),-1,1))
            peak_frame=int(np.argmax(source_tilts))
            row['recorded_global_peak_tilt_deg']=float(np.rad2deg(source_tilts.max()))
            if args.stage=='dump':
                elevated=np.flatnonzero((pan_path[:,2]>source_rim_z+.025)&
                    (np.linalg.norm(pan_path[:,:2]-source_bin,axis=1)<.25))
                if not len(elevated):raise ValueError('reference contains no elevated pour near the bin')
                peak_frame=int(elevated[np.argmax(source_tilts[elevated])])
            peak=max(0,peak_frame-1)
            row['recorded_peak_tilt_deg']=float(np.rad2deg(source_tilts[peak_frame]))
            row['recorded_pour_peak_step']=peak_frame
            for t,command in enumerate(actions):
                ref=qpath[min(t+1,len(qpath)-1),c['ids']].astype(float)
                pts=forward(c,ref)[0]
                if args.stage=='dump':
                    tracked=pan_path[min(t+1,len(pan_path)-1),:2] if args.object_progress else pts[0,:2]
                    endpoint=pan_path[min(peak+1,len(pan_path)-1),:2] if args.pour_progress else source_bin
                    v=endpoint-source_pan[:2]
                    weight=float(np.clip(np.dot(tracked-source_pan[:2],v)/np.dot(v,v),0,1))
                    weight=weight*weight*(3-2*weight)
                    at_pan=turn.apply(pts-source_pan)+target_pan
                    # Rotate the grasp about the pan at the source and blend
                    # to the translated bin without rotating the bin target.
                    if args.rigid_dump_frame:
                        reference_bin=np.r_[source_bin,source_pan[2]]
                        target_bin=np.r_[bin_xy,source_pan[2]]
                        at_bin=turn.apply(pts-reference_bin)+target_bin
                    else:at_bin=pts+np.r_[bin_xy-source_bin,0]
                    goal=(1-weight)*at_pan+weight*at_bin
                    if args.pour_boost_deg:
                        f=float(np.clip(1-abs(t-peak)/25,0,1));f=f*f*(3-2*f)
                        pp=pan_path[min(t+1,len(pan_path)-1),:3]
                        pan_rotation=turn*Rotation.from_quat(pan_path[min(t+1,len(pan_path)-1),[4,5,6,3]])
                        mapped=(1-weight)*(turn.apply(pp-source_pan)+target_pan)
                        mapped+=weight*(turn.apply(pp-np.r_[source_bin,source_pan[2]])+np.r_[bin_xy,source_pan[2]])
                        pivot=mapped+pan_rotation.apply([.11,0,0])
                        if args.pour_outlet_clearance is not None:
                            rim=float(array(e.bin.pose.p[0])[2]+e.bin_ext[2]-e.bin_lift)
                            move=(np.r_[bin_xy,rim+args.pour_outlet_clearance]-pivot)*f
                            goal+=move;pivot+=move
                        axis=pan_rotation.apply([0,1,0])
                        goal=Rotation.from_rotvec(axis*np.deg2rad(args.pour_boost_deg*f)).apply(goal-pivot)+pivot
                else:
                    event=next((v for v in reversed(phases) if t>=v['start']),phases[0])
                    i=event['index'];source=debris_paths[i][0,:3].copy()
                    dest=np.median(debris_paths[i][-15:,:3],axis=0)
                    if args.object_progress and t>=event['lift']:
                        tracked=debris_paths[i][min(t+1,len(raw)-1),:2]
                        start_xy=debris_paths[i][event['lift'],:2];end_xy=dest[:2]
                    elif args.object_progress:
                        start_xy=forward(c,qpath[event['lift'],c['ids']])[0][0,:2]
                        end_xy=forward(c,qpath[event['drop'],c['ids']])[0][0,:2]
                        tracked=pts[0,:2]
                    else:
                        tracked=pts[0,:2];start_xy=source[:2];end_xy=dest[:2]
                    v=end_xy-start_xy
                    weight=float(np.clip(np.dot(tracked-start_xy,v)/np.dot(v,v),0,1))
                    weight=weight*weight*(3-2*weight)
                    cube_yaw=Rotation.from_quat(debris_paths[i][0,[4,5,6,3]]).as_euler('xyz')[2]
                    angle=-cube_yaw if args.cube_yaw_correction else 0.
                    if args.cube_quarter_turn:
                        angle=((-cube_yaw+np.pi/4)%(np.pi/2))-np.pi/4
                    cube_turn=Rotation.from_euler('z',angle)
                    target_cube=np.r_[debris[i],source[2]]
                    at_cube=cube_turn.apply(pts[0]-source)+target_cube
                    at_pan=turn.apply(pts[0]-source_pan)+target_pan
                    rotation_delta=np.arctan2(np.sin(-yaw-angle),np.cos(-yaw-angle))
                    mixed=Rotation.from_euler('z',angle+weight*rotation_delta)
                    goal=mixed.apply(pts-pts[0])+(1-weight)*at_cube+weight*at_pan
                ramp=min(1.,(t+1)/15);goal=pts+(goal-pts)*ramp
                start=ref if previous is None else previous+ref-last_ref
                q,error=solve(c,goal,start);errors.append(error)
                new_actions[t,:7]=np.clip(q+command[:7]-ref,*c['limits'].T)
                previous=q;last_ref=ref
            if args.stage=='dump' and args.pour_dwell:
                new_actions=np.concatenate([new_actions[:peak+1],np.repeat(new_actions[peak:peak+1],args.pour_dwell,axis=0),new_actions[peak+1:]])
            new_actions=np.repeat(new_actions,args.repeat,axis=0)
            if args.tail_hold:new_actions=np.concatenate([new_actions,np.repeat(new_actions[-1:],args.tail_hold,axis=0)])
            row.update(status='rolling_out',max_pose_error_m=max(errors),
                action_sha256=hashlib.sha256(new_actions.tobytes()).hexdigest());flush()
            ever=False;first=None;start=time.monotonic();trace=[]
            for t,action in enumerate(new_actions):
                _,_,_,_,info=env.step(torch.as_tensor(action,dtype=torch.float32,device=e.device)[None])
                success=bool(info['success'][0]);ever|=success
                trace.append({'step':t+1,'pan':array(e.pan.pose.raw_pose[0]).tolist(),
                    'debris':[array(actor.pose.p[0]).tolist() for actor in e.debris],
                    'n_in_pan':float(info['n_in_pan'][0]),'n_in_bin':float(info['n_in_bin'][0]),
                    'success':success})
                if success and first is None:first=t+1
                if t%100==0:row.update(progress=t+1,ever_success=ever);flush()
            row.update(status='completed',task_success=ever,final_success=success,
                first_success_step=first,steps=len(new_actions),seconds=time.monotonic()-start,
                final_state=physical_state(e),final_predicates={k:array(v).tolist()
                    for k,v in info.items() if torch.is_tensor(v) and v.numel()<12})
            np.savez_compressed(args.output/(point['id']+'.npz'),actions=new_actions)
            (args.output/(point['id']+'_trace.json')).write_text(json.dumps(trace)+'\n')
            print(point['id'],ever,row['max_pose_error_m'],flush=True)
        except Exception as exc:
            row.update(status='failed',error=repr(exc));print(point['id'],repr(exc),flush=True)
        finally:
            if env is not None:env.close()
            flush()
    report['status']='completed';flush()


if __name__=='__main__':main()
