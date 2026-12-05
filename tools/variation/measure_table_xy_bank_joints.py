"""Replay successful source controls from native reset and record achieved joints.

This is an additional measurement; it neither restores teacher states nor edits
objects during rollout. The replay must pass the physical final predicates.
"""
import argparse,hashlib,json,os,time
from pathlib import Path
import numpy as np
from table_xy_common import TASKS,array,configure,physical_state,software,source_manifest,tool_manifest
from table_xy_layout import install_layout
from summarize_table_xy import physically_passed


def main():
 p=argparse.ArgumentParser();p.add_argument('--bank',type=Path,required=True);p.add_argument('--joint-plan',type=Path,required=True);p.add_argument('--object-index',type=int,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 a.output.mkdir(parents=True,exist_ok=False);configure()
 source=json.loads((a.bank/'report.json').read_text());plan=json.loads(a.joint_plan.read_text())
 wants=[np.array(v['layout']['debris_xy'][a.object_index]) for v in plan['points']]
 selected=[v for v in source['points'] if physically_passed(v,'pick') and any(np.max(np.abs(np.array(v['requested']['debris_xy'][a.object_index])-w))<1e-6 for w in wants)]
 report={'status':'running','stage':'pick','backend':'physx_cpu','num_envs':1,'fresh_scene_per_point':True,'source_sha256':source_manifest(),'software':software(),'tool_sha256':tool_manifest(),'job':os.getenv('SLURM_JOB_ID'),'recorded_meta':source['recorded_meta'],'source':source.get('source'),'replayed_bank':str(a.bank),'replayed_bank_sha256':hashlib.sha256((a.bank/'report.json').read_bytes()).hexdigest(),'points':[]}
 def flush():(a.output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
 flush();import gymnasium as gym;import torch
 for item in selected:
  env=None;row={k:item[k] for k in ('id','object','offset_cm','requested') if k in item};report['points'].append(row)
  try:
   env=gym.make(TASKS['pick'],num_envs=1,sim_backend='physx_cpu',obs_mode='state',render_mode=None,robot_init_qpos_noise=0,control_mode=source['recorded_meta']['control_mode'])
   e=env.unwrapped;r=item['requested'];install_layout(env,pan_xy=r['pan_xy'],bin_xy=r['bin_xy'],debris_xy=r['debris_xy'],case_id=item['id']);env.reset(seed=7,options={'reconfigure':True})
   row.update(status='rolling_out',initial=physical_state(e),max_pose_error_m=item.get('max_pose_error_m',0));actions=np.load(a.bank/(item['id']+'.npz'))['actions'];trace=[];ever=False;start=time.monotonic()
   for t,action in enumerate(actions):
    *_,info=env.step(torch.as_tensor(action,dtype=torch.float32,device=e.device)[None]);ever|=bool(info['success'][0])
    trace.append({'step':t+1,'pan':array(e.pan.pose.raw_pose[0]).tolist(),'debris':[array(v.pose.p[0]).tolist() for v in e.debris],'robot_qpos':array(e.agent.robot.qpos[0]).tolist(),'palm':array(e.agent.palm_link.pose.raw_pose[0]).tolist(),'n_in_pan':float(info['n_in_pan'][0]),'n_in_bin':float(info['n_in_bin'][0]),'success':bool(info['success'][0])})
   row.update(status='completed',task_success=ever,final_success=bool(info['success'][0]),steps=len(actions),seconds=time.monotonic()-start,final_state=physical_state(e),action_sha256=hashlib.sha256(actions.tobytes()).hexdigest(),final_predicates={k:array(v).tolist() for k,v in info.items() if torch.is_tensor(v) and v.numel()<12})
   np.savez_compressed(a.output/(item['id']+'.npz'),actions=actions);(a.output/(item['id']+'_trace.json')).write_text(json.dumps(trace)+'\n');print(item['id'],physically_passed(row,'pick'),flush=True)
  except Exception as exc:row.update(status='failed',error=repr(exc));print(item['id'],repr(exc),flush=True)
  finally:
   if env is not None:env.close()
   flush()
 report['status']='completed';flush()
if __name__=='__main__':main()
