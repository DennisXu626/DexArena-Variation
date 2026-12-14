"""Fixed-yaw review proposal from prior cooked geometry; no simulation or sampler."""
import csv,hashlib,json
from itertools import combinations
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon,Rectangle
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'docs/variation/evidence/table_vr_rectangle_v2'
OLD=ROOT/'docs/variation/evidence/table_xy_v1/TABLE_CLEANING_XY_V1.json';GEO=OUT/'GEOMETRY_SOURCE.json'
old=json.loads(OLD.read_text());g=json.loads(GEO.read_text());table=np.array(g['table_world_xy_bounds_m'])*100
bounds={'pan':([-26.5,3.5],[-70.,-47.]),'bin':([-27.5,5.],[2.,30.]),
 'debris_1':([-35.,-10.6],[-38.,-32.]),'debris_2':([-7.5,7.5],[-36.,-12.]),'debris_3':([-26.,-12.],[-29.,-15.])}
names={'pan':'Dustpan','bin':'Bin','debris_1':'Debris 1','debris_2':'Debris 2','debris_3':'Debris 3'}
nominal={k:np.array(v[:2])*100 for k,v in g['native_initial']['actors'].items()}
def rect(x,y):return np.array([[x[0],y[0]],[x[1],y[0]],[x[1],y[1]],[x[0],y[1]]])
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
result={'version':'table_cleaning_vr_rectangle_v2','created_date_local':'2026-12-08','status':'approved_candidate_pending_teleoperation','units':'m',
 'initial_yaw_offset_rad':0,'height_policy':'native','objects':{},'source_sha256':{p.relative_to(ROOT).as_posix():sha(p) for p in (OLD,GEO)},
 'generator_sha256':sha(Path(__file__)),'runtime_integration':'not enabled; v1 is unchanged',
 'constraints':['Keep all other objects at native reference for single-variable tests.',
  'Three table debris centres must remain at least 0.035 m apart; rectangles are not independently composable without this condition.',
  'Debris world-XY domains apply only to Pick/Long. Dump uses native debris loaded inside the pan, moving with the pan.',
  'No brush is loaded. Keep native root yaw; do not add the model-baked 90-degree pan rotation again.',
  'XY envelope checks do not certify reachability, full 3D contact, stability, robot paths or success.'],
 'geometry_checks':{'basis':'prior measured cooked AABBs and v1 shared table bounds; no new SAPIEN run','objects':{},'pairs':[]}}
envelopes={}
for k,(x,y) in bounds.items():
 v=rect(x,y);local=np.array(g['geometry']['debris' if k.startswith('debris') else k]['local_bounds_m'])[:,:2]*100
 envelope=np.array([[x[0],y[0]],[x[1],y[1]]])+local;envelopes[k]=envelope
 margin=float(np.min(np.r_[envelope[0]-table[0],table[1]-envelope[1]]));assert margin>=3
 previous=np.array(old['objects'][k]['polygon']['vertices'])*100
 assert np.all(previous>=v.min(0)-1e-6) and np.all(previous<=v.max(0)+1e-6)
 assert np.all(nominal[k]>=v.min(0)) and np.all(nominal[k]<=v.max(0))
 area=float(np.prod(v.max(0)-v.min(0)));oldarea=old['objects'][k]['polygon']['area_m2']*10000
 result['objects'][k]={'frame':'world','native_xy':(nominal[k]/100).tolist(),
  'candidate_rectangle':{'x':[a/100 for a in x],'y':[a/100 for a in y],'vertices':(v/100).tolist()},
  'area_cm2':area,'previous_polygon_area_cm2':oldarea,'area_ratio':area/oldarea,
  'applies_to':['pick','dump','long'] if k in ('pan','bin') else ['pick','long']}
 result['geometry_checks']['objects'][k]={'table_margin_cm':margin,'translated_cooked_envelope_cm':envelope.tolist()}
for a,b in combinations(envelopes,2):
 aa,bb=envelopes[a],envelopes[b];axis_gap=np.maximum(aa[0]-bb[1],bb[0]-aa[1]);gap=float(axis_gap.max());assert gap>=1
 result['geometry_checks']['pairs'].append({'a':a,'b':b,'minimum_separating_axis_gap_cm':gap})
result['geometry_checks']['minimum_table_margin_cm']=min(v['table_margin_cm'] for v in result['geometry_checks']['objects'].values())
result['geometry_checks']['minimum_pair_envelope_gap_cm']=min(v['minimum_separating_axis_gap_cm'] for v in result['geometry_checks']['pairs'])
centre_gaps=[]
for a,b in combinations(('debris_1','debris_2','debris_3'),2):
 aa=rect(*bounds[a]);bb=rect(*bounds[b]);separation=np.maximum(0,np.maximum(aa.min(0)-bb.max(0),bb.min(0)-aa.max(0)))
 centre_gaps.append(float(np.linalg.norm(separation)))
result['geometry_checks']['debris_minimum_possible_centre_gap_cm']=min(centre_gaps)
result['geometry_checks']['independent_rectangle_product_meets_3_5cm_centre_rule']=min(centre_gaps)>=3.5
(OUT/'VR_RECTANGLES.json').write_text(json.dumps(result,indent=2)+'\n',newline='\n')
points=[]
def add(ident,k=None,xy=None):
 scene={a:v.copy() for a,v in nominal.items()}
 if k:scene[k]=np.array(xy)
 distances=[float(np.linalg.norm(scene[a]-scene[b])) for a,b in combinations(('debris_1','debris_2','debris_3'),2)]
 if min(distances)<3.5-1e-7:raise ValueError('test point violates centre spacing: '+ident)
 points.append({'id':ident,'changed':k or 'reference','tasks':'PickDebris|Long' if k and k.startswith('debris') else 'PickDebris|DumpDustpan|Long',
  **{a+'_'+axis+'_cm':float(v[i]) for a,v in scene.items() for i,axis in enumerate(('x','y'))},
  'minimum_debris_centre_distance_cm':min(distances),'initial_yaw_offset_deg':0,'vr_result':'not_tested'})
add('N0')
for k,(x,y) in bounds.items():
 v=rect(x,y)
 for i,p in enumerate(v):add(k+'_corner_'+str(i+1),k,p)
 for i,(a,b) in enumerate(zip(v,np.roll(v,-1,axis=0))):add(k+'_edge_'+str(i+1),k,(a+b)/2)
 add(k+'_centre',k,v.mean(0))
with (OUT/'VR_POINTS.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(points[0]),lineterminator='\n');w.writeheader();w.writerows(points)
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
fig,axs=plt.subplots(2,3,figsize=(15,10),layout='constrained')
for ax,k in zip(axs.flat,bounds):
 x,y=bounds[k];new=rect(x,y);previous=np.array(old['objects'][k]['polygon']['vertices'])*100
 ax.add_patch(Polygon(new,fc='#f6b25d',alpha=.25,ec='none'))
 ax.add_patch(Polygon(previous,fc='#9dcbe6',ec='#367da5',alpha=.65,lw=1.5,label='v1 simulation-supported polygon'))
 ax.plot(*np.vstack([new,new[0]]).T,c='#b9630c',ls='--',lw=2,label='v2 VR candidate (untested)')
 ax.scatter(*nominal[k],c='#c73e42',marker='*',s=100,zorder=5,label='Native reference')
 for i,p in enumerate(new):
  right=i in (1,2);dy=6 if i<2 else -14
  if k=='debris_1' and i>=2:dy=7
  ax.annotate(f'({float(p[0]):g}, {float(p[1]):g})',p,xytext=(-4 if right else 4,dy),textcoords='offset points',ha='right' if right else 'left',fontsize=8)
 ax.set_title(f"{names[k]} | {x[1]-x[0]:g} x {y[1]-y[0]:g} cm\n{result['objects'][k]['area_ratio']:.2f}x v1 polygon area",fontweight='bold')
 ax.set(xlabel='World X (cm)',ylabel='World Y (cm)',xlim=(x[0]-3,x[1]+3),ylim=(y[0]-4,y[1]+4));ax.set_aspect('equal');ax.grid(alpha=.2)
ax=axs.flat[-1];ax.axis('off');h,l=axs.flat[0].get_legend_handles_labels();ax.legend(h,l,loc='upper left',frameon=False)
ax.text(.03,.58,'Fixed initial yaw and native heights\nDebris centres: at least 3.5 cm apart\nOther objects fixed for single-variable tests\n\nDump: debris loaded natively inside pan\nDebris world XY applies to Pick / Long\n\nGeometry checked; VR and task success pending\nNo RL sampling policy or default changes',transform=ax.transAxes,va='top',linespacing=1.7)
fig.suptitle('Table Cleaning | enlarged rectangles proposed for VR review\nOrange is a candidate, not a validated task-success region',fontsize=16,fontweight='bold')
fig.savefig(OUT/'REGIONS_COMPARISON.png',dpi=170);fig.savefig(OUT/'REGIONS_COMPARISON.svg')
svg=OUT/'REGIONS_COMPARISON.svg';svg.write_bytes(b'\n'.join(s.rstrip() for s in svg.read_bytes().splitlines())+b'\n');plt.close(fig)
fig,ax=plt.subplots(figsize=(9,9),layout='constrained');ax.add_patch(Rectangle(table[0],*(table[1]-table[0]),fc='#faf3e4',ec='#8b806e'))
for (k,env),c in zip(envelopes.items(),('#b9630c','#7d589a','#3d8c69','#287ea1','#c25f69')):
 ax.add_patch(Rectangle(env[0],*(env[1]-env[0]),fc=c,alpha=.15,ec=c,label=names[k]+' complete translated XY envelope'))
 ax.add_patch(Polygon(rect(*bounds[k]),fc='none',ec=c,ls='--',lw=1.4));ax.scatter(*nominal[k],c=c,s=30)
ax.set(xlim=(-45,30),ylim=(-90,55),xlabel='World X (cm)',ylabel='World Y (cm)',title='Table Cleaning | layout context (zoom)\nDashed: root domains; filled: cooked XY envelopes')
ax.set_aspect('equal');ax.grid(alpha=.2);ax.legend(fontsize=8,loc='upper right');fig.savefig(OUT/'LAYOUT_CONTEXT.png',dpi=160);plt.close(fig)
print(json.dumps({'objects':len(bounds),'points':len(points),'table_margin_cm':result['geometry_checks']['minimum_table_margin_cm'],'pair_gap_cm':result['geometry_checks']['minimum_pair_envelope_gap_cm'],'centre_spacing_requires_guard':True}))
