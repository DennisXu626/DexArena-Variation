"""Fixed-native-yaw VR candidate, using frozen source-asset XY geometry only."""
import csv,hashlib,json
from itertools import combinations
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon,Rectangle
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'docs/variation/evidence/juice_vr_rectangle_v2';SOURCE=OUT/'GEOMETRY_SOURCE.json'
g=json.loads(SOURCE.read_text());old=g['previous_design'];table=np.array(g['table_bounds']);pad=g['door_discretization_padding_cm']
bounds={'fridge':([-4.,16.],[12.,38.]),'blender':([-32.,2.],[-37.,-16.]),'lid':([-35.,-7.],[-80.,-53.]),'apple_local':([-12.,6.],[-10.5,10.5])}
native={'fridge':[7.,18.],'blender':[-16.,-22.],'lid':[-22.,-44.],'apple_local':[-10.,-3.5]}
anchor={**native,'lid':[-22.,-62.]};native_yaw={'fridge':0,'blender':-90,'lid':0,'apple_local':18}
strict=([15.,35.],[12.,38.])
def rect(x,y):return np.array([[x[0],y[0]],[x[1],y[0]],[x[1],y[1]],[x[0],y[1]]])
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def audit(fridge_bounds,overhang):
 env={};rows={}
 for name in ('fridge','blender','lid'):
  x,y=fridge_bounds if name=='fridge' else bounds[name]
  local=np.array(g['local_bounds']['fridge_sweep' if name=='fridge' else name]);local+=np.array([[-pad,-pad],[pad,pad]]) if name=='fridge' else 0
  offsets=np.array([[x[0],y[0]],[x[1],y[1]]]);world=local+offsets;env[name]=world
  support=np.array(g['local_bounds']['fridge_body'])+offsets if name=='fridge' else world
  margin=lambda b:float(np.min(np.r_[b[0]-table[0],table[1]-b[1]]))
  assert margin(support)>=1.5
  if not overhang:assert margin(world)>=1.5
  rows[name]={'full_envelope_cm':world.tolist(),'body_or_static_support_envelope_cm':support.tolist(),'support_table_margin_cm':margin(support),'full_table_margin_cm':margin(world)}
 pairs=[]
 for a,b in combinations(env,2):
  gap=float(np.maximum(env[a][0]-env[b][1],env[b][0]-env[a][1]).max());assert gap>=2
  pairs.append({'a':a,'b':b,'separating_axis_gap_cm':gap})
 return {'objects':rows,'pairs':pairs,'minimum_external_pair_gap_cm':min(v['separating_axis_gap_cm'] for v in pairs)}
main_audit=audit(bounds['fridge'],True);strict_audit=audit(strict,False)
apple=np.array(g['local_bounds']['apple_local']);inner=np.array(g['apple_floor_inner']);x,y=bounds['apple_local'];apple_union=apple+np.array([[x[0],y[0]],[x[1],y[1]]]);apple_gaps=np.r_[apple_union[0]-inner[0],inner[1]-apple_union[1]];assert apple_gaps.min()>=1
result={'version':'juice_preparation_vr_rectangle_v2','date_local':'2026-12-11','status':'approved_candidate_pending_vr_validation','units':'m','initial_extra_yaw_rad':0,
 'evidence_scope':'Prior Juice v1 is source-asset geometry only, not a successful-trajectory or task-validated region. No new simulation or VR in v2.',
 'main_policy':'Approved VR candidate: fridge body supported; suspended door projection may overhang. VR validation pending.',
 'alternative_policy':'Keep the entire fridge door sweep within the table; use alternative fridge rectangle instead, not in union with main.',
 'native_reference_xy_m':{k:[n/100 for n in v] for k,v in native.items()},'candidate_test_anchor_xy_m':{k:[n/100 for n in v] for k,v in anchor.items()},'objects':{},
 'geometry_main':main_audit,'geometry_strict_alternative':strict_audit,'apple_minimum_wall_axis_margin_cm':float(apple_gaps.min()),
 'source_sha256':{SOURCE.relative_to(ROOT).as_posix():sha(SOURCE)},'generator_sha256':sha(Path(__file__)),
 'limits':['Source-asset XY envelopes, not cooked backend contacts or support stability; shared historical table bounds.',
 'No robot reach, robot/platform/door collision, grasp, closed-door apple 3D clearance, camera or task-success certificate.',
 'User approved candidate policy A for VR testing; this is not a task-success certificate. Original native reference also has overhang.',
 'No runtime integration, default initialization edits, yaw variation or RL sampling policy.']}
for k,(x,y) in bounds.items():
 prior=old['apple_local'] if k=='apple_local' else old['ranges'][k];v=rect(x,y);pv=rect(prior['x'],prior['y']);assert np.all(pv>=v.min(0)) and np.all(pv<=v.max(0))
 area=(x[1]-x[0])*(y[1]-y[0]);oldarea=(prior['x'][1]-prior['x'][0])*(prior['y'][1]-prior['y'][0])
 result['objects'][k]={'frame':'fridge_root_local' if k=='apple_local' else 'world','rectangle':{'x':[a/100 for a in x],'y':[a/100 for a in y],'vertices':(v/100).tolist()},'area_cm2':area,'area_ratio_to_v1_xy':area/oldarea,'fixed_native_yaw_deg':native_yaw[k]}
result['alternative_fridge_rectangle_m']={'x':[n/100 for n in strict[0]],'y':[n/100 for n in strict[1]]}
(OUT/'VR_RECTANGLES.json').write_text(json.dumps(result,indent=2)+'\n',newline='\n')
tasks={'fridge':'OpenFridge|AppleToBlender|CloseFridge|Long','blender':'AppleToBlender|PlaceLid|PressButton|Long','lid':'PlaceLid|Long','apple_local':'AppleToBlender|Long'}
rows=[]
def add(ident,k=None,xy=None,policy='main_candidate',baseline=False):
 scene={n:list(v) for n,v in (native if baseline else anchor).items()}
 if k:scene[k]=list(map(float,xy))
 rows.append({'id':ident,'changed':k or 'reference','policy':policy,'tasks':tasks.get(k,'all applicable tasks'),**{n+'_'+axis+'_cm':v[i] for n,v in scene.items() for i,axis in enumerate(('x','y'))},'extra_yaw_deg':0,'vr_result':'not_tested'})
add('N0',baseline=True,policy='native_reference');add('T0')
for k,(x,y) in bounds.items():
 v=rect(x,y)
 for i,p in enumerate(v):add(k+'_corner_'+str(i+1),k,p)
 for i,(a,b) in enumerate(zip(v,np.roll(v,-1,axis=0))):add(k+'_edge_'+str(i+1),k,(a+b)/2)
 add(k+'_centre',k,v.mean(0))
for i,p in enumerate(rect(*strict)):add('strict_fridge_corner_'+str(i+1),'fridge',p,'strict_alternative')
with (OUT/'VR_POINTS.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
fig,axs=plt.subplots(2,2,figsize=(13,13),layout='constrained')
for ax,k in zip(axs.flat,bounds):
 x,y=bounds[k];prior=old['apple_local'] if k=='apple_local' else old['ranges'][k];new=rect(x,y)
 ax.add_patch(Polygon(new,fc='#f6b25d',alpha=.22));ax.add_patch(Polygon(rect(prior['x'],prior['y']),fc='#9dcbe6',ec='#367da5',alpha=.7,label='v1 geometry-only XY proposal'))
 ax.plot(*np.vstack([new,new[0]]).T,c='#b9630c',ls='--',lw=2,label='v2 VR candidate (untested)')
 ax.scatter(*native[k],c='#c73e42',marker='*',s=100,zorder=5,label='Native reference')
 if k=='lid':ax.scatter(*anchor[k],c='#333',marker='D',s=30,label='T0 candidate test anchor')
 if k=='apple_local':
  ax.add_patch(Rectangle(inner[0],*(inner[1]-inner[0]),fc='none',ec='#7d725f',label='Fridge floor inner boundary'))
  for p in new:ax.add_patch(Polygon(np.array(g['footprints']['apple_local'])+p,fc='none',ec='#8c5e44',lw=.7,alpha=.65))
 for i,p in enumerate(new):
  r=i in(1,2);ax.annotate(f'({p[0]:g}, {p[1]:g})',p,xytext=(-4 if r else 4,6 if i<2 else -14),textcoords='offset points',ha='right' if r else 'left',fontsize=9)
 points=np.vstack([new,native[k],inner]) if k=='apple_local' else np.vstack([new,native[k]])
 ax.set(xlim=(points[:,0].min()-5,points[:,0].max()+5),ylim=(points[:,1].min()-5,points[:,1].max()+5),xlabel='Fridge-local X (cm)' if k=='apple_local' else 'World X (cm)',ylabel='Y (cm)')
 ax.set_aspect('equal');ax.grid(alpha=.18);ax.set_title(f"{k} | {x[1]-x[0]:g} x {y[1]-y[0]:g} cm | {result['objects'][k]['area_ratio_to_v1_xy']:.2f}x old XY area",fontweight='bold');ax.legend(fontsize=8,loc='upper center',bbox_to_anchor=(.5,-.16),ncol=2)
fig.suptitle('Juice Preparation | enlarged XY rectangles for VR review\nFixed native orientations; both old and new regions are task-unvalidated',fontsize=15,fontweight='bold')
fig.savefig(OUT/'REGIONS_COMPARISON.png',dpi=170);fig.savefig(OUT/'REGIONS_COMPARISON.svg');plt.close(fig)
p=OUT/'REGIONS_COMPARISON.svg';p.write_bytes(b'\n'.join(line.rstrip() for line in p.read_bytes().splitlines())+b'\n')
fig,axs=plt.subplots(1,2,figsize=(14,9),layout='constrained')
for ax,data,fb,title in zip(axs,(main_audit,strict_audit),(bounds['fridge'],strict),('A: body supported; door may overhang (VR pending)','B: entire door sweep inside table (alternative)')):
 ax.add_patch(Rectangle(table[0],*(table[1]-table[0]),fc='#faf3e4',ec='#8b806e'))
 for (k,item),c in zip(data['objects'].items(),('#b9630c','#3a8a75','#76629d')):
  b=np.array(item['full_envelope_cm']);ax.add_patch(Rectangle(b[0],*(b[1]-b[0]),fc=c,ec=c,alpha=.17,label=k+' complete XY envelope'))
  v=rect(*(fb if k=='fridge' else bounds[k]));ax.plot(*np.vstack([v,v[0]]).T,c=c,ls='--',lw=1.7)
 ax.scatter(-87,0,c='#222',marker='x',s=50,label='Robot root, not reach limit')
 ax.set(xlim=(-98,80),ylim=(-100,95),xlabel='World X (cm)',ylabel='World Y (cm)',title=title);ax.set_aspect('equal');ax.grid(alpha=.2);ax.legend(fontsize=8,loc='lower left')
fig.suptitle('Door sweep: 0 to mechanical upper limit; XY envelope only, no robot collision check',fontsize=13)
fig.savefig(OUT/'DOOR_POLICIES.png',dpi=160);plt.close(fig)
print(json.dumps({'main_geometry':main_audit,'strict_fridge_margin_cm':strict_audit['objects']['fridge']['full_table_margin_cm'],'apple_wall_margin_cm':float(apple_gaps.min()),'points':len(rows)}))
