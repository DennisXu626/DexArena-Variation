"""Compose validated native-reset short actions in the unmodified Long task.

No scene or task-state restore occurs after the initial native reset. A release
and return-to-rest bridge joins opening to extraction. Failures remain evidence
about this bridge/controller, not proof that a position is infeasible.
"""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import sys
import numpy as np
import torch
import gymnasium as gym
sys.path.insert(0,str(Path.cwd()))
from check_package_xy import TASKS, array, hold_action
from check_package_xy import chain
from retarget_package_xy import shifted_arm
from scipy.spatial.transform import Rotation
from mani_skill.utils.structs.pose import Pose
from tasks.package_opening import package_opening_long as package


def main():
    p=argparse.ArgumentParser();p.add_argument('--short-root',type=Path,required=True)
    p.add_argument('--trial',type=int,default=0);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--park-left',action='store_true')
    p.add_argument('--only-id')
    p.add_argument('--extract-repeat',type=int,default=1)
    p.add_argument('--fresh-reset',action='store_true')
    p.add_argument('--representative-only',action='store_true')
    p.add_argument('--render-native',action='store_true')
    args=p.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    root=args.short_root/str(args.trial)
    opened=json.loads((root/'open/report.json').read_text())
    extracted=json.loads((root/'extract/report.json').read_text())
    open_rows={r['id']:r for r in opened['points']}
    native_open=next((r['id'] for r in opened['points'] if r['object']=='box' and np.linalg.norm(r['offset_cm'])<1e-8),None)
    assets=Path('/mnt/ceph2/DexArena/assets/task_object_meshes/package_opening')
    package.PACKAGE_URDF_PATH=assets/'package/mobility.urdf'
    package.ROBOCASA_OBJECT_DIR=assets/'robocasa/objects/objaverse'
    report={'job':os.getenv('SLURM_JOB_ID'),'backend':'physx_cpu','trial':args.trial,
        'status':'running','points':[],'checker_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'start_mode':'native reset, seed7, robot noise0; no mid-task state restore',
        'bridge':'10-step hand release, 50-step joint-space return to native rest; no object relocation',
        'short_reports_sha256':{stage:hashlib.sha256((root/stage/'report.json').read_bytes()).hexdigest() for stage in ('open','extract')}}
    report['park_left']=args.park_left
    report['extract_action_repeat']=args.extract_repeat
    report['fresh_scene_per_point']=args.fresh_reset
    report['runtime']={k:os.getenv(k) for k in ('SLURM_JOB_GPUS','CUDA_VISIBLE_DEVICES','SLURM_CPUS_PER_TASK','SLURMD_NODENAME')}
    report['software']={name:importlib.metadata.version(name) for name in ('sapien','mani_skill','torch','numpy','scipy')}
    def flush():
        target=args.output/'report.json';temp=args.output/'report.tmp'
        temp.write_text(json.dumps(report,indent=2)+'\n');temp.replace(target)
    flush();env=None
    try:
        env=gym.make(TASKS['long'],num_envs=1,sim_backend='physx_cpu',obs_mode='state',
                     render_mode='rgb_array' if args.render_native else None,robot_init_qpos_noise=0)
        e=env.unwrapped;ctrl=e.agent.controller
        for short in extracted['points']:
            if short['object'] is None:continue
            if args.representative_only and not short.get('long_validate',True):continue
            if args.only_id and short['id']!=args.only_id:continue
            opening_id=short['id'] if short['object']=='box' else native_open
            if short['object']=='layout':
                matches=[r for r in opened['points'] if r.get('object') and r.get('task_success') and np.linalg.norm(np.array(r['requested_xyz_m']['box'])[:2]-np.array(short['requested_xyz_m']['box'])[:2])<1e-7]
                opening_id=matches[0]['id'] if matches else None
            op=open_rows.get(opening_id)
            row={'id':short['id'],'object':short['object'],'offset_cm':short['offset_cm'],
                 'requested_xyz_m':short['requested_xyz_m'],'status':'pending','task_success':False}
            row['fit_grid']=short.get('fit_grid',True)
            report['points'].append(row);flush()
            if not op or not op.get('task_success') or not short.get('task_success'):
                row.update(status='not_attempted',reason='short action requires repair');flush();continue
            env.reset(seed=7,options={'reconfigure':True} if args.fresh_reset else None)
            ctrl=e.agent.controller
            rest=hold_action(env).clone()
            park_info=None
            if args.park_left:
                c=chain(e,'left');palm=array(e.agent.left_palm_link.pose.raw_pose[0])
                r=Rotation.from_quat(palm[[4,5,6,3]]).as_matrix()
                c['tips']=np.array([[0,0,0],[.08,0,0],[0,.08,0]])@r.T+palm[:3]
                options=[]
                for xyz in ([-.55,.60,.40],[-.65,.45,.35],[-.65,.65,.40],[-.55,.55,.55]):
                    q,error=shifted_arm(c,c['home'],np.array(xyz)-palm[:3],c['home'])
                    options.append((error,q,xyz))
                error,q,xyz=min(options,key=lambda v:v[0]);lo,hi=ctrl.action_mapping['left_arm']
                rest[:,lo:hi]=torch.tensor(q,dtype=torch.float32,device=e.device)
                park_info={'target_xyz':xyz,'pose_ik_error_m':error}
            for name,pos in short['requested_xyz_m'].items():
                actor=getattr(e,name);pose=actor.pose.raw_pose.clone()
                pose[0,:3]=torch.tensor(pos,dtype=torch.float32,device=e.device)
                actor.set_pose(Pose.create(pose))
            row['initial_poses']={n:array(getattr(e,n).pose.raw_pose[0]).tolist() for n in short['requested_xyz_m']}
            row['left_park']=park_info
            def snapshot(tag):
                if not args.render_native or 'native' not in short['id']:return
                from PIL import Image
                frame=env.render()
                if torch.is_tensor(frame):frame=frame.detach().cpu().numpy()
                frame=np.asarray(frame)
                if frame.ndim==4:frame=frame[0]
                if np.issubdtype(frame.dtype,np.floating) and frame.max()<=1.:frame=frame*255
                filename=short['id']+'_'+tag+'.png'
                Image.fromarray(frame[...,:3].astype(np.uint8)).save(args.output/filename)
                row.setdefault('preview_frames',{})[tag]=filename
            snapshot('initial')
            opening=np.load(root/'open'/(opening_id+'.npz'))['actions']
            extraction=np.load(root/'extract'/(short['id']+'.npz'))['actions']
            row['source_actions_sha256']={n:hashlib.sha256(a.tobytes()).hexdigest() for n,a in [('open',opening),('extract',extraction)]}
            max_stage=0;step=0;ever=False
            def act(action):
                nonlocal max_stage,step,ever
                _,_,_,_,info=env.step(action)
                max_stage=max(max_stage,int(info['stage'][0]));step+=1;ever |= bool(info['success'][0])
                return info
            row['status']='opening';flush()
            for action in opening:info=act(torch.tensor(action,dtype=torch.float32,device=e.device)[None])
            row['stage_after_open']=max_stage;row['box_qpos_after_open']=array(e.box.qpos[0]).tolist()
            snapshot('after_open')
            if max_stage<1:
                row.update(status='completed',task_success=False,reason='opening with apple present did not complete');flush();continue
            row['status']='bridging';flush()
            current=torch.tensor(opening[-1],dtype=torch.float32,device=e.device)[None]
            released=current.clone()
            for key,(lo,hi) in ctrl.action_mapping.items():
                if 'hand' in key:released[:,lo:hi]=rest[:,lo:hi]
            for f in np.linspace(.1,1,10):info=act(torch.lerp(current,released,float(f)))
            for f in np.linspace(.02,1,50):info=act(torch.lerp(released,rest,float(f)))
            for _ in range(30):info=act(rest)
            row['after_bridge']={'apple_xyz':array(e.apple.pose.p[0]).tolist(),
                'left_palm_xyz':array(e.agent.left_palm_link.pose.p[0]).tolist(),
                'right_palm_xyz':array(e.agent.right_palm_link.pose.p[0]).tolist(),
                'max_joint_target_error_rad':max(float((e.agent.robot.qpos[:,ctrl.controllers[key].active_joint_indices]-rest[:,lo:hi]).abs().max()) for key,(lo,hi) in ctrl.action_mapping.items())}
            snapshot('after_bridge')
            row['status']='extracting';flush()
            # Single-right action order is arm(7), hand(22). Dual order comes
            # from the actual controller mapping rather than fixed offsets.
            armlo,armhi=ctrl.action_mapping['right_arm'];handlo,handhi=ctrl.action_mapping['right_hand']
            for action in extraction:
                full=rest.clone();full[:,armlo:armhi]=torch.tensor(action[:armhi-armlo],device=e.device)
                full[:,handlo:handhi]=torch.tensor(action[armhi-armlo:],device=e.device)
                for _ in range(args.extract_repeat):info=act(full)
            row.update(status='completed',task_success=ever,final_success=bool(info['success'][0]),
                       max_stage=max_stage,steps=step,final_apple_xyz=array(e.apple.pose.p[0]).tolist())
            row['final_predicates']={k:v.detach().cpu().tolist() for k,v in info.items() if torch.is_tensor(v) and v.numel()<8}
            snapshot('final')
            flush();print(short['id'],ever,max_stage,flush=True)
        report['status']='completed';flush()
    except Exception as exc:report.update(status='failed',error=repr(exc));flush();raise
    finally:
        if env is not None:env.close()


if __name__=='__main__':main()
