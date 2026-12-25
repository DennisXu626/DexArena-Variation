"""Emit only same-layout unresolved points for another action proposal."""
import argparse,json
from pathlib import Path
from summarize_table_xy import physically_passed

def main():
    p=argparse.ArgumentParser();p.add_argument('--plan',type=Path,required=True)
    p.add_argument('--stage',required=True);p.add_argument('--report',type=Path,action='append',default=[])
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();passed=set()
    for path in a.report:
        data=json.loads(path.read_text())
        if data.get('status')!='completed':raise ValueError('incomplete report '+str(path))
        passed.update(row['id'] for row in data['points'] if physically_passed(row,a.stage) and
            (row.get('handoff_adaptation',{}).get('max_pose_error_m',0)<=.005 if a.stage=='long' else row.get('max_pose_error_m',1)<=.005))
    data=json.loads(a.plan.read_text());data['points']=[row for row in data['points'] if
        (a.stage in row['stages'] if a.stage!='long' else 'pick' in row['stages'] and row.get('long_validate',True)) and row['id'] not in passed]
    a.output.write_text(json.dumps(data,indent=2)+'\n');print(len(data['points']))

if __name__=='__main__':main()
