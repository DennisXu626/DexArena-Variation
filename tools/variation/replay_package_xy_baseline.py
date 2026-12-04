"""Calibrate successful recorded actions against current task code, unchanged XY.

Restoring recorded frame zero preserves its robot/scene state. This is a demo
compatibility check and must not be confused with reset-start task success.
"""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import pickle
import sys
import faulthandler
import numpy as np
import torch
import gymnasium as gym
sys.path.insert(0,str(Path.cwd()))
import tasks
from tasks.package_opening import package_opening_long as package


def tree(v,device):
    if isinstance(v,dict):return {k:tree(x,device) for k,x in v.items()}
    return torch.as_tensor(v,device=device)


def main():
    faulthandler.dump_traceback_later(90,repeat=True)
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True)
    p.add_argument('--count',type=int,default=3)
    p.add_argument('--backend',choices=('physx_cpu','physx_cuda'),default='physx_cpu')
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    root=Path('/mnt/ceph2/DexArena/data/sharpa')
    assets=Path('/mnt/ceph2/DexArena/assets/task_object_meshes/package_opening')
    package.PACKAGE_URDF_PATH=assets/'package/mobility.urdf'
    package.ROBOCASA_OBJECT_DIR=assets/'robocasa/objects/objaverse'
    report={'job':os.getenv('SLURM_JOB_ID'),'backend':args.backend,'status':'running','rows':[],
        'checker_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'start_mode':'recorded frame zero, no warmup; not current reset-start',
        'source_manifests':'Each row preserves recording identity; compatibility failures do not imply XY infeasibility'}
    report['software']={name:importlib.metadata.version(name) for name in ('sapien','torch','numpy','scipy','mani_skill')}
    report['source_sha256']={str(path):hashlib.sha256(path.read_bytes()).hexdigest()
        for folder in ('tasks/package_opening','tasks/config','tasks/robots') for path in Path(folder).glob('*.py')}
    def flush():
        (args.output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    for stage in ('OpenPackage','ExtractApple'):
        task='PackageOpening'+stage+'-Sharpa-v1'
        dirs=[]
        for d in sorted((root/task/'replay').glob('source_*')):
            meta=json.loads((d/'meta.json').read_text())
            if meta.get('final_success'):dirs.append((d,meta))
        dirs.sort(key=lambda pair:pair[1]['num_actions'])
        for d,meta in dirs[:args.count]:
            row={'task':task,'source':str(d),'recorded_git':meta['identity_manifest'].get('git_sha'),
                 'recorded_seed':meta.get('episode_seed'),'recorded_success':True,
                 'source_sha256':{name:hashlib.sha256((d/name).read_bytes()).hexdigest() for name in ('episode.npz','raw_states.pkl','meta.json')}}
            report['rows'].append(row);flush();env=None
            try:
                identity=meta['identity_manifest']
                print('constructing',task,d.name,flush=True)
                env=gym.make(task,robot_uids=identity['robot_uids'],num_envs=1,
                    sim_backend=args.backend,obs_mode='state',render_mode=None,
                    robot_init_qpos_noise=0,control_mode=meta['control_mode'])
                print('constructed',task,flush=True)
                e=env.unwrapped;env.reset(seed=meta.get('episode_seed',0))
                print('reset',task,flush=True)
                raw=pickle.loads((d/'raw_states.pkl').read_bytes())
                first=dict(raw[0]);context=first.pop('__recording_context__',None)
                e.set_state_dict(tree(first,e.device))
                print('restored',task,flush=True)
                if context is not None:e._elapsed_steps.copy_(torch.as_tensor(context['elapsed_steps'],device=e.device).reshape_as(e._elapsed_steps))
                row['initial_poses']={name:getattr(e,name).pose.raw_pose[0].cpu().tolist() for name in ('box','apple','plate') if hasattr(e,name)}
                flush()
                actions=np.load(d/'episode.npz')['actions'];ever=False;first_success=None
                for i,action in enumerate(actions):
                    _,_,_,_,info=env.step(torch.as_tensor(action,dtype=torch.float32,device=e.device)[None])
                    final=bool(info['success'].flatten()[0]);ever |= final
                    if final and first_success is None:first_success=i+1
                    if i%25==0:
                        row.update(progress_step=i+1,ever_success=ever);flush()
                row.update(status='completed',steps=len(actions),ever_success=ever,final_success=final,first_success_step=first_success,
                           final_box_qpos=e.box.qpos[0].cpu().tolist())
                if hasattr(e,'apple'):row['final_apple_xyz']=e.apple.pose.p[0].cpu().tolist()
            except Exception as exc:row.update(status='failed',error=repr(exc))
            finally:
                if env is not None:env.close()
            flush();print(task,d.name,row.get('ever_success',row.get('error')),flush=True)
    report['status']='completed';flush()


if __name__=='__main__':main()
