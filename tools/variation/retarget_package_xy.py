"""Deterministic, task-space translation of recorded successful Package actions.

Exploratory demo-start rollouts: these do NOT certify reset-start feasibility.
Arm target palm orientation and hand action are preserved; an analytic spatial
Jacobian solves position/orientation jointly. Failed rollouts require diagnosis.
"""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import pickle
import sys
import time
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
import torch
import gymnasium as gym
sys.path.insert(0,str(Path.cwd()))
from check_package_xy import array, chain, TASKS
from replay_package_xy_baseline import tree
from tasks.package_opening import package_opening_long as package


def pose_kinematics(c,q):
    rot=np.eye(3);translation=np.zeros(3);axes=[];origins=[]
    for origin,axis,angle in zip(c['origins'],c['axes'],q-c['home']):
        origins.append(rot@origin+translation);axes.append(rot@axis)
        r=Rotation.from_rotvec(axis*angle).as_matrix()
        translation+=rot@(origin-r@origin);rot=rot@r
    pts=c['tips']@rot.T+translation
    jac=np.stack([np.cross(axis,pts-origin).ravel() for axis,origin in zip(axes,origins)],axis=1)
    return pts,jac


def shifted_arm(c,reference,shift,start,goal=None):
    if goal is None:goal=pose_kinematics(c,reference)[0]+shift
    cache={}
    def calculate(q):
        if 'q' not in cache or not np.array_equal(q,cache['q']):
            pts,jac=pose_kinematics(c,q);cache.update(q=q.copy(),pts=pts,jac=jac)
        return cache
    fit=least_squares(lambda q:(calculate(q)['pts']-goal).ravel(),
        np.clip(start,*c['limits'].T),jac=lambda q:calculate(q)['jac'],bounds=c['limits'].T,
        max_nfev=35,ftol=1e-7,xtol=1e-7,gtol=1e-7)
    error=float(np.linalg.norm((calculate(fit.x)['pts']-goal),axis=1).max())
    return fit.x,error


def main():
    p=argparse.ArgumentParser();p.add_argument('--stage',choices=('open','extract'))
    p.add_argument('--self-check',action='store_true')
    p.add_argument('--output',type=Path);p.add_argument('--radius-cm',type=float,default=3.)
    p.add_argument('--demo-index',type=int,default=0)
    p.add_argument('--demo-source')
    p.add_argument('--extend-open-deg',type=float,default=0.)
    p.add_argument('--reset-start',action='store_true')
    p.add_argument('--plan',type=Path)
    p.add_argument('--grasp-yaw-deg',type=float,default=0.)
    p.add_argument('--tracking-compensation',action='store_true')
    p.add_argument('--fresh-reset',action='store_true')
    p.add_argument('--object-progress',action='store_true')
    p.add_argument('--tail-hold-steps',type=int,default=0)
    args=p.parse_args()
    if args.self_check:
        c={'origins':np.array([[0,0,0],[0,0,1],[1,0,1.]]),
           'axes':np.array([[0,0,1],[0,1,0],[1,0,0.]]),'home':np.zeros(3),
           'tips':np.array([[1,1,2],[1.1,1,2],[1,1.1,2]])}
        q=np.array([.3,-.2,.4]);pts,j=pose_kinematics(c,q)
        numeric=np.stack([(pose_kinematics(c,q+np.eye(3)[i]*1e-6)[0]-pts).ravel()/1e-6 for i in range(3)],axis=1)
        assert np.max(np.abs(j-numeric))<2e-6
        print('analytic palm-pose Jacobian matches finite differences');return
    if args.stage is None or args.output is None:p.error('--stage and --output required')
    args.output.mkdir(parents=True,exist_ok=False)
    root=Path('/mnt/ceph2/DexArena/data/sharpa')/TASKS[args.stage]/'replay'
    demos=[]
    for d in root.glob('source_*'):
        m=json.loads((d/'meta.json').read_text())
        if m.get('final_success'):demos.append((d,m))
    demos.sort(key=lambda v:v[1]['num_actions'])
    d,meta=next(v for v in demos if v[0].name==args.demo_source) if args.demo_source else demos[args.demo_index]
    actions=np.load(d/'episode.npz')['actions']
    raw=pickle.loads((d/'raw_states.pkl').read_bytes())
    object_path=None
    if args.stage=='extract':
        actors=raw[0]['actors']
        key='apple' if 'apple' in actors else next(k for k in actors if str(k).startswith('apple'))
        object_path=np.array([np.asarray(frame['actors'][key]).reshape(-1,13)[0,:3] for frame in raw])
    assets=Path('/mnt/ceph2/DexArena/assets/task_object_meshes/package_opening')
    package.PACKAGE_URDF_PATH=assets/'package/mobility.urdf'
    package.ROBOCASA_OBJECT_DIR=assets/'robocasa/objects/objaverse'
    report={'job':os.getenv('SLURM_JOB_ID'),'backend':'physx_cpu','status':'running',
        'stage':args.stage,'source':str(d),'demo_index':args.demo_index,'source_meta':meta['identity_manifest'],
        'checker_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'points':[],
        'start_mode':'recorded frame zero with explicitly relocated objects; not reset-start',
        'limitations':['No feasibility shrink from one failed migrated trajectory',
                      'No collision certificate from IK; actual rollout recorded separately',
                      'Stage-dependent source/target translation is a motion proposal, not an optimal controller']}
    report['open_extension_deg']=args.extend_open_deg
    report['open_extension_strategy']='rotate late contact segment about the flap hinge before release'
    report['native_reset_start_requested']=args.reset_start
    report['grasp_approach_yaw_deg']=args.grasp_yaw_deg
    report['retarget_reference']='recorded achieved pose plus original joint tracking offset' if args.tracking_compensation else 'recorded commanded pose'
    report['fresh_scene_per_native_point']=args.fresh_reset
    report['transfer_progress_reference']='recorded apple motion' if args.object_progress else 'reference palm projection'
    report['tail_hold_control_steps']=args.tail_hold_steps
    report['runtime']={k:os.getenv(k) for k in ('SLURM_JOB_GPUS','CUDA_VISIBLE_DEVICES','SLURM_CPUS_PER_TASK','SLURMD_NODENAME')}
    report['software']={name:importlib.metadata.version(name) for name in ('sapien','mani_skill','torch','numpy','scipy')}
    report['current_source_sha256']={str(path):hashlib.sha256(path.read_bytes()).hexdigest() for folder in ('tasks/package_opening','tasks/config','tasks/robots') for path in Path(folder).glob('*.py')}
    gg=None
    if args.stage=='open' and args.extend_open_deg:
        from package_xy_geometry import geometry
        gg=geometry()
    def flush():
        (args.output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    env=None;flush()
    try:
        env=gym.make(TASKS[args.stage],robot_uids=meta['identity_manifest']['robot_uids'],
            num_envs=1,sim_backend='physx_cpu',obs_mode='state',render_mode=None,
            robot_init_qpos_noise=0,control_mode='pd_joint_pos')
        e=env.unwrapped
        points=[('source',None,np.zeros(2))]
        plan_rows={}
        if args.plan:
            plan=json.loads(args.plan.read_text())
            plan_rows={v['id']:v for v in plan['points']}
            report['plan_sha256']=hashlib.sha256(args.plan.read_bytes()).hexdigest()
            points += [(v['id'],v['object'],np.array(v['offset_cm'])) for v in plan['points'] if args.stage in v['stages']]
        else:
            for obj in (('box',) if args.stage=='open' else ('box','plate','apple_local')):
                radius=args.radius_cm if obj!='apple_local' else min(args.radius_cm,2.)
                for x in (-radius,0,radius):
                    for y in (-radius,0,radius):points.append((f'{obj}_{x}_{y}',obj,np.array([x,y])))
        reference_initial=None
        for point_id,obj,delta in points:
            fresh_native=bool(args.fresh_reset and args.reset_start and obj and reference_initial is not None)
            if fresh_native:
                env.reset(seed=7,options={'reconfigure':True})
                reset_robot=array(e.agent.robot.qpos[0]).copy()
                initial={n:list(v) for n,v in reference_initial.items()}
            else:
                env.reset(seed=meta['episode_seed'])
                reset_robot=array(e.agent.robot.qpos[0]).copy()
                first=dict(raw[0]);context=first.pop('__recording_context__',None)
                e.set_state_dict(tree(first,e.device))
                if context is not None:e._elapsed_steps.copy_(torch.as_tensor(context['elapsed_steps'],device=e.device).reshape_as(e._elapsed_steps))
                initial={n:array(getattr(e,n).pose.raw_pose[0]).tolist() for n in ('box','apple','plate') if hasattr(e,n)}
                if reference_initial is None:reference_initial={n:list(v) for n,v in initial.items()}
            desired={n:np.array(pose[:3]) for n,pose in initial.items()}
            if obj:
                if args.reset_start:
                    if not fresh_native:env.reset(seed=7)
                    reset_robot=array(e.agent.robot.qpos[0]).copy()
                    for n in desired:
                        desired[n]=np.array(getattr(e.scene_config,n+'_pos'),dtype=float)
                # Hold all other external objects at native zero-jitter positions.
                desired['box'][:2]=np.array(e.scene_config.box_xy)
                if 'plate' in desired:desired['plate'][:2]=np.array(e.scene_config.plate_pos[:2])
                if 'apple' in desired:desired['apple'][:2]=desired['box'][:2]
                # World-coordinate external domains are centered on native zero-jitter values.
                if obj=='box':
                    new=np.array(e.scene_config.box_xy)+delta/100
                    shift=new-desired['box'][:2]
                    desired['box'][:2]=new
                    if 'apple' in desired:desired['apple'][:2]+=shift
                elif obj=='plate':desired['plate'][:2]=np.array(e.scene_config.plate_pos[:2])+delta/100
                elif obj=='apple_local':desired['apple'][:2]=desired['box'][:2]+delta/100
                overrides=plan_rows.get(point_id,{}).get('layout_overrides_cm',{})
                if 'box_xy' in overrides:desired['box'][:2]=np.array(overrides['box_xy'])/100
                if 'plate_xy' in overrides and 'plate' in desired:desired['plate'][:2]=np.array(overrides['plate_xy'])/100
                if 'apple' in desired and overrides:
                    desired['apple'][:2]=desired['box'][:2]+np.array(overrides.get('apple_local_xy',[0,0]))/100
            for n,pos in desired.items():
                actor=getattr(e,n);pose=actor.pose.raw_pose.clone();pose[0,:3]=torch.as_tensor(pos,device=e.device)
                from mani_skill.utils.structs.pose import Pose
                actor.set_pose(Pose.create(pose))
            row={'id':point_id,'object':obj,'offset_cm':delta.tolist(),
                 'initial_poses':initial,'requested_xyz_m':{n:v.tolist() for n,v in desired.items()},
                 'status':'generating','task_success':False}
            row['start_mode']='native_reset' if args.reset_start and obj else 'demo_frame_zero'
            row['fit_grid']=plan_rows.get(point_id,{}).get('fit_grid',True)
            row['long_validate']=plan_rows.get(point_id,{}).get('long_validate',True)
            row['layout_overrides_cm']=plan_rows.get(point_id,{}).get('layout_overrides_cm')
            object_progress=plan_rows.get(point_id,{}).get('object_progress',args.object_progress)
            row['transfer_progress_reference']='recorded apple motion' if object_progress else 'reference palm projection'
            row['actual_initial_poses']={n:array(getattr(e,n).pose.raw_pose[0]).tolist() for n in desired}
            row['robot_recording_vs_reset_maxdiff_rad']=float(np.abs(array(e.agent.robot.qpos[0])-reset_robot).max())
            report['points'].append(row);flush()
            if obj is None:new_actions=actions.copy();errors=[0.]
            else:
                new_actions=actions.copy();errors=[]
                sides=('left','right') if args.stage=='open' else ('right',)
                for side in sides:
                    c=chain(e,side)
                    palm=getattr(e.agent,side+'_palm_link') if hasattr(e.agent,side+'_palm_link') else e.agent.palm_link
                    pose=array(palm.pose.raw_pose[0]);r=Rotation.from_quat(pose[[4,5,6,3]]).as_matrix()
                    c['tips']=np.array([[0,0,0],[.08,0,0],[0,.08,0]])@r.T+pose[:3]
                    ctrl=e.agent.controller;key=side+'_arm' if side+'_arm' in ctrl.controllers else 'arm'
                    lo,hi=ctrl.action_mapping[key];previous=None;last_ref=None
                    source_shift=(desired['box']-np.array(initial['box'][:3])) if args.stage=='open' else desired['apple']-np.array(initial['apple'][:3])
                    target_shift=source_shift if args.stage=='open' else desired['plate']-np.array(initial['plate'][:3])
                    # This is XY variation. The newly reset apple settles to
                    # the same floor as the recording before grasping; its
                    # transient reset Z must not shift the grasp trajectory.
                    source_shift[2]=0;target_shift[2]=0
                    hinge=axis=None
                    if args.stage=='open' and args.extend_open_deg:
                        link='link_0' if side=='left' else 'link_1'
                        joint=gg['joints'][link];pr,pp=gg['parent_transform'](joint.find('parent').get('link'))
                        origin=joint.find('origin')
                        r=pr@Rotation.from_euler('xyz',gg['vec'](origin,'rpy')).as_matrix()
                        hinge=(pp+pr@gg['vec'](origin,'xyz')*gg['scale']*100)/100+np.array(initial['box'][:3])
                        axis=r@gg['vec'](joint.find('axis'),'xyz')
                    for t,action in enumerate(actions):
                        command=action[lo:hi].astype(float)
                        ref=command.copy()
                        if args.tracking_compensation:
                            art=raw[min(t+1,len(raw)-1)]['articulations']
                            dof=e.agent.robot.qpos.shape[-1]
                            source_qpos=None
                            for state in art.values():
                                if isinstance(state,dict) and 'qpos' in state:
                                    v=np.asarray(state['qpos'])
                                    if v.shape[-1]==dof:source_qpos=v.reshape(-1,dof)[0];break
                                elif not isinstance(state,dict):
                                    v=np.asarray(state)
                                    if v.shape[-1]==13+2*dof:
                                        source_qpos=v.reshape(-1,v.shape[-1])[0,13:13+dof];break
                            if source_qpos is None:raise ValueError('recorded robot articulation state not found')
                            ref=source_qpos[c['ids']].astype(float)
                        if args.stage=='open':weight=0.
                        else:
                            if object_progress and object_path is not None:
                                hand=object_path[min(t+1,len(object_path)-1),:2]
                                start=object_path[0,:2];end=np.median(object_path[-20:,:2],axis=0)
                            else:
                                hand=pose_kinematics(c,ref)[0][0,:2]
                                start=np.array(initial['apple'][:2]);end=np.array(initial['plate'][:2])
                            v=end-start
                            weight=float(np.clip(np.dot(hand-start,v)/np.dot(v,v),0,1))
                            weight=weight*weight*(3-2*weight)
                        shift=((1-weight)*source_shift+weight*target_shift)*min(1.,(t+1)/15)
                        start=ref if previous is None else previous+ref-last_ref
                        goal=None
                        if hinge is not None:
                            contact_horizon=max(1,len(actions)-20)
                            f=float(np.clip((t/contact_horizon-.60)/.25,0,1))
                            turn=Rotation.from_rotvec(axis*np.deg2rad(args.extend_open_deg*f))
                            goal=turn.apply(pose_kinematics(c,ref)[0]-hinge)+hinge+shift
                        elif args.stage=='extract' and args.grasp_yaw_deg:
                            f=(1-weight)*min(1.,(t+1)/15)
                            turn=Rotation.from_euler('z',args.grasp_yaw_deg*f,degrees=True)
                            origin=np.array(initial['apple'][:3])
                            goal=turn.apply(pose_kinematics(c,ref)[0]-origin)+origin+shift
                        q,error=shifted_arm(c,ref,shift,start,goal=goal)
                        new_actions[t,lo:hi]=np.clip(q+command-ref,*c['limits'].T) if args.tracking_compensation else q
                        errors.append(error);previous=q;last_ref=ref
                row['max_pose_ik_error_m']=max(errors)
            row['max_pose_ik_error_m']=max(errors)
            if args.tail_hold_steps:
                new_actions=np.concatenate([new_actions,np.repeat(new_actions[-1:],args.tail_hold_steps,axis=0)])
            row['action_sha256']=hashlib.sha256(new_actions.tobytes()).hexdigest()
            row['status']='rolling_out';flush()
            ever=False;first_success=None;start_time=time.monotonic()
            for t,action in enumerate(new_actions):
                _,_,terminated,truncated,info=env.step(torch.as_tensor(action,dtype=torch.float32,device=e.device)[None])
                success=bool(info['success'].flatten()[0]);ever|=success
                if success and first_success is None:first_success=t+1
                if t%50==0:row.update(progress_step=t+1,ever_success=ever);flush()
            row.update(status='completed',task_success=ever,final_success=success,first_success_step=first_success,
                steps=len(new_actions),wall_seconds=time.monotonic()-start_time,
                final_box_qpos=array(e.box.qpos[0]).tolist())
            if hasattr(e,'apple'):row['final_apple_xyz']=array(e.apple.pose.p[0]).tolist()
            row['final_predicates']={k:v.detach().cpu().tolist() for k,v in info.items() if torch.is_tensor(v) and v.numel()<8}
            np.savez_compressed(args.output/(point_id+'.npz'),actions=new_actions)
            flush();print(point_id,ever,row['max_pose_ik_error_m'],flush=True)
        report['status']='completed';flush()
    except Exception as exc:report.update(status='failed',error=repr(exc));flush();raise
    finally:
        if env is not None:env.close()


if __name__=='__main__':main()
