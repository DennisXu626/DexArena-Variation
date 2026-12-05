"""Compose independently retargeted single-cube pickups from a successful primitive.

The shortest recording carries two cubes together; its LAST transport is a
single-cube pickup. Reuse that verified grasp for each actual cube, with three
separated deposit slots. Objects are observed between actions, never relocated.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import pickle
import time
import numpy as np
from scipy.spatial.transform import Rotation,Slerp
from table_xy_common import TASKS,array,configure,demos,physical_state,software,source_manifest,tool_manifest
from table_xy_kinematics import chain,forward,solve
from table_xy_layout import install_layout
from retarget_table_xy import actor_path,joint_path
from inspect_table_xy_transport import transport_events


def main():
    p=argparse.ArgumentParser();p.add_argument('--plan',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--repeat',type=int,default=1)
    p.add_argument('--tracking-scale',type=float,default=1.)
    p.add_argument('--banks',type=Path,nargs=3,required=True)
    p.add_argument('--deposit-lift',type=float,default=.03)
    p.add_argument('--order',default='0,1,2')
    p.add_argument('--floor-slot-first',action='store_true')
    args=p.parse_args();order=[int(v) for v in args.order.split(',')]
    if sorted(order)!=[0,1,2]:raise ValueError('order must be a permutation of 0,1,2')
    args.output.mkdir(parents=True,exist_ok=False);native=configure()
    folder,meta=demos('pick')[0];raw=pickle.loads((folder/'raw_states.pkl').read_bytes())
    actions=np.load(folder/'episode.npz')['actions'];qpath=joint_path(raw,actions.shape[-1])
    cube_paths=[actor_path(raw,f'debris_{i}') for i in range(3)];pan_path=actor_path(raw,'dustpan')
    events,_=transport_events(cube_paths);event=events[-1]
    if any(other['drop']>=event['depart'] for other in events[:-1]):raise ValueError('last reference transport is not independent')
    index=event['index'];start=max(max(v['drop'] for v in events[:-1])+15,event['depart']-50)
    source_cube=cube_paths[index][0,:3];source_pan=pan_path[0,:3]
    source_cube_rotation=Rotation.from_quat(cube_paths[index][0,[4,5,6,3]])
    source_pan_rotation=Rotation.from_quat(pan_path[0,[4,5,6,3]])
    source_final=np.median(cube_paths[index][-15:,:3],axis=0)
    anchor=[path[0,:2].tolist() for path in cube_paths]
    banks=[json.loads((root/'report.json').read_text()) for root in args.banks]
    for bank in banks:
        if bank['status']!='completed':raise ValueError('bank incomplete')
    report={'status':'running','stage':'pick','backend':'physx_cpu','num_envs':1,
        'job':os.getenv('SLURM_JOB_ID'),'software':software(),'source_sha256':source_manifest(),
        'tool_sha256':tool_manifest(),'checker_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'source':str(folder),'recorded_meta':meta,'primitive':{'cube_index':index,'start_frame':start,'event':event},
        'plan_sha256':hashlib.sha256(args.plan.read_bytes()).hexdigest(),'fresh_scene_per_point':True,
        'strategy':'compose measured successful per-object transports; observe actors between stages, no state restore',
        'banks':{str(root):hashlib.sha256((root/'report.json').read_bytes()).hexdigest() for root in args.banks},
        'order':order,'repeat':args.repeat,'tracking_scale':args.tracking_scale,'max_observed_rounds':2,'control_step_budget':800,'points':[]}
    def flush():(args.output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    flush();import gymnasium as gym;import torch
    for point in json.loads(args.plan.read_text())['points']:
        if 'pick' not in point['stages']:continue
        row={'id':point['id'],'object':point.get('object'),'offset_cm':point.get('offset_cm',[0,0]),
             'status':'pending','task_success':False,'primitives':[]}
        report['points'].append(row);flush();env=None
        try:
            pan=np.array(native.DUSTPAN_POS,dtype=float);bin_xy=np.array(native.BIN_POS,dtype=float);debris=np.array(anchor)
            name=point.get('object');delta=np.array(point.get('offset_cm',[0,0]))/100
            if name=='pan':pan+=delta
            elif name=='bin':bin_xy+=delta
            elif name and name.startswith('debris_'):debris[int(name.split('_')[1])-1]+=delta
            overrides=point.get('layout',{})
            pan=np.array(overrides.get('pan_xy',pan));bin_xy=np.array(overrides.get('bin_xy',bin_xy))
            debris=np.array(overrides.get('debris_xy',debris))
            env=gym.make(TASKS['pick'],num_envs=1,sim_backend='physx_cpu',obs_mode='state',render_mode=None,
                robot_init_qpos_noise=0,control_mode=meta['control_mode'])
            request=install_layout(env,pan_xy=pan,bin_xy=bin_xy,debris_xy=debris,case_id=point['id'])
            env.reset(seed=7,options={'reconfigure':True});e=env.unwrapped
            row.update(status='composing',requested=request,initial=physical_state(e));flush()
            all_actions=[];trace=[];ever=False;started=time.monotonic();errors=[]
            def act(action):
                nonlocal ever
                _,_,_,_,info=env.step(torch.as_tensor(action,dtype=torch.float32,device=e.device)[None])
                ever|=bool(info['success'][0]);all_actions.append(np.array(action,dtype=np.float32))
                trace.append({'step':len(all_actions),'pan':array(e.pan.pose.raw_pose[0]).tolist(),
                    'debris':[array(actor.pose.p[0]).tolist() for actor in e.debris],
                    'palm':array(e.agent.palm_link.pose.raw_pose[0]).tolist(),
                    'n_in_pan':float(info['n_in_pan'][0]),'n_in_bin':float(info['n_in_bin'][0]),'success':bool(info['success'][0])})
                return info
            info=None
            for _ in range(15):info=act(array(e.agent.robot.qpos[0]).copy())
            for step_index in range(6):
                i=order[step_index%3]
                observed=physical_state(e);pan_pose=np.array(observed['actors']['pan']);cube=np.array(observed['actors'][f'debris_{i+1}'])
                pan_rot=Rotation.from_quat(pan_pose[[4,5,6,3]])
                local=pan_rot.inv().apply(cube[:3]-pan_pose[:3])
                if np.all(local>e._pan_lo) and np.all(local<e._pan_hi) and local[2]<e._pan_lo[2]+e.PAN_FLOOR_BAND:
                    row['primitives'].append({'index':i,'skipped':'already physically in pan'});continue
                candidates=[v for v in banks[i]['points'] if v.get('task_success') and v.get('final_success')
                    and np.max(np.abs(np.array(v['requested']['debris_xy'][i])-debris[i]))<1e-6]
                if not candidates:raise ValueError('no measured successful action at requested cube XY')
                selected=candidates[0];bank_root=args.banks[i]
                actions=np.load(bank_root/(selected['id']+'.npz'))['actions']
                measured=json.loads((bank_root/(selected['id']+'_trace.json')).read_text())
                initial=selected['initial']['actors']
                cube_paths=[np.vstack([initial[f'debris_{j+1}'][:3],
                    np.array([v['debris'][j] for v in measured])]) for j in range(3)]
                pan_path=np.vstack([initial['pan'],np.array([v['pan'] for v in measured])])
                qpath=np.vstack([selected['initial']['robot_qpos'],np.array([v['robot_qpos'] for v in measured])]);raw=range(len(qpath))
                events,_=transport_events(cube_paths);event=next(v for v in events if v['index']==i)
                if event['depart'] is None:raise ValueError('selected cube never transported')
                start=max(0,event['depart']-50)
                previous_drops=[v['drop'] for v in events if v['index']!=i and v['drop']<event['depart']-15]
                if previous_drops:start=max(start,max(previous_drops)+10)
                end=min(len(actions),event['drop']+40)
                next_departures=[v['depart'] for v in events if v['depart'] is not None and v['depart']>event['drop']+30]
                if next_departures:end=min(end,min(next_departures)-20)
                index=i;source_cube=cube_paths[i][max(0,event['depart']-15)]
                reference_pan_release=pan_path[min(end,len(pan_path)-1)]
                source_pan=reference_pan_release[:3]
                source_pan_rotation=Rotation.from_quat(reference_pan_release[[4,5,6,3]])
                source_cube_rotation=Rotation.from_quat(np.array(initial[f'debris_{i+1}'])[[4,5,6,3]])
                source_final=np.median(cube_paths[i][max(event['drop'],end-5):end+1],axis=0)
                c=chain(e)
                # Preserve the measured successful deposit; do not invent slots.
                slot=source_pan_rotation.inv().apply(source_final-source_pan)
                if args.floor_slot_first and i==0:slot[:2]=[.025,0.]
                desired_final=pan_pose[:3]+pan_rot.apply(slot)
                turn=pan_rot*source_pan_rotation.inv()
                yaw_source=source_cube_rotation.as_euler('xyz')[2]
                yaw_target=Rotation.from_quat(cube[[4,5,6,3]]).as_euler('xyz')[2]
                cube_angle=((yaw_target-yaw_source+np.pi/4)%(np.pi/2))-np.pi/4
                cube_turn=Rotation.from_euler('z',cube_angle)
                blend=Slerp([0,1],Rotation.from_matrix(np.stack([cube_turn.as_matrix(),turn.as_matrix()])))
                target_cube=np.r_[cube[:2],source_cube[2]]
                mapped_source_final=turn.apply(source_final-source_pan)+pan_pose[:3]
                deposit_shift=desired_final[:2]-mapped_source_final[:2]
                grab=forward(c,qpath[event['depart'],c['ids']])[0][0,:2]
                release=forward(c,qpath[event['drop'],c['ids']])[0][0,:2]
                proposal=[];previous=None;last=None;goals=[];reference_frames=[]
                for t in range(start,end):
                    command=actions[t];ref=qpath[min(t+1,len(raw)-1),c['ids']].astype(float)
                    pts=forward(c,ref)[0]
                    if t<event['depart']:
                        tracked=pts[0,:2];a=grab;b=release
                    else:
                        tracked=cube_paths[index][min(t+1,len(raw)-1),:2]
                        a=cube_paths[index][event['depart'],:2];b=source_final[:2]
                    v=b-a;weight=float(np.clip(np.dot(tracked-a,v)/np.dot(v,v),0,1));weight=weight*weight*(3-2*weight)
                    if t<event['depart']:
                        fade=float(np.clip((event['depart']-15-t)/15,0,1));weight*=fade*fade*(3-2*fade)
                    near=cube_turn.apply(pts[0]-source_cube)+target_cube
                    far=turn.apply(pts[0]-source_pan)+pan_pose[:3]+np.r_[deposit_shift,0]
                    goal=blend([weight]).apply(pts-pts[0])+(1-weight)*near+weight*far
                    goal[:,2]+=args.deposit_lift*weight
                    seed=ref if previous is None else previous+ref-last
                    q,error=solve(c,goal,seed)
                    if error>.005:
                        alternate,alternate_error=solve(c,goal,ref)
                        if alternate_error<error:q,error=alternate,alternate_error
                    errors.append(error)
                    action=command.copy();action[:7]=np.clip(q+args.tracking_scale*(command[:7]-ref),*c['limits'].T)
                    proposal.append(action);goals.append(goal[0].tolist());previous=q;last=ref
                    reference_frames.append((pts.copy(),near.copy(),weight,t))
                if max(errors,default=0)>.005:raise ValueError('pose proposal exceeds 5mm guard; rollout not certified')
                # Enter the primitive with the hand open, through real controls.
                if len(all_actions)+40+len(proposal)*args.repeat+20>800:
                    row['primitives'].append({'index':i,'skipped':'native episode budget reserved for Long handoff'});continue
                current=array(e.agent.robot.qpos[0]).copy();approach=proposal[0].copy();approach[7:]=0
                for k in range(40):info=act(current+(approach-current)*(k+1)/40)
                for action,(reference_points,near_point,weight,t) in zip(proposal,reference_frames):
                    for _ in range(args.repeat):info=act(action)
                row['primitives'].append({'index':i,'observed_cube_pose':cube.tolist(),'observed_pan_pose':pan_pose.tolist(),
                    'deposit_local_slot_m':slot.tolist(),'steps_after':len(all_actions),'n_in_pan':float(info['n_in_pan'][0]),
                    'bank':str(bank_root),'source_point':selected['id'],'segment':[start,end],'observed_round':step_index//3,
                    'reference_pan_at_release':reference_pan_release.tolist(),'deposit_lift_m':args.deposit_lift})
                row['progress']=len(all_actions);flush()
            if not all_actions:raise ValueError('no action primitive executed')
            for _ in range(20):info=act(all_actions[-1])
            row.update(status='completed',task_success=ever,final_success=bool(info['success'][0]),steps=len(all_actions),
                seconds=time.monotonic()-started,max_pose_error_m=max(errors,default=0.),final_state=physical_state(e),
                final_predicates={k:array(v).tolist() for k,v in info.items() if torch.is_tensor(v) and v.numel()<12})
            np.savez_compressed(args.output/(point['id']+'.npz'),actions=np.array(all_actions))
            (args.output/(point['id']+'_trace.json')).write_text(json.dumps(trace)+'\n')
            print(point['id'],ever,row['final_predicates']['n_in_pan'],row['max_pose_error_m'],flush=True)
        except Exception as exc:
            row.update(status='failed',error=repr(exc));print(point['id'],repr(exc),flush=True)
        finally:
            if env is not None:env.close()
            flush()
    report['status']='completed';flush()


if __name__=='__main__':main()
