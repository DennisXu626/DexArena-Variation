"""Select same-layout successful actions without erasing original failed reports."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import numpy as np
from summarize_table_xy import physically_passed


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser();p.add_argument('--stage',choices=('pick','dump'),required=True)
    p.add_argument('--plan',type=Path,required=True);p.add_argument('--report',type=Path,action='append',required=True)
    p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    expected=[row for row in json.loads(args.plan.read_text())['points'] if args.stage in row['stages']]
    ids={row['id'] for row in expected};chosen={};failures={};requests={};manifest=None;identity=None;first=None
    inputs={}
    for path in args.report:
        data=json.loads(path.read_text())
        if data.get('status')!='completed' or data.get('stage')!=args.stage:
            raise ValueError('incomplete report or stage mismatch: '+str(path))
        if first is None:first=data
        if manifest is None:manifest=data['source_sha256']
        if manifest!=data['source_sha256']:raise ValueError('task/robot/physics source changed')
        current=(data['recorded_meta']['identity_manifest']['robot_uids'],data['recorded_meta']['control_mode'])
        if identity is None:identity=current
        if current!=identity:raise ValueError('robot or controller mismatch')
        inputs[str(path)]=digest(path)
        for row in data['points']:
            ident=row['id']
            if ident not in ids:continue
            if ident in requests:
                if not all(np.allclose(requests[ident][key],row['requested'][key],rtol=0,atol=1e-8)
                           for key in ('pan_xy','bin_xy','debris_xy')):
                    raise ValueError('same ID has different requested layout: '+ident)
            else:requests[ident]=row['requested']
            if ident in chosen:continue
            if not physically_passed(row,args.stage) or row.get('max_pose_error_m',float('inf'))>.005:
                failures[ident]=row;continue
            actions=path.parent/(ident+'.npz')
            if not actions.exists():raise ValueError('missing executed actions: '+str(actions))
            selected=dict(row);selected['evidence_origin']={'report':str(path),'sha256':inputs[str(path)],
                'source_recording':data.get('source','mixed measured action bank'),
                'checker_sha256':data.get('checker_sha256',data.get('assembler_sha256')),
                'previous_origin':row.get('evidence_origin'),
                'action_file':str(actions),'action_file_sha256':digest(actions)}
            shutil.copyfile(actions,args.output/actions.name)
            trace=path.parent/(ident+'_trace.json')
            if trace.exists():shutil.copyfile(trace,args.output/trace.name)
            chosen[ident]=selected
    result={key:first[key] for key in ('backend','num_envs','software','recorded_meta')}
    result.update(status='completed',stage=args.stage,source_sha256=manifest,
        mode='same-layout action bank; inspect per-row evidence origin for actual executed generator',
        points=[chosen.get(row['id'],failures.get(row['id'],{'id':row['id'],'status':'missing','task_success':False})) for row in expected],
        input_report_sha256=inputs,plan_sha256=digest(args.plan),
        assembler_sha256=digest(Path(__file__)),fresh_scene_per_point=True,
        passed=len(chosen),expected=len(expected),unresolved_ids=sorted(ids-set(chosen)))
    (args.output/'report.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({key:result[key] for key in ('stage','passed','expected','unresolved_ids')}))


if __name__=='__main__':main()
