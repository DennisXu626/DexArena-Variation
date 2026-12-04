"""Rank recorded references by grasp-pose IK and joint-limit margin at one case."""
import argparse
import json
from pathlib import Path
import pickle
import sys
import numpy as np
import gymnasium as gym
from scipy.spatial.transform import Rotation
sys.path.insert(0,str(Path.cwd()))
from check_package_xy import TASKS,array,chain
from retarget_package_xy import shifted_arm,pose_kinematics
from tasks.package_opening import package_opening_long as package


def main():
    p=argparse.ArgumentParser();p.add_argument('--plan',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    pt=json.loads(args.plan.read_text())['points'][0];l=pt['layout_overrides_cm']
    target=(np.array(l['box_xy'])+np.array(l['apple_local_xy']))/100
    root=Path('/mnt/ceph2/DexArena/data/sharpa')/TASKS['extract']/'replay'
    assets=Path('/mnt/ceph2/DexArena/assets/task_object_meshes/package_opening')
    package.PACKAGE_URDF_PATH=assets/'package/mobility.urdf'
    package.ROBOCASA_OBJECT_DIR=assets/'robocasa/objects/objaverse'
    env=gym.make(TASKS['extract'],num_envs=1,sim_backend='physx_cpu',obs_mode='state',render_mode=None,robot_init_qpos_noise=0)
    candidates=[];errors=[]
    try:
        env.reset(seed=7);e=env.unwrapped;c=chain(e,'right');palm=array(e.agent.palm_link.pose.raw_pose[0])
        c['tips']=np.array([[0,0,0],[.08,0,0],[0,.08,0]])@Rotation.from_quat(palm[[4,5,6,3]]).as_matrix().T+palm[:3]
        dof=e.agent.robot.qpos.shape[-1];base=array(e.agent.robot.pose.raw_pose[0])
        for d in sorted(root.glob('source_*')):
            meta=json.loads((d/'meta.json').read_text())
            if not meta.get('final_success') or meta['num_actions']>470:continue
            if meta['identity_manifest'].get('robot_uids')!=str(e.robot_uids):continue
            try:
                raw=pickle.loads((d/'raw_states.pkl').read_bytes());actors=raw[0]['actors']
                ak='apple' if 'apple' in actors else next(k for k in actors if str(k).startswith('apple'))
                app=np.array([np.asarray(v['actors'][ak]).reshape(-1,13)[0,:3] for v in raw])
                lifted=np.flatnonzero(app[:,2]>app[0,2]+.015)
                if not len(lifted):continue
                t=int(lifted[0]);state=next(np.asarray(v).reshape(-1,13+2*dof)[0] for v in raw[t]['articulations'].values()
                    if not isinstance(v,dict) and np.asarray(v).shape[-1]==13+2*dof)
                if np.max(np.abs(state[:7]-base))>1e-4:continue
                ref=state[13:13+dof][c['ids']].astype(float);delta=np.r_[target-app[0,:2],0.]
                q,err=shifted_arm(c,ref,delta,ref)
                margin=float(np.minimum(q-c['limits'][:,0],c['limits'][:,1]-q).min())
                palm_target=pose_kinematics(c,ref)[0][0]+delta
                candidates.append({'name':d.name,'steps':meta['num_actions'],'grasp_frame':t,
                    'pose_error_m':err,'minimum_joint_margin_rad':margin,'palm_target_xyz':palm_target.tolist()})
            except Exception as exc:errors.append({'name':d.name,'error':repr(exc)})
    finally:env.close()
    candidates.sort(key=lambda v:(v['pose_error_m']>.003,-v['minimum_joint_margin_rad'],v['pose_error_m'],v['steps']))
    report={'status':'ranked_for_physical_testing_not_success_proof','target_apple_xy_m':target.tolist(),'candidates':candidates,'errors':errors}
    args.output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'eligible':len(candidates),'best':candidates[:3]}))
    if not candidates:raise SystemExit(1)


if __name__=='__main__':main()
