"""Summarize Package XY evidence without upgrading prefilters to task success."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def main():
    p=argparse.ArgumentParser();p.add_argument('--input',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    rows=[];stages={}
    for stage in ('open','extract','long'):
        source=args.input/stage/'report.json'
        if not source.exists():continue
        r=json.loads(source.read_text());stages[stage]=r['status']
        for pt in r['points']:
            ik=pt.get('ik',{})
            row={'stage':stage,'id':pt['id'],'object':pt['object'],
                 'x_cm':pt['request_cm'][0],'y_cm':pt['request_cm'][1],
                 'geometry_pass':pt.get('geometry_pass'),
                 'position_ik_pass':pt.get('all_position_ik_pass'),
                 'max_ik_error_m':max((v['max_error_m'] for v in ik.values()),default=None),
                 'hold_max_displacement_m':max(pt.get('hold_displacement_m',{}).values(),default=None),
                 'task_manipulation_success':pt.get('task_manipulation_success','not_attempted')}
            rows.append(row)
    if rows:
        with (args.output/'POINTS.csv').open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    panels=[(stage,obj) for stage in ('open','extract','long') for obj in ('box','plate','apple_local')
            if any(r['stage']==stage and r['object']==obj for r in rows)]
    if not panels:panels=[('open','box')]
    cols=min(3,len(panels));nrows=(len(panels)+cols-1)//cols
    fig,axs=plt.subplots(nrows,cols,figsize=(6*cols,5*nrows),squeeze=False)
    axes={(stage,obj):axs.flat[k] for k,(stage,obj) in enumerate(panels)}
    for unused in list(axs.flat)[len(panels):]:unused.set_visible(False)
    for i,stage in enumerate(('open','extract','long')):
        for j,obj in enumerate(('box','plate','apple_local')):
            if (stage,obj) not in axes:continue
            ax=axes[stage,obj];rr=[r for r in rows if r['stage']==stage and r['object']==obj]
            for r in rr:
                color='#208b8b' if r['position_ik_pass'] else '#d65b52' if r['geometry_pass'] else '#888888'
                if r['position_ik_pass'] is None and r['geometry_pass']:color='#e3ab36'
                ax.scatter(r['x_cm'],r['y_cm'],c=color,s=42)
            ax.set_title(stage+' / '+obj);ax.set_xlabel('X (cm)');ax.set_ylabel('Y (cm)')
            ax.set_aspect('equal',adjustable='datalim');ax.grid(alpha=.25)
    fig.suptitle('Fixed yaw XY exploration: teal=position IK pass; red=IK fail\n'
                 'grey=geometry excluded; amber=incomplete. No task-feasible region certified.')
    fig.tight_layout(rect=(0,0,1,.93));fig.savefig(args.output/'PREFILTER.png',dpi=150);plt.close(fig)
    result={'stage_status':stages,'points':len(rows),
            'position_ik_pass':sum(r['position_ik_pass'] is True for r in rows),
            'geometry_excluded':sum(r['geometry_pass'] is False for r in rows),
            'task_success_tested':0,'final_polygon':None,'final_rectangle':None,
            'reason':'Task actions and collision-free paths have not been validated. IK failure alone must not shrink the final domain.'}
    (args.output/'SUMMARY.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))


if __name__=='__main__':main()
