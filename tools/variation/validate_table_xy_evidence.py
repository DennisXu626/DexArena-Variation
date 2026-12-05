"""Independently verify finite Table XY task coverage and actual initialization."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from summarize_table_xy import physically_passed


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True)
    p.add_argument('--plan',type=Path,required=True);p.add_argument('--initialization',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    plan=json.loads(args.plan.read_text());initialization=json.loads(args.initialization.read_text())
    reference=np.array(initialization['stages']['pick'][0]['initial']['robot_qpos'])
    native_actors=initialization['stages']['pick'][0]['initial']['actors']
    native_debris=np.array([native_actors[f'debris_{i}'][:2] for i in range(1,4)])
    result={'status':'verified','plan_sha256':hashlib.sha256(args.plan.read_bytes()).hexdigest(),
        'scope':'finite planned Short points and explicitly selected continuous Long points, not a continuum proof',
        'stages':{},'failures':[]}
    manifest=None
    for stage in ('pick','dump','long'):
        path=args.root/stage/'report.json';report=json.loads(path.read_text());rows={v['id']:v for v in report['points']}
        expected=[pt for pt in plan['points'] if (stage in pt['stages'] if stage!='long'
                    else 'pick' in pt['stages'] and pt.get('long_validate',True))]
        summary={'expected':len(expected),'passed':0,'report_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
        result['stages'][stage]=summary
        if report.get('status')!='completed':result['failures'].append({'stage':stage,'reason':'report incomplete'})
        if not report.get('fresh_scene_per_point'):result['failures'].append({'stage':stage,'reason':'scene not fresh'})
        if manifest is None:manifest=report['source_sha256']
        if manifest!=report['source_sha256']:result['failures'].append({'stage':stage,'reason':'task/robot/physics source mismatch'})
        for pt in expected:
            row=rows.get(pt['id']);issues=[]
            if row is None:issues.append('missing point')
            else:
                if not physically_passed(row,stage):issues.append('native task and physical final predicates did not pass')
                if row.get('handoff_adaptation',{}).get('max_pose_error_m',0)>.005:
                    issues.append('handoff retarget pose error exceeds conservative 5mm guard')
                request=row.get('requested',{});state=row.get('initial',{});actors=state.get('actors',{})
                if request.get('units')!='m' or request.get('yaw_offset_rad')!=0:issues.append('layout units/yaw metadata mismatch')
                pan=np.array([-.12,-.52]);bin_xy=np.array([-.12,.04]);debris=native_debris.copy()
                obj=pt.get('object');offset=np.array(pt.get('offset_cm',[0,0]))/100
                if obj=='pan':pan+=offset
                elif obj=='bin':bin_xy+=offset
                elif obj and obj.startswith('debris_'):debris[int(obj.split('_')[1])-1]+=offset
                override=pt.get('layout',{})
                intended={'pan_xy':override.get('pan_xy',pan),'bin_xy':override.get('bin_xy',bin_xy),
                          'debris_xy':override.get('debris_xy',debris)}
                for key,want in intended.items():
                    if key not in request or not np.allclose(request[key],want,rtol=0,atol=1e-7):
                        issues.append('requested '+key+' differs from the fixed validation plan')
                for name,key in (('pan','pan_xy'),('bin','bin_xy')):
                    if name not in actors or key not in request or np.max(np.abs(np.array(actors[name][:2])-request[key]))>1e-6:
                        issues.append(name+' actual initialization differs from request')
                if stage!='dump':
                    for i,want in enumerate(request.get('debris_xy',[])):
                        actual=actors.get(f'debris_{i+1}')
                        if actual is None or np.max(np.abs(np.array(actual[:2])-want))>1e-6:issues.append('loose debris initial XY mismatch')
                else:
                    floor=state.get('pan_floor_local',{});pan=np.array(actors.get('pan',[0]*7))
                    for i in range(1,4):
                        actual=np.array(actors.get(f'debris_{i}',[float('inf')]*7))
                        local=actual[:3]-pan[:3]  # Native fixed root orientation is identity.
                        if not floor or not (floor['x'][0]-1e-6<=local[0]<=floor['x'][1]+1e-6 and
                            floor['y'][0]*.75-1e-6<=local[1]<=floor['y'][1]*.75+1e-6):
                            issues.append('loaded debris outside native pan-local placement')
                for name,pose in actors.items():
                    q=np.array(pose[3:]);err=min(np.linalg.norm(q-[1,0,0,0]),np.linalg.norm(q+[1,0,0,0]))
                    if err>1e-6:issues.append(name+' initial orientation not fixed at built frame')
                if np.max(np.abs(np.array(state.get('robot_qpos',np.ones_like(reference)*100))-reference))>1e-6:
                    issues.append('native robot initial state differs')
                if stage!='long' and row.get('max_pose_error_m',float('inf'))>.005:issues.append('retarget pose error exceeds conservative 5mm guard')
            if issues:result['failures'].append({'stage':stage,'id':pt['id'],'issues':issues})
            else:summary['passed']+=1
    if result['failures']:result['status']='needs_repair'
    args.output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
    if result['status']!='verified':raise SystemExit(1)


if __name__=='__main__':main()
