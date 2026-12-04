"""Verify explicit native-reset reproduction, rejection and default restoration."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np
import gymnasium as gym
sys.path.insert(0,str(Path.cwd()))
from check_package_xy import TASKS,array
from package_xy_layout import install_layout,remove_layout
from tasks.package_opening import package_opening_long as package


def main():
    p=argparse.ArgumentParser();p.add_argument('--regions',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=False);data=json.loads(args.regions.read_text())
    assets=Path('/mnt/ceph2/DexArena/assets/task_object_meshes/package_opening')
    package.PACKAGE_URDF_PATH=assets/'package/mobility.urdf'
    package.ROBOCASA_OBJECT_DIR=assets/'robocasa/objects/objaverse'
    nominal={n:np.array(v['nominal_xy']) for n,v in data['objects'].items()}
    center={n:np.mean(v['rectangle']['vertices'],axis=0) for n,v in data['objects'].items()}
    corner={n:np.array(v['polygon']['vertices'][0]) for n,v in data['objects'].items()}
    report={'status':'running','num_envs':1,'stages':{}}
    for stage,task in TASKS.items():
        env=gym.make(task,num_envs=1,sim_backend='physx_cpu',obs_mode='state',render_mode=None,robot_init_qpos_noise=0)
        try:
            e=env.unwrapped;env.reset(seed=7,options={'reconfigure':True})
            robot=array(e.agent.robot.qpos).copy();table=array(e.table_scene.table.pose.raw_pose).copy()
            cfg=dict(vars(e.scene_config));native_method=e._randomize_layout.__func__
            rows=[]
            for label,layout,kind in [('native',nominal,'polygon'),('rectangle_center',center,'rectangle'),('polygon_corner',corner,'polygon')]:
                install_layout(env,box_xy=layout['box'],plate_xy=layout['plate'],apple_local_xy=layout['apple_local'],
                    regions=data,region=kind,case_id=label)
                _,info=env.reset(seed=7,options={'reconfigure':True})
                actual={n:array(getattr(e,n).pose.raw_pose[0]).tolist() for n in ('box','plate','apple') if hasattr(e,n)}
                expected={'box':layout['box'],'plate':layout['plate'],'apple':layout['box']+layout['apple_local']}
                errors={n:float(np.max(np.abs(np.array(v[:2])-expected[n]))) for n,v in actual.items()}
                assert max(errors.values())<1e-6
                assert np.max(np.abs(array(e.agent.robot.qpos)-robot))<1e-6
                assert np.max(np.abs(array(e.table_scene.table.pose.raw_pose)-table))<1e-6
                assert dict(vars(e.scene_config))==cfg
                assert int(e.task_evaluator.stage[0])==(1 if stage=='extract' else 0)
                assert not bool(info['success'][0])
                rows.append({'case':label,'actual':actual,'xy_error_m':errors,'robot_table_cfg_unchanged':True})
            before=dict(e._package_xy_explicit_layout)
            rejected=[]
            for label,kwargs in [('concave_notch',{'box_xy':[-.20,-.20],'region':'polygon'}),
                                 ('non_finite',{'box_xy':[float('nan'),0.],'region':'polygon'}),
                                 ('rectangle_overrun',{'box_xy':[data['objects']['box']['rectangle']['x'][1]+.001,center['box'][1]],'region':'rectangle'})]:
                try:install_layout(env,regions=data,**kwargs)
                except ValueError:rejected.append(label)
                else:raise AssertionError(label+' request was accepted')
                assert e._package_xy_explicit_layout==before
            remove_layout(env)
            assert e._randomize_layout.__func__ is native_method
            assert not getattr(e,'_package_xy_hook_installed',False)
            report['stages'][stage]={'cases':rows,'invalid_requests_rejected':rejected,'native_method_restored':True}
        finally:env.close()
        print(stage,'explicit reset/rejection/restoration passed',flush=True)
    report['status']='verified'
    (args.output/'report.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
