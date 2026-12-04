"""Verify finite planned Short coverage and representative continuous Long runs."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True)
    p.add_argument('--plan',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();plan=json.loads(args.plan.read_text());result={'status':'verified','stages':{},'failures':[],
        'plan_sha256':hashlib.sha256(args.plan.read_bytes()).hexdigest(),
        'scope':'All finite planned Short points; only explicitly selected Long representatives. Not a continuum or teleoperation proof.'}
    for stage in ('open','extract','long'):
        path=args.root/stage/'report.json';r=json.loads(path.read_text());rows={v['id']:v for v in r['points']}
        expected=[v for v in plan['points'] if (stage in v['stages'] if stage!='long' else 'extract' in v['stages'] and v.get('long_validate',True))]
        result['stages'][stage]={'expected':len(expected),'passed':0,'report_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
        if r['status']!='completed':result['failures'].append({'stage':stage,'reason':'report not completed'})
        for pt in expected:
            row=rows.get(pt['id']);issues=[]
            if row is None:issues.append('missing')
            else:
                if row.get('status')!='completed' or not row.get('task_success') or not row.get('final_success'):issues.append('task did not complete')
                if stage in ('extract','long') and row.get('status')=='completed':
                    pred=row.get('final_predicates',{})
                    distance=pred.get('plate_xy_dist',[float('inf')])[0]
                    if distance>=.05:issues.append('final apple is outside native 5cm plate radius')
                    for name in ('apple_height_correct','apple_stable','apple_released'):
                        if not pred.get(name,[False])[0]:issues.append('final '+name+' is false')
                if stage!='long':
                    if row.get('start_mode')!='native_reset':issues.append('not native-reset start')
                    if row.get('robot_recording_vs_reset_maxdiff_rad',1)>1e-6:issues.append('robot initial state differs')
                    if not r.get('fresh_scene_per_native_point'):issues.append('scene not fresh')
                    for obj,want in row.get('requested_xyz_m',{}).items():
                        actual=row.get('actual_initial_poses',{}).get(obj)
                        if actual is None or np.max(np.abs(np.array(actual[:3])-want))>1e-6:issues.append(obj+' initial position mismatch')
                        if actual is not None and min(np.linalg.norm(np.array(actual[3:])-[1,0,0,0]),np.linalg.norm(np.array(actual[3:])+[1,0,0,0]))>1e-6:issues.append(obj+' yaw not fixed')
                else:
                    if not r.get('fresh_scene_per_point'):issues.append('Long scene not fresh')
                    for obj,want in row.get('requested_xyz_m',{}).items():
                        actual=row.get('initial_poses',{}).get(obj)
                        if actual is None or np.max(np.abs(np.array(actual[:3])-want))>1e-6:issues.append(obj+' Long initial position mismatch')
                        if actual is not None and min(np.linalg.norm(np.array(actual[3:])-[1,0,0,0]),np.linalg.norm(np.array(actual[3:])+[1,0,0,0]))>1e-6:issues.append(obj+' Long yaw not fixed')
            if issues:result['failures'].append({'stage':stage,'id':pt['id'],'issues':issues})
            else:result['stages'][stage]['passed']+=1
    if result['failures']:result['status']='needs_repair'
    args.output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
    if result['status']!='verified':raise SystemExit(1)


if __name__=='__main__':main()
