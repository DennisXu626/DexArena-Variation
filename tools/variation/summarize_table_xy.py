"""Summarize finite rollout records; never promote IK or partial runs to success."""
import argparse
import json
from pathlib import Path


def physically_passed(row, stage):
    if row.get('status')!='completed' or not row.get('task_success') or not row.get('final_success'):
        return False
    pred=row.get('final_predicates',{})
    if stage=='pick':
        return pred.get('n_in_pan',[0])[0]>=3 and not pred.get('debris_held',[True])[0]
    return pred.get('n_on_bin_floor',[0])[0]>=3 and pred.get('all_in_bin',[False])[0]


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);args=p.parse_args()
    for path in sorted(args.root.glob('**/report.json')):
        if 'inputs' in path.parts:continue
        report=json.loads(path.read_text());points=report.get('points',[])
        if not points:continue
        stage=report.get('stage','long' if 'long' in path.parent.name else 'mixed')
        print(json.dumps({'report':str(path.relative_to(args.root)),'status':report.get('status'),
            'stage':stage,'rows':len(points),'completed':sum(row.get('status')=='completed' for row in points),
            'passed':sum(physically_passed(row,stage) for row in points),
            'failed_ids':[row['id'] for row in points if row.get('status')=='completed' and not physically_passed(row,stage)]}))


if __name__=='__main__':main()
