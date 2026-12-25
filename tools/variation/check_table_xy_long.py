"""Continuous Pick->Dump from one native reset; no middle state restoration."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import time
import numpy as np
from table_xy_common import (TASKS,array,configure,physical_state,software,source_manifest,tool_manifest)
from table_xy_layout import install_layout


def main():
    p=argparse.ArgumentParser();p.add_argument('--pick-root',type=Path,required=True)
    p.add_argument('--dump-root',type=Path,required=True);p.add_argument('--plan',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--dump-native-id',default='native_fixed')
    p.add_argument('--only-id');p.add_argument('--repeat-dump',type=int,default=1)
    p.add_argument('--adapt-dump-start',action='store_true')
    args=p.parse_args();args.output.mkdir(parents=True,exist_ok=False);configure()
    pick=json.loads((args.pick_root/'report.json').read_text());dump=json.loads((args.dump_root/'report.json').read_text())
    plan=json.loads(args.plan.read_text());expected={p['id']:p for p in plan['points'] if 'pick' in p['stages'] and p.get('long_validate',True)}
    dr={v['id']:v for v in dump['points']};report={'status':'running','backend':'physx_cpu','num_envs':1,
        'job':os.getenv('SLURM_JOB_ID'),'source_sha256':source_manifest(),'tool_sha256':tool_manifest(),'software':software(),
        'checker_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'plan_sha256':hashlib.sha256(args.plan.read_bytes()).hexdigest(),'points':[],
        'fresh_scene_per_point':True,'bridge':'10-step hand release + 50-step joint return + 10-step hold',
        'short_report_sha256':{key:hashlib.sha256((root/'report.json').read_bytes()).hexdigest()
            for key,root in [('pick',args.pick_root),('dump',args.dump_root)]}}
    def flush():(args.output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    flush();import gymnasium as gym;import torch
    for row in pick['points']:
        ident=row['id']
        if ident not in expected or (args.only_id and ident!=args.only_id):continue
        dump_id=ident if ident in dr else args.dump_native_id;drow=dr.get(dump_id)
        result={'id':ident,'object':row.get('object'),'offset_cm':row.get('offset_cm',[0,0]),
            'requested':row.get('requested'),'status':'pending','task_success':False,'dump_action_id':dump_id}
        report['points'].append(result);flush()
        if not row.get('task_success') or not drow or not drow.get('task_success'):
            result.update(status='not_attempted',reason='Short action requires repair');flush();continue
        # A native dump may be reused only when pan/bin requested layouts match.
        for key in ('pan_xy','bin_xy'):
            if not np.allclose(row['requested'][key],drow['requested'][key],rtol=0,atol=1e-8):
                raise ValueError('dump action layout mismatch for '+ident+' '+key)
        env=None
        try:
            env=gym.make(TASKS['long'],num_envs=1,sim_backend='physx_cpu',obs_mode='state',render_mode=None,
                robot_init_qpos_noise=0,control_mode=pick['recorded_meta']['control_mode'])
            request=row['requested'];install_layout(env,pan_xy=request['pan_xy'],bin_xy=request['bin_xy'],
                debris_xy=request['debris_xy'],case_id=ident)
            env.reset(seed=7,options={'reconfigure':True});e=env.unwrapped
            home=array(e.agent.robot.qpos[0]).copy();result['initial']=physical_state(e)
            picking=np.load(args.pick_root/(ident+'.npz'))['actions']
            dumping=np.load(args.dump_root/(dump_id+'.npz'))['actions']
            result['action_sha256']={name:hashlib.sha256(value.tobytes()).hexdigest()
                                    for name,value in [('pick',picking),('dump',dumping)]}
            ever=False;step=0;start=time.monotonic();trace=[]
            def act(action):
                nonlocal ever,step
                _,_,_,_,info=env.step(torch.as_tensor(action,dtype=torch.float32,device=e.device)[None])
                ever|=bool(info['success'][0]);step+=1
                trace.append({'step':step,'pan':array(e.pan.pose.raw_pose[0]).tolist(),
                    'debris':[array(actor.pose.p[0]).tolist() for actor in e.debris],
                    'n_in_pan':float(info['n_in_pan'][0]),'n_in_bin':float(info['n_in_bin'][0]),
                    'success':bool(info['success'][0])})
                return info
            result['status']='picking';flush()
            for action in picking:info=act(action)
            result['after_pick']=physical_state(e)
            if not bool(e.f_picked[0]):
                result.update(status='completed',reason='Pick did not complete with native Long evaluator',
                    final_success=False,final_state=physical_state(e));flush();continue
            result['status']='bridging';flush()
            current=picking[-1].copy();released=current.copy();released[7:]=0
            for k in range(10):info=act(current+(released-current)*(k+1)/10)
            for k in range(50):info=act(released+(home-released)*(k+1)/50)
            for _ in range(10):info=act(home)
            result['after_bridge']=physical_state(e);result['status']='dumping';flush()
            if args.adapt_dump_start:
                from scipy.spatial.transform import Rotation
                from table_xy_kinematics import chain,forward,solve
                source_pan=np.array(drow['initial']['actors']['pan'])
                actual_pan=np.array(result['after_bridge']['actors']['pan'])
                bin_position=np.array(result['after_bridge']['actors']['bin'][:3])
                turn=Rotation.from_quat(actual_pan[[4,5,6,3]])*Rotation.from_quat(source_pan[[4,5,6,3]]).inv()
                trace_path=args.dump_root/(dump_id+'_trace.json')
                source_trace=json.loads(trace_path.read_text())
                pan_track=np.array([entry['pan'] for entry in source_trace])
                tilted=np.arccos(np.clip(1-2*(pan_track[:,4]**2+pan_track[:,5]**2),-1,1))
                elevated=np.flatnonzero((pan_track[:,2]>.26)&(np.linalg.norm(pan_track[:,:2]-bin_position[:2],axis=1)<.25))
                peak=int(elevated[np.argmax(tilted[elevated])])
                displacement=pan_track[peak,:2]-source_pan[:2]
                c=chain(e);adapted=dumping.copy();errors=[];previous=None;last=None
                for t,action in enumerate(dumping):
                    ref=action[:7].astype(float);pts=forward(c,ref)[0]
                    tracked=pan_track[min(t,len(pan_track)-1),:2]
                    w=float(np.clip(np.dot(tracked-source_pan[:2],displacement)/np.dot(displacement,displacement),0,1));w=w*w*(3-2*w)
                    goal=(1-w)*(turn.apply(pts-source_pan[:3])+actual_pan[:3])+w*(turn.apply(pts-bin_position)+bin_position)
                    goal=pts+(goal-pts)*min(1.,(t+1)/15)
                    seed=ref if previous is None else previous+ref-last
                    q,error=solve(c,goal,seed);adapted[t,:7]=q;errors.append(error);previous=q;last=ref
                dumping=adapted
                result['handoff_adaptation']={'source_pan_pose':source_pan.tolist(),'observed_pan_pose':actual_pan.tolist(),
                    'max_pose_error_m':max(errors),'executed_dump_action_sha256':hashlib.sha256(dumping.tobytes()).hexdigest(),
                    'method':'retarget controller commands to observed pan pose; objects and task state are untouched'}
                flush()
            for action in dumping:
                for _ in range(args.repeat_dump):info=act(action)
            result.update(status='completed',task_success=ever,final_success=bool(info['success'][0]),steps=step,
                seconds=time.monotonic()-start,final_state=physical_state(e),
                final_predicates={k:array(v).tolist() for k,v in info.items() if torch.is_tensor(v) and v.numel()<12})
            (args.output/(ident+'_trace.json')).write_text(json.dumps(trace)+'\n')
            print(ident,ever,result['final_predicates'].get('n_on_bin_floor'),flush=True)
        except Exception as exc:
            result.update(status='failed',error=repr(exc));print(ident,repr(exc),flush=True)
        finally:
            if env is not None:env.close()
            flush()
    report['status']='completed';flush()


if __name__=='__main__':main()
