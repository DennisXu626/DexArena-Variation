"""Build a verification view retaining immutable same-layout source hashes."""
import argparse,csv,hashlib,json,subprocess,sys
from pathlib import Path
import numpy as np
from summarize_table_xy import physically_passed

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser();p.add_argument('--plan',type=Path,required=True)
    p.add_argument('--initialization',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    for stage in ('pick','dump','long'):p.add_argument('--'+stage,type=Path,action='append',required=True)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False);manifest=None;table=[]
    for stage in ('pick','dump','long'):
        rows={};sources={};software=None
        for root in getattr(a,stage):
            path=root/'report.json';data=json.loads(path.read_text())
            if data.get('status')!='completed' or not data.get('fresh_scene_per_point'):
                raise ValueError('incomplete/nonfresh input '+str(path))
            if manifest is None:manifest=data['source_sha256'];software=data['software']
            if manifest!=data['source_sha256']:raise ValueError('task/robot/physics source mismatch')
            software=data['software'];sources[str(path)]=digest(path)
            for row in data['points']:
                ident=row['id'];old=rows.get(ident)
                if old and old.get('requested') and row.get('requested'):
                    for key in ('pan_xy','bin_xy','debris_xy'):
                        if not np.allclose(old['requested'][key],row['requested'][key],rtol=0,atol=1e-8):
                            raise ValueError('repair changed layout '+ident)
                good=physically_passed(row,stage)
                if stage=='long' and row.get('handoff_adaptation',{}).get('max_pose_error_m',0)>.005:good=False
                if old and (physically_passed(old,stage) or not good):continue
                selected=dict(row);selected['verification_origin']={'report':str(path),'sha256':sources[str(path)]}
                rows[ident]=selected
        report={'status':'completed','backend':'physx_cpu','num_envs':1,'software':software,
                'source_sha256':manifest,'fresh_scene_per_point':True,'points':list(rows.values()),
                'input_report_sha256':sources,'note':'verification view; original and failed reports retained'}
        target=a.output/stage;target.mkdir();(target/'report.json').write_text(json.dumps(report,indent=2)+'\n')
        for row in rows.values():table.append({'stage':stage,'id':row['id'],'status':row.get('status'),
            'physical_success':physically_passed(row,stage),'requested':json.dumps(row.get('requested',{})),
            'source_report':row['verification_origin']['report'],'source_sha256':row['verification_origin']['sha256']})
    with (a.output/'POINTS.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(table[0]));writer.writeheader();writer.writerows(table)
    subprocess.run([sys.executable,str(Path(__file__).with_name('validate_table_xy_evidence.py')),
        '--root',str(a.output),'--plan',str(a.plan),'--initialization',str(a.initialization),
        '--output',str(a.output/'VALIDATION_SUMMARY.json')],check=True)

if __name__=='__main__':main()
