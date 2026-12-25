"""Bounded fixed-yaw runtime exploration, not a task-success certificate.

Explicit poses are injected only in this checker, before evaluator reset. Task
physics, robot initial state and success criteria are left intact. IK is a
two-fingertip positional prefilter; it does not certify collision-free motion.
"""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import sys
import types
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
import torch
import gymnasium as gym
from mani_skill.utils.structs.pose import Pose

sys.path.insert(0, str(Path.cwd()))
import tasks
from tasks.package_opening import package_opening_long as package

TASKS = {'open':'PackageOpeningOpenPackage-Sharpa-v1',
         'extract':'PackageOpeningExtractApple-Sharpa-v1', 'long':'PackageOpeningLong-Sharpa-v1'}


def array(t):
    return t.detach().cpu().numpy()


def chain(e, side):
    a, robot = e.agent, e.agent.robot
    dual = hasattr(a, side+'_arm_joint_names')
    names = getattr(a, side+'_arm_joint_names') if dual else a.arm_joint_names
    tips = getattr(a, side+'_tip_links') if dual else a.tip_links
    poses = np.stack([array(robot.joints_map[n].global_pose.raw_pose[0]) for n in names])
    axes = Rotation.from_quat(poses[:, [4,5,6,3]]).as_matrix()[:, :, 0]
    active = [j.name for j in robot.get_active_joints()]
    ids = [active.index(n) for n in names]
    return {'origins':poses[:, :3], 'axes':axes,
            'home':array(robot.qpos[0, ids]).astype(float),
            'limits':array(robot.get_qlimits()[0, ids]).astype(float),
            'tips':np.stack([array(t.pose.p[0]) for t in tips[:2]]), 'ids':ids}


def forward(c, q):
    pts = c['tips'].copy()
    for j in range(len(q)-1, -1, -1):
        pts = Rotation.from_rotvec(c['axes'][j]*(q[j]-c['home'][j])).apply(pts-c['origins'][j])+c['origins'][j]
    return pts


def ik(c, targets):
    # Multiple starts and two finger-pair orientations. All runs deterministic.
    span = np.linalg.norm(c['tips'][1]-c['tips'][0])
    tangent = (c['tips'][1]-c['tips'][0])/span
    best = None
    for direction in (tangent, np.array([0., 1., 0.]), np.array([1., 0., 0.])):
        spread = np.outer([-1., 1.], direction)*span/2
        q = c['home'].copy()
        errors, qs = [], []
        for target in targets:
            goal = np.asarray(target)+spread
            def residual(x):
                return (forward(c,x)-goal).ravel()
            candidates = []
            for start in (q, .75*c['home']+.25*c['limits'].mean(1)):
                fit = least_squares(residual, np.clip(start, *c['limits'].T),
                                    bounds=c['limits'].T, max_nfev=55)
                candidates.append((np.linalg.norm(residual(fit.x).reshape(2,3),axis=1).max(),fit.x))
                if candidates[-1][0]<1e-4:
                    break
            err,q = min(candidates,key=lambda x:x[0])
            errors.append(float(err));qs.append(q.tolist())
        row = {'max_error_m':max(errors), 'errors_m':errors, 'qpos':qs,
               'finger_pair_direction':direction.tolist()}
        if best is None or row['max_error_m'] < best['max_error_m']:
            best = row
        if best['max_error_m']<1e-3:
            break
    best['positional_ik_pass'] = best['max_error_m'] <= .01
    return best


def hold_action(env):
    e=env.unwrapped;ctrl=e.agent.controller
    action=torch.empty((e.num_envs,env.action_space.shape[-1]),device=e.device)
    for name,(lo,hi) in ctrl.action_mapping.items():
        action[:,lo:hi]=e.agent.robot.qpos[:,ctrl.controllers[name].active_joint_indices]
    return action


def snapshot(e):
    return {name: array(getattr(e,name).pose.raw_pose[0]).tolist()
            for name in ('box','apple','plate') if hasattr(e,name)}


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--stage',choices=TASKS,required=True)
    p.add_argument('--geometry',type=Path,required=True)
    p.add_argument('--assets',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--scan',action='store_true')
    p.add_argument('--backend',choices=('physx_cpu','physx_cuda'),default='physx_cuda')
    p.add_argument('--resume-root',type=Path)
    args=p.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    g=json.loads(args.geometry.read_text())
    package.PACKAGE_URDF_PATH=args.assets/'package/mobility.urdf'
    package.ROBOCASA_OBJECT_DIR=args.assets/'robocasa/objects/objaverse'
    report={'status':'running','stage':args.stage,'backend':args.backend,'job':os.getenv('SLURM_JOB_ID'),
            'physical_gpu':os.getenv('SLURM_JOB_GPUS'),'points':[],
            'checker_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'geometry_sha256':hashlib.sha256(args.geometry.read_bytes()).hexdigest(),
            'limits':['Two fingertip position IK only; no hand orientation or collision certification',
                      'Hold simulation is not a manipulation attempt',
                      'No final task-feasible polygon can be certified by this check alone']}
    report['software']={name:importlib.metadata.version(name) for name in ('sapien','torch','numpy','scipy','mani_skill')}
    report['source_sha256']={str(path):hashlib.sha256(path.read_bytes()).hexdigest()
        for folder in ('tasks/package_opening','tasks/config','tasks/robots') for path in Path(folder).glob('*.py')}
    prior={}
    if args.resume_root:
        path=args.resume_root/args.stage/'report.json'
        if path.exists():
            previous=json.loads(path.read_text())
            if previous.get('backend','physx_cuda')!=args.backend:
                raise ValueError('cannot resume across physics backends')
            if previous['geometry_sha256']!=report['geometry_sha256']:
                raise ValueError('resume geometry mismatch')
            for pt in previous['points']:
                if 'after_hold' in pt or pt.get('geometry_pass') is False:
                    pt['source_job']=previous['job']
                    pt['source_checker_sha256']=previous['checker_sha256']
                    prior[pt['id']]=pt
    def flush():
        (args.output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    flush()
    env=None
    try:
        env=gym.make(TASKS[args.stage],num_envs=1,obs_mode='state',render_mode='rgb_array',
                     sim_backend=args.backend,robot_init_qpos_noise=0,reconfiguration_freq=0)
        e=env.unwrapped
        env.reset(seed=7)
        report['native_seed7']=snapshot(e)
        native_q=array(e.agent.robot.qpos[0]).tolist()
        cfg=e.scene_config
        selected={'box':np.array(cfg.box_xy)*100,'plate':np.array(cfg.plate_pos[:2])*100,'apple_local':np.zeros(2)}
        def explicit(self,env_idx):
            for name in ('box','plate','apple'):
                if not getattr(self,'LOAD_'+('PACKAGE' if name=='box' else name.upper())):
                    continue
                pos=np.array(cfg.box_pos if name=='box' else cfg.plate_pos if name=='plate' else cfg.apple_pos)
                pos[:2]=(selected['box']+selected['apple_local'] if name=='apple' else selected[name])/100
                actor=getattr(self,name)
                actor.set_pose(Pose.create_from_pq(p=torch.tensor(pos,dtype=torch.float32,device=self.device)[None],
                    q=torch.tensor([[1.,0.,0.,0.]],device=self.device)))
        e._randomize_layout=types.MethodType(explicit,e)
        points=[('baseline','box',np.array(g['native_box']))]
        if args.scan:
            for name,xs,ys in [('box',[-27,-17.5,-8,1],[-34,-24,-14,-4,6]),
                               ('plate',[-29,-20,-11,-2],[14,23,32,41]),
                               ('apple_local',[-4,0,4],[-4,0,4])]:
                if args.stage=='open' and name!='box':continue
                for x in xs:
                    for y in ys:points.append((f'{name}_{x}_{y}',name,np.array([x,y])))
        for point_id,name,xy in points:
            if point_id in prior:
                report['points'].append(prior[point_id]);flush();continue
            selected.update(box=np.array(g['native_box']),plate=np.array(g['native_plate']),apple_local=np.zeros(2))
            selected[name]=xy
            env.reset(seed=7)
            row={'id':point_id,'object':name,'request_cm':xy.tolist(),'initial':snapshot(e),
                 'robot_qpos_equal_native':bool(np.allclose(array(e.agent.robot.qpos[0]),native_q,atol=1e-6)),
                 'ik':{},'task_manipulation_success':'not_attempted'}
            # Verify explicit poses; exclude impossible geometry before dynamic work.
            checks={}
            for obj in ('box','plate','apple'):
                if obj not in row['initial']:continue
                want=selected['box']+selected['apple_local'] if obj=='apple' else selected[obj]
                checks[obj]=float(np.max(np.abs(np.array(row['initial'][obj])[:2]*100-want)))
            row['pose_error_cm']=checks
            if max(checks.values())>.001:raise RuntimeError('explicit reset pose mismatch')
            # Geometry rows remain separate from positional IK evidence.
            table_lo=np.array([-42.450020474,-120.90002076]);table_hi=np.array([78.450021905,120.90002076])
            ok=True
            for obj in ('box','plate'):
                if obj not in row['initial']:continue
                b=np.array(g['objects'][obj]['local_bounds'])+selected[obj]
                ok &= bool(np.all(b[0]>=table_lo+3) and np.all(b[1]<=table_hi-3))
            if 'plate' in row['initial']:
                bb=np.array(g['objects']['box']['local_bounds'])+selected['box']
                pb=np.array(g['objects']['plate']['local_bounds'])+selected['plate']
                separation=np.maximum(np.maximum(bb[0]-pb[1],pb[0]-bb[1]),0)
                row['box_plate_clearance_cm']=float(np.linalg.norm(separation))
                row['clearance_method']='conservative distance between full-sweep AABBs'
                ok &= row['box_plate_clearance_cm']>=3
            if 'apple' in row['initial']:
                b=np.array(g['objects']['apple_local']['support_bounds'])
                ok &= bool(np.all(selected['apple_local']>=b[0]) and np.all(selected['apple_local']<=b[1]))
            row['geometry_pass']=bool(ok)
            report['points'].append(row);flush()
            if not ok:continue
            if args.stage in ('open','long'):
                for side,link in [('left','link_0'),('right','link_1')]:
                    c=chain(e,side)
                    targets=[(np.array(t['local_xyz_cm'])+np.r_[selected['box'],0])/100 for t in g['tab_paths'][link]]
                    row['ik'][side+'_tab']=ik(c,targets)
            if 'apple' in row['initial']:
                c=chain(e,'right');a=np.array(row['initial']['apple'][:3]);plate=np.array(row['initial']['plate'][:3])
                targets=[a+[0,0,.07],a,a+[0,0,.16],plate+[0,0,.18],plate+[0,0,.07]]
                row['ik']['right_transfer']=ik(c,targets)
            before=snapshot(e)
            row['box_qpos_before_hold']=array(e.box.qpos[0]).tolist()
            action=hold_action(env)
            for _ in range(20):env.step(action)
            row['after_hold']=snapshot(e)
            row['box_qpos_after_hold']=array(e.box.qpos[0]).tolist()
            row['hold_displacement_m']={obj:float(np.linalg.norm(np.array(pose[:3])-np.array(before[obj][:3]))) for obj,pose in row['after_hold'].items()}
            row['success_after_hold']=bool(e.evaluate()['success'][0])
            row['all_position_ik_pass']=all(v['positional_ik_pass'] for v in row['ik'].values())
            flush();print(point_id, row['all_position_ik_pass'],flush=True)
        report['status']='completed_prefilter_only';flush()
    except Exception as exc:
        report.update(status='failed',error=repr(exc));flush();raise
    finally:
        if env is not None:env.close()


if __name__=='__main__':main()
