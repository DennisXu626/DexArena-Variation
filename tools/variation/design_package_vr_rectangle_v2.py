"""Review-only fixed-yaw rectangles for VR; no task edits or success claims."""
import csv,hashlib,json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon,Rectangle

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'docs/variation/evidence/package_vr_rectangle_v2';OUT.mkdir(parents=True,exist_ok=True)
OLD=ROOT/'docs/variation/evidence/package_xy_v1/PACKAGE_OPENING_XY_V1.json'
GEO=ROOT/'docs/variation/evidence/package_xy_v1/geometry-v1/geometry.json'
old=json.loads(OLD.read_text());geo=json.loads(GEO.read_text())
bounds={'box':([-27.,-7.],[-32.,-11.]),'plate':([-29.,3.],[23.,45.]),'apple_local':([-3.5,4.5],[-4.5,4.5])}
def vertices(x,y):return np.array([[x[0],y[0]],[x[1],y[0]],[x[1],y[1]],[x[0],y[1]]])
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
table=np.array([[-42.450020474,-120.90002076],[78.450021905,120.90002076]])
envelopes={};margins={}
for name in ('box','plate'):
    local=np.array(geo['objects'][name]['local_bounds']);x,y=bounds[name]
    envelope=local+np.array([[x[0],y[0]],[x[1],y[1]]]);envelopes[name]=envelope
    margins[name]=float(np.min(np.r_[envelope[0]-table[0],table[1]-envelope[1]]))
    assert margins[name]>=3
gap=float(envelopes['plate'][0,1]-envelopes['box'][1,1]);assert gap>=2
apple=np.array(geo['objects']['apple_local']['footprint']);inner=np.array(geo['objects']['apple_local']['inner_walls'])
x,y=bounds['apple_local'];apple_union=np.array([[x[0],y[0]],[x[1],y[1]]])+np.array([apple.min(0),apple.max(0)])
wall_gaps=np.array([apple_union[0]-inner[0],inner[1]-apple_union[1]]);assert wall_gaps.min()>=2
proposal={'version':'package_opening_vr_rectangle_v2','created_date_local':'2026-12-07','status':'review_candidate_not_task_validated',
 'units':'m','initial_yaw_offset_rad':0,'height_policy':'unchanged native task heights',
 'purpose':'larger rectangles for human VR evaluation; not a new simulation-certified region or an RL sampling policy',
 'runtime_integration':'not enabled; existing v1 layout validation continues to use v1',
 'reference_xy':{'box':[-.175,-.14],'plate':[-.175,.32],'apple_local':[0.,0.]},'objects':{},
 'geometry_checks':{'source':'v1 fixed-yaw asset geometry snapshot; no new SAPIEN rollout',
  'table_bounds_cm':table.tolist(),'minimum_table_margin_cm':margins,'full_box_sweep_vs_plate_y_gap_cm':gap,
  'apple_complete_xy_projection_wall_gaps_cm':wall_gaps.tolist(),'minimum_apple_wall_gap_cm':float(wall_gaps.min()),
  'limits':['XY envelopes only; full 3D contacts, closed-lid apple clearance, grasp clearance and stability require runtime/VR checks',
            'base-to-root distance is a descriptive proxy, not hand reachability',
            'geometric separation does not certify robot paths or independent task-success combinations']},
 'source_sha256':{p.relative_to(ROOT).as_posix():sha(p) for p in (OLD,GEO)},
 'generator_sha256':sha(Path(__file__))}
for name,(x,y) in bounds.items():
    v=vertices(x,y);previous=np.array(old['objects'][name]['polygon']['vertices'])*100
    assert np.all(previous>=v.min(0)-1e-7) and np.all(previous<=v.max(0)+1e-7)
    area=float(np.prod(v.max(0)-v.min(0)));old_area=old['objects'][name]['polygon']['area_m2']*10000
    proposal['objects'][name]={'frame':'box_root_local' if name=='apple_local' else 'world',
      'candidate_rectangle':{'x':[n/100 for n in x],'y':[n/100 for n in y],'vertices':(v/100).tolist()},
      'area_cm2':area,'previous_simulation_polygon_area_cm2':old_area,'area_ratio_to_previous_polygon':area/old_area}
(OUT/'VR_RECTANGLES.json').write_text(json.dumps(proposal,indent=2)+'\n',newline='\n')

rows=[];nominal={'box':[-17.5,-14.],'plate':[-17.5,32.],'apple_local':[0.,0.]}
def add(ident,name,xy,tag,overrides=None):
    layout={k:list(v) for k,v in nominal.items()}
    if name and xy is not None:layout[name]=list(map(float,xy))
    if overrides:layout.update(overrides)
    rows.append({'id':ident,'changed':name or 'reference','tag':tag,'tasks':'OpenPackage|ExtractApple|Long' if name in (None,'box') else 'ExtractApple|Long',
       **{k+'_'+axis+'_cm':v[i] for k,v in layout.items() for i,axis in enumerate(('x','y'))},'yaw_offset_deg':0,'vr_result':'not_tested'})
add('N0',None,None,'reference')
for name,(x,y) in bounds.items():
    v=vertices(x,y);centre=v.mean(0)
    for i,p in enumerate(v):add(name+'_corner_'+str(i+1),name,p,'rectangle_corner')
    for i,(a,b) in enumerate(zip(v,np.roll(v,-1,axis=0))):add(name+'_edge_'+str(i+1),name,(a+b)/2,'edge_midpoint')
    add(name+'_centre',name,centre,'rectangle_centre')
for y in (-1.,-2.,-3.,-4.5):add('apple_negative_y_'+str(abs(y)), 'apple_local',[0.,y],'negative_y_progression')
for ident,tag,layout in [
    ('J1','optional_minimum_envelope_gap',{'box':[-17.5,-11.],'plate':[-17.5,23.],'apple_local':[0.,0.]}),
    ('J2','optional_farther_robot_root_distance',{'box':[-7.,-32.],'plate':[3.,45.],'apple_local':[0.,0.]}),
    ('J3','optional_long_transfer',{'box':[-27.,-32.],'plate':[3.,45.],'apple_local':[-3.5,-4.5]})]:
    add(ident,'joint',None,tag,layout)
with (OUT/'VR_POINTS.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)

plt.rcParams.update({'font.size':11,'axes.spines.top':False,'axes.spines.right':False})
fig,axes=plt.subplots(1,3,figsize=(17,6.8),layout='constrained')
for ax,name in zip(axes,bounds):
    x,y=bounds[name];new=vertices(x,y);previous=np.array(old['objects'][name]['polygon']['vertices'])*100
    if name=='apple_local':
        ax.add_patch(Rectangle(inner[0],*(inner[1]-inner[0]),fc='#e9e1cf',ec='#8b806e',lw=1.2,label='Inner wall boundary (XY)'))
    ax.add_patch(Polygon(new,fc='#f6b25d',ec='#ba640d',alpha=.25,lw=0))
    ax.add_patch(Polygon(previous,fc='#9dcbe6',ec='#367da5',alpha=.65,lw=1.7,label='v1 finite simulation-supported polygon'))
    ax.plot(*np.vstack([new,new[0]]).T,color='#b9630c',lw=2.5,ls='--',label='v2 VR candidate rectangle (untested)')
    n=nominal[name];ax.scatter(*n,marker='*',s=150,c='#c73e42',zorder=5,label='Native reference')
    for i,p in enumerate(new):
        right=i in (1,2)
        outside=name=='apple_local'
        dx=(5 if right else -5) if outside else (-5 if right else 5)
        dy=(-16 if i<2 else 7) if outside else (7 if i<2 else -16)
        ax.annotate(f'({float(p[0]):g}, {float(p[1]):g})',p,xytext=(dx,dy),textcoords='offset points',
                    ha=('left' if right else 'right') if outside else ('right' if right else 'left'),fontsize=10)
    if name=='apple_local':
        for i,p in enumerate(new):ax.add_patch(Polygon(apple+p,fc='none',ec='#8c5e44',alpha=.55,lw=.8,label='Full apple projection at candidate corners' if i==0 else None))
        ax.axhline(0,c='#777',lw=.7,alpha=.45)
    ax.set_title(f"{name} | {(x[1]-x[0]):g} x {(y[1]-y[0]):g} cm\n{proposal['objects'][name]['area_ratio_to_previous_polygon']:.2f}x v1 polygon area",fontweight='bold')
    ax.set_xlabel('Box-local X (cm)' if name=='apple_local' else 'World X (cm)');ax.set_ylabel('Box-local Y (cm)' if name=='apple_local' else 'World Y (cm)')
    ax.set_aspect('equal',adjustable='box');ax.grid(alpha=.18)
    points=np.vstack([new,inner]) if name=='apple_local' else new
    ax.set_xlim(points[:,0].min()-4,points[:,0].max()+4);ax.set_ylim(points[:,1].min()-5,points[:,1].max()+5)
handles,labels=axes[1].get_legend_handles_labels();ah,al=axes[2].get_legend_handles_labels()
for h,l in zip(ah,al):
    if l not in labels:handles.append(h);labels.append(l)
fig.legend(handles,labels,loc='lower center',bbox_to_anchor=(.5,-.085),ncol=3,frameon=False,fontsize=10)
fig.suptitle('Package Opening | v2 rectangles proposed for VR review\nFixed initial yaw; enlarged areas are NOT simulation-validated',fontsize=16,fontweight='bold')
fig.savefig(OUT/'REGIONS_COMPARISON.png',dpi=180,bbox_inches='tight');fig.savefig(OUT/'REGIONS_COMPARISON.svg',bbox_inches='tight');plt.close(fig)
svg=OUT/'REGIONS_COMPARISON.svg';svg.write_bytes(b'\n'.join(line.rstrip() for line in svg.read_bytes().splitlines())+b'\n')

fig,ax=plt.subplots(figsize=(8,9),layout='constrained')
ax.add_patch(Rectangle(table[0],*(table[1]-table[0]),fc='#faf3e4',ec='#8b806e',label='Table XY bounds'))
for name,color in [('box','#b9630c'),('plate','#6e5594')]:
    envelope=envelopes[name];ax.add_patch(Rectangle(envelope[0],*(envelope[1]-envelope[0]),fc=color,alpha=.13,ec=color,label=name+' complete translated XY envelope'))
    ax.add_patch(Polygon(vertices(*bounds[name]),fc='none',ec=color,lw=2,ls='--',label=name+' root candidate rectangle'))
    ax.scatter(*nominal[name],c=color,s=45)
ax.scatter(-87,0,marker='x',c='#222',s=70,label='Robot root (not footprint / reach boundary)')
ax.annotate(f'Minimum box-sweep / plate envelope Y gap: {gap:.2f} cm',xy=(-17,12),xytext=(-82,72),arrowprops={'arrowstyle':'->'},fontsize=10)
ax.set(xlim=(-97,85),ylim=(-130,130),xlabel='World X (cm)',ylabel='World Y (cm)',title='v2 geometric context | VR pending\nBox envelope includes complete mechanical flap sweep')
ax.set_aspect('equal');ax.grid(alpha=.2);ax.legend(fontsize=8,loc='lower left')
fig.savefig(OUT/'GEOMETRY_CONTEXT.png',dpi=160);plt.close(fig)
print(json.dumps({'table_margin_cm':margins,'box_plate_gap_cm':gap,'apple_wall_gap_cm':float(wall_gaps.min()),'vr_points':len(rows)}))
