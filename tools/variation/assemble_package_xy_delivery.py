"""Export metre-based regions and independently recheck repaired coverage.

Original failed reports remain immutable. A merged verification view records
the exact source of each replacement, requires equal requested layouts and
unchanged task sources/software, then runs the same strict evidence checker.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import numpy as np


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def descriptor(candidate,geometry,status='candidate'):
    output={'schema_version':1,'version':'package_opening_xy_v1','status':status,'units':'m',
        'scope':{'sim_backend':'physx_cpu','num_envs':1,'robot_init_qpos_noise':0,
            'object_yaw_offset_rad':0,'z_policy':'original task heights, no height variation',
            'robot_uids':{'open':'panda_dual_sharpa_hand_angled_mobile_base',
                'extract':'panda_sharpa_hand_right_angled_mobile_base','long':'panda_dual_sharpa_hand_angled_mobile_base'},
            'sampling_policy':'not supplied; finite validation point plans are not a sampling strategy'},
        'objects':{},'limits':['Finite simulation evidence, not a global physical maximum or continuum proof',
            'Real operability requires teleoperation; other robot builds/backends need their own validation']}
    native={'box':np.array(geometry['native_box']),'plate':np.array(geometry['native_plate']),'apple_local':np.zeros(2)}
    for name,rec in candidate['objects'].items():
        if rec.get('polygon') is None or rec.get('rectangle') is None:raise ValueError(name+' lacks both regions')
        offset=native[name];poly=(np.array(rec['polygon'])+offset)/100;rect=rec['rectangle']
        rv=(np.array(rect['vertices'])+offset)/100
        entry={'frame':'box_root_local' if name=='apple_local' else 'world',
            'nominal_xy':(offset/100).tolist(),
            'polygon':{'vertices':poly.tolist(),'edge_count':len(poly),'area_m2':rec['area_cm2']/10000,
                       'shape_kind':rec['shape_kind']},
            'rectangle':{'vertices':rv.tolist(),'x':[(v+offset[0])/100 for v in rect['x']],
                'y':[(v+offset[1])/100 for v in rect['y']],'area_m2':rect['area']/10000,
                'inward_margin_m':rect['inward_margin']/100,'margin_metric':rect.get('margin_metric','Euclidean halfplane distance')}}
        guard=rec.get('pose_quality_guard')
        if guard:entry['pose_quality_guard']={'excluded_corner_xy':((np.array(guard['excluded_offset_corner_cm'])+offset)/100).tolist(),
            'pose_error_m':guard['corner_pose_error_m'],'reason':guard['reason']}
        output['objects'][name]=entry
    output['parent_child_rule']='apple world XY = box world XY + apple_local XY; fixed object yaw offset is zero'
    return output


def same_layout(a,b):
    x=a.get('requested_xyz_m',{});y=b.get('requested_xyz_m',{})
    return bool(x) and set(x)==set(y) and all(np.max(np.abs(np.array(x[k])-np.array(y[k])))<=1e-8 for k in x)


def merge_and_verify(base,plan,repairs,output):
    output.mkdir(parents=True,exist_ok=False);replaced=[];flat=[]
    original_manifest=json.loads((base/'extract/report.json').read_text()).get('current_source_sha256')
    if not original_manifest:raise ValueError('original task/robot/physics source manifest required')
    for stage in ('open','extract','long'):
        path=base/stage/'report.json';report=json.loads(path.read_text());original_hash=digest(path)
        rows={r['id']:dict(r) for r in report['points']}
        for row in rows.values():row['evidence_origin']={'report':str(path),'sha256':original_hash,'repair':False}
        for repair in repairs:
            repair_path=repair/stage/'report.json'
            if not repair_path.exists():continue
            new=json.loads(repair_path.read_text())
            if new.get('status')!='completed' or new.get('software')!=report.get('software') or new.get('backend')!=report.get('backend'):raise ValueError('repair backend/software mismatch or incomplete: '+str(repair_path))
            fresh_key='fresh_scene_per_point' if stage=='long' else 'fresh_scene_per_native_point'
            if not new.get(fresh_key):raise ValueError('repair scene is not fresh: '+str(repair_path))
            if stage!='long' and new.get('source_meta',{}).get('robot_uids')!=report.get('source_meta',{}).get('robot_uids'):
                raise ValueError('repair changed robot build')
            repair_manifest=json.loads((repair/'extract/report.json').read_text()).get('current_source_sha256')
            if original_manifest!=repair_manifest:raise ValueError('task/robot/physics source changed during repair')
            for row in new['points']:
                old=rows.get(row['id'])
                if old is None or (old.get('task_success') and old.get('final_success')):continue
                if not row.get('task_success') or not row.get('final_success'):continue
                if not same_layout(old,row):raise ValueError('repair moved layout: '+row['id'])
                replacement=dict(row);replacement['evidence_origin']={'report':str(repair_path),'sha256':digest(repair_path),'repair':True,
                    'replaces_report':str(path),'replaces_sha256':original_hash}
                rows[row['id']]=replacement;record={'stage':stage,'id':row['id'],**replacement['evidence_origin']}
                old_actions=base/stage/(row['id']+'.npz');new_actions=repair/stage/(row['id']+'.npz')
                if stage=='extract' and old_actions.exists() and new_actions.exists():
                    a=np.load(old_actions)['actions'];b=np.load(new_actions)['actions']
                    record['original_steps']=len(a);record['repaired_steps']=len(b)
                    record['prefix_bitwise_identical']=len(b)>=len(a) and np.array_equal(a,b[:len(a)])
                    if len(b)>=len(a):record['prefix_max_difference_rad']=float(np.max(np.abs(a-b[:len(a)])))
                replaced.append(record)
        report['points']=list(rows.values());report['merge_note']='Verification view only; immutable original and repair reports retained with hashes'
        target=output/stage;target.mkdir()
        (target/'report.json').write_text(json.dumps(report,indent=2)+'\n')
        for row in report['points']:
            if row.get('object') is None:continue
            flat.append({'stage':stage,'id':row['id'],'object':row['object'],'status':row.get('status'),
                'task_success':row.get('task_success'),'final_success':row.get('final_success'),
                'offset_x_cm':row.get('offset_cm',[None,None])[0],'offset_y_cm':row.get('offset_cm',[None,None])[1],
                'initial_xyz_m':json.dumps(row.get('requested_xyz_m',{}),sort_keys=True),
                'source_report':row['evidence_origin']['report'],'repair':row['evidence_origin']['repair']})
    checker=Path(__file__).with_name('validate_package_xy_evidence.py')
    subprocess.run([sys.executable,str(checker),'--root',str(output),'--plan',str(plan),'--output',str(output/'VALIDATION_SUMMARY.json')],check=True)
    with (output/'POINTS.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(flat[0]));writer.writeheader();writer.writerows(flat)
    return {'summary':json.loads((output/'VALIDATION_SUMMARY.json').read_text()),'repairs':replaced,
            'checker_sha256':digest(checker),'plan':str(plan),'plan_sha256':digest(plan)}


def main():
    p=argparse.ArgumentParser();p.add_argument('--candidate',type=Path,required=True)
    p.add_argument('--geometry',type=Path,required=True);p.add_argument('--draft-output',type=Path)
    p.add_argument('--boundary-root',type=Path);p.add_argument('--boundary-plan',type=Path)
    p.add_argument('--boundary-repair',type=Path,action='append',default=[])
    p.add_argument('--joint-root',type=Path);p.add_argument('--joint-plan',type=Path)
    p.add_argument('--joint-repair',type=Path,action='append',default=[])
    p.add_argument('--asset-identity',type=Path);p.add_argument('--output',type=Path);args=p.parse_args()
    candidate=json.loads(args.candidate.read_text());geometry=json.loads(args.geometry.read_text())
    if args.draft_output:
        args.draft_output.write_text(json.dumps(descriptor(candidate,geometry),indent=2)+'\n');return
    if any(v is None for v in (args.boundary_root,args.boundary_plan,args.joint_root,args.joint_plan,args.asset_identity,args.output)):
        p.error('all final validation inputs required without --draft-output')
    if not json.loads(args.asset_identity.read_text()).get('all_match'):raise ValueError('runtime asset identities not verified')
    args.output.mkdir(parents=True,exist_ok=False)
    coverage={'boundary':merge_and_verify(args.boundary_root,args.boundary_plan,args.boundary_repair,args.output/'boundary'),
              'joint':merge_and_verify(args.joint_root,args.joint_plan,args.joint_repair,args.output/'joint')}
    data=descriptor(candidate,geometry,'simulation_verified_pending_teleoperation')
    data['evidence']={'coverage':coverage,'candidate_sha256':digest(args.candidate),'geometry_sha256':digest(args.geometry),
                      'runtime_asset_identity_sha256':digest(args.asset_identity),'assembler_sha256':digest(Path(__file__))}
    (args.output/'PACKAGE_OPENING_XY_V1.json').write_text(json.dumps(data,indent=2)+'\n')
    (args.output/'COVERAGE.json').write_text(json.dumps(coverage,indent=2)+'\n')
    print(json.dumps({'status':data['status'],'repairs':{k:len(v['repairs']) for k,v in coverage.items()}}))


if __name__=='__main__':main()
