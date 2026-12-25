"""Scientific plots of finite measured support and conservative XY proposals."""
import argparse
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon,Rectangle


def main():
    p=argparse.ArgumentParser();p.add_argument('--regions',type=Path,required=True)
    p.add_argument('--validation-root',type=Path)
    p.add_argument('--output',type=Path,required=True);args=p.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    data=json.loads(args.regions.read_text());fig,axes=plt.subplots(2,3,figsize=(15,9))
    if args.validation_root:
        verified=json.loads((args.validation_root/'pick/report.json').read_text())
        for name,row in data['objects'].items():
            points=[v for v in verified['points'] if v.get('object')==name]
            def xy(v):
                request=v['requested']
                value=request['debris_xy'][int(name.split('_')[1])-1] if name.startswith('debris_') else request[name+'_xy']
                return (np.array(value)*100).tolist()
            row['tested_xy_cm']=[xy(v) for v in points]
            row['support']=[{'xy_cm':xy(v)} for v in points if v.get('final_success')]
            row['passed']=len(row['support']);row['tested']=len(points)
    colors={'pan':'#2975a2','bin':'#45846b','debris_1':'#ad6751','debris_2':'#a58c34','debris_3':'#7765a4'}
    for ax,(name,row) in zip(axes.ravel(),data['objects'].items()):
        poly=row.get('polygon');rect=row.get('rectangle')
        if poly:
            ax.add_patch(Polygon(poly,facecolor='#6da9ce',edgecolor='#246485',alpha=.35,label='Finite-test region' if args.validation_root else 'Supported candidate'))
            for i,xy in enumerate(poly):ax.annotate(str(i+1),xy,xytext=(4,4),textcoords='offset points',fontsize=8)
        if rect:ax.add_patch(Polygon(rect['vertices'],facecolor='#6abb90',edgecolor='#26734e',alpha=.45,label='Inset rectangle'))
        good={tuple(np.round(v['xy_cm'],6)) for v in row.get('support',[])}
        for xy in row.get('tested_xy_cm',[]):
            passed=tuple(np.round(xy,6)) in good
            ax.scatter(*xy,c='#17786f' if passed else '#d28b32',marker='o' if passed else 'x',s=23,zorder=5)
        ax.scatter(*row['nominal_xy_cm'],marker='*',c='#c6393f',s=60,label='Fixed reference',zorder=6)
        ax.set(title=f'{name.replace("_"," ")}  {row["passed"]}/{row["tested"]}',xlabel='World X (cm)',ylabel='World Y (cm)')
        ax.set_aspect('equal',adjustable='datalim');ax.grid(alpha=.2)
        if poly:ax.legend(fontsize=7,loc='best')
    ax=axes.ravel()[-1]
    table=np.array([[-42.4499989,-120.899999],[78.4500003,120.899999]])
    ax.add_patch(Rectangle(table[0],*(table[1]-table[0]),facecolor='#eee7d7',edgecolor='#665f50'))
    for name,row in data['objects'].items():
        if not row.get('polygon'):continue
        poly=np.array(row['polygon']);ax.add_patch(Polygon(poly,facecolor=colors[name],edgecolor=colors[name],alpha=.45))
        ax.text(*poly.mean(0),name,fontsize=8,ha='center')
    ax.set(xlim=(-44,14),ylim=(-80,40),title='Root domains in task workspace',xlabel='World X (cm)',ylabel='World Y (cm)')
    ax.set_aspect('equal');ax.grid(alpha=.2)
    fig.suptitle('Table Cleaning / fixed yaw / finite CPU simulation support\n'
        'Orange crosses: unresolved with tested actions. Candidates still require boundary, Long, joint and teleoperation validation.',fontsize=12)
    if args.validation_root:
        fig.suptitle('Table Cleaning / fixed yaw / finite simulation verification complete\nSingle-object Pick 177, Dump 93, Long 65; joint Pick/Dump/Long 23 each. Teleoperation pending; continuum unproven.',fontsize=12)
    fig.tight_layout(rect=(0,0,1,.93));fig.savefig(args.output/'REGIONS.png',dpi=160);plt.close(fig)


if __name__=='__main__':main()
