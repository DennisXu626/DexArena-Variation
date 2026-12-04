"""Plot measured task points, polygon proposals and inset rectangles."""
import argparse
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon,Rectangle
from scipy.spatial import ConvexHull


def main():
    p=argparse.ArgumentParser();p.add_argument('--regions',type=Path,required=True)
    p.add_argument('--geometry',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--root',type=Path);p.add_argument('--validated',action='store_true')
    args=p.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    data=json.loads(args.regions.read_text());g=json.loads(args.geometry.read_text())
    native={'box':np.array(g['native_box']),'plate':np.array(g['native_plate']),'apple_local':np.zeros(2)}
    fig,axs=plt.subplots(1,3,figsize=(15,5.8))
    for ax,obj in zip(axs,('box','plate','apple_local')):
        record=data['objects'].get(obj,{})
        if obj in ('box','plate'):
            radius=3 if obj=='box' else 2
            ax.add_patch(Rectangle(native[obj]-radius,2*radius,2*radius,
                facecolor='#b8b8b8',edgecolor='#777777',alpha=.35,label='Native jitter range'))
        if obj=='apple_local':
            walls=np.array(g['objects'][obj]['inner_walls'])
            ax.add_patch(Rectangle(walls[0],*(walls[1]-walls[0]),facecolor='#e8dfcc',edgecolor='#5b5548'))
        poly=record.get('polygon')
        if poly:
            poly=np.array(poly)+native[obj]
            ax.add_patch(Polygon(poly,facecolor='#62a9d9',edgecolor='#1871ad',alpha=.35,
                                 label='Simulation region' if args.validated else 'Polygon candidate'))
            for i,v in enumerate(poly):ax.annotate(str(i+1),v,xytext=(4,4),textcoords='offset points',fontsize=8)
            rect=record.get('rectangle')
            if rect:
                rv=np.array(rect['vertices'])+native[obj]
                ax.add_patch(Polygon(rv,facecolor='#69bc91',edgecolor='#26734e',alpha=.5,label='Inset rectangle'))
        if args.root:
            outcomes={}
            needed=(('open','extract') if obj=='box' else ('extract',)) if args.validated else (('open','extract','long') if obj=='box' else ('extract','long'))
            for stage in needed:
                source=args.root/stage/'report.json'
                if not source.exists():continue
                for row in json.loads(source.read_text())['points']:
                    if row.get('object')!=obj or (not args.validated and row.get('fit_grid') is False):continue
                    xy=tuple(row['offset_cm']);outcomes.setdefault(xy,{})[stage]=bool(row.get('task_success')) and row.get('status')=='completed'
            for xy,result in outcomes.items():
                passed=all(result.get(s,False) for s in needed)
                v=np.array(xy)+native[obj]
                ax.scatter(*v,c='#147b73' if passed else '#d38a27',marker='o' if passed else 'x',s=25,zorder=5)
        ax.scatter(*native[obj],c='#c6393f',s=55,marker='*',zorder=6,label='Native')
        ax.set(title=obj.replace('_',' '),xlabel=('Box-local X' if obj=='apple_local' else 'World X')+' (cm)',
               ylabel=('Box-local Y' if obj=='apple_local' else 'World Y')+' (cm)')
        ax.set_aspect('equal',adjustable='datalim');ax.autoscale_view();ax.grid(alpha=.2);ax.legend(fontsize=8,loc='best')
    title=('Package Opening XY v1 / fixed yaw / CPU simulation\n'
           'Dots: passed finite Short validation. Representative continuous Long tests passed; teleoperation pending.') if args.validated else (
           'Package Opening / fixed yaw / CPU simulation candidates\n'
           'Orange crosses: unresolved with tested actions. Final real operability requires teleoperation.')
    fig.suptitle(title,fontsize=12)
    fig.tight_layout(rect=(0,0,1,.91));fig.savefig(args.output/'REGIONS.png',dpi=170);plt.close(fig)
    fig,axs=plt.subplots(1,2,figsize=(13,7))
    table=np.array([[-42.450020474,-120.90002076],[78.450021905,120.90002076]])
    for ax in axs:
        ax.add_patch(Rectangle(table[0],*(table[1]-table[0]),facecolor='#eee7d7',edgecolor='#655e50',lw=1.5))
        for obj,color in [('box','#1871ad'),('plate','#26734e')]:
            rec=data['objects'].get(obj,{});poly=rec.get('polygon')
            if not poly:continue
            poly=np.array(poly)+native[obj]
            foot=np.array(g['objects'][obj]['footprint'])
            sums=(poly[:,None,:]+foot[None,:,:]).reshape(-1,2)
            envelope=sums[ConvexHull(sums).vertices]
            ax.add_patch(Polygon(envelope,facecolor=color,edgecolor=color,alpha=.12,hatch='//'))
            ax.add_patch(Polygon(poly,facecolor=color,edgecolor=color,alpha=.4))
            ax.scatter(*native[obj],c='#c6393f',s=25,zorder=5)
            ax.text(*poly.mean(0),obj,ha='center',fontsize=10)
        ax.set_aspect('equal');ax.set_xlabel('World X (cm)');ax.set_ylabel('World Y (cm)');ax.grid(alpha=.2)
    axs[0].set(xlim=(-105,85),ylim=(-130,130),title='Full table and fixed arm roots')
    axs[0].scatter([-87,-87],[22,-22],marker='+',c='#272c35')
    axs[1].set(xlim=(-48,15),ylim=(-65,65),title='Root-position domains and complete XY envelopes')
    fig.suptitle('Blue/green: root-position polygons. Hatching: all-position geometry envelopes, including full flap sweep.')
    fig.tight_layout(rect=(0,0,1,.94));fig.savefig(args.output/'LAYOUT.png',dpi=160);plt.close(fig)


if __name__=='__main__':main()
