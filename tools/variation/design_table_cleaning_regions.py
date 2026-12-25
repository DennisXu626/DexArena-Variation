"""TableCleaning geometry-only proposal. No sampling, reset, simulator or GPU."""
from pathlib import Path
from itertools import combinations, product
import ast, csv, hashlib, json, math
import xml.etree.ElementTree as ET
import numpy as np
from scipy.spatial import ConvexHull
from scipy.spatial.transform import Rotation
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon, Patch
from matplotlib import font_manager

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'docs/variation/evidence/table_cleaning_regions_v1'
OUT.mkdir(parents=True,exist_ok=True)
ASSETS=ROOT/'outputs/table_cleaning_assets'
SOURCE=ROOT/'tasks/table_cleaning/table_cleaning_long.py'
tree=ast.parse(SOURCE.read_text(encoding='utf-8'))
# Literal-only task dimensions; never import the simulator task.
C={}
def number(n):
    if isinstance(n,ast.Constant) and isinstance(n.value,(int,float)):return n.value
    if isinstance(n,ast.Name):return C[n.id]
    if isinstance(n,(ast.Tuple,ast.List)):return [number(x) for x in n.elts]
    if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.USub):return -number(n.operand)
    if isinstance(n,ast.BinOp):
        a,b=number(n.left),number(n.right)
        if isinstance(n.op,ast.Mult):return a*b
        if isinstance(n.op,ast.Add):return a+b
        if isinstance(n.op,ast.Sub):return a-b
        if isinstance(n.op,ast.Div):return a/b
    raise ValueError()
for n in tree.body:
    if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name):
        try:C[n.targets[0].id]=number(n.value)
        except (ValueError,KeyError):pass

def corners(center,half):return np.array(list(product(*[(-x,x) for x in half])))+center
def rot(deg,axis='z'):return Rotation.from_euler(axis,deg,degrees=True).as_matrix()
raw=np.load(ASSETS/'raw_vertices.npz')
identity=json.loads((ASSETS/'identity.json').read_text())
assert hashlib.sha256((ASSETS/'raw_vertices.npz').read_bytes()).hexdigest()==identity['npz_sha256']
def frame(name,width,yaw):
    v=raw[name]@rot(90,'x').T
    scale=width/np.ptp(v[:,:2],axis=0).max()
    p=v*scale;lift=-p[:,2].min();ext=np.ptp(p,axis=0)
    return p@rot(yaw).T,lift,ext
pan_mesh,pan_lift,pan_ext=frame('pan',C['DUSTPAN_WIDTH']*100,C['DUSTPAN_MOUTH_YAW_DEG'])
q=C['DUSTPAN_GRIP_QUAT'];grip_R=Rotation.from_quat([q[1],q[2],q[3],q[0]]).as_matrix()
grip_center=np.array(C['DUSTPAN_GRIP_CENTER'])*100
# SAPIEN capsule's local axis is X; cuboid contains both hemispheres.
cap=C['DUSTPAN_GRIP_HALF_LENGTH']*100;radius=C['DUSTPAN_GRIP_RADIUS']*100
sleeve=corners([0,0,0],[cap+radius,radius,radius])@grip_R.T+grip_center
pan=np.vstack([pan_mesh,sleeve])

bin_mesh,bin_lift,bin_ext=frame('bin',C['BIN_WIDTH']*100,0)
rr=np.linalg.norm(bin_mesh[:,:2],axis=1)
near=bin_mesh[rr<.25*C['BIN_WIDTH']*100]
floor_z=float(near[:,2].min())
band=bin_mesh[np.abs(bin_mesh[:,2]-floor_z)<.2]
floor_r=float(np.linalg.norm(band[:,:2],axis=1).max())
bin_parts=[bin_mesh]
hz=C['BIN_FLOOR_SLAB_HALF_H']*100
for k in range(4):
    bin_parts.append(corners([0,0,0],[floor_r*.99,floor_r*.99*np.tan(np.pi/8),hz])@rot(k*45).T+[0,0,floor_z-hz])
wall_bottom=floor_z-C['BIN_WALL_BOTTOM_OVERLAP']*100
wall_top=bin_ext[2]-bin_lift;wall_height=wall_top-wall_bottom
top_r=min(bin_ext[:2])/2-C['BIN_WALL_TOP_INSET']*100
tilt=np.arctan2(top_r-floor_r,wall_height)
inner_mid=(floor_r+top_r)/2*np.cos(np.pi/C['BIN_WALL_SEGMENTS'])
radial_half=C['BIN_WALL_RADIAL_HALF_T']*100
centre_r=inner_mid+radial_half*np.cos(tilt)
centre_z=(wall_bottom+wall_top)/2-radial_half*np.sin(tilt)
tangent_half=(centre_r+radial_half)*np.tan(np.pi/C['BIN_WALL_SEGMENTS'])*1.05
panel_half_h=wall_height/(2*np.cos(tilt))
for k in range(int(C['BIN_WALL_SEGMENTS'])):
    yaw=k*360/C['BIN_WALL_SEGMENTS'];t=np.deg2rad(yaw)
    p=corners([0,0,0],[radial_half,tangent_half,panel_half_h])@Rotation.from_euler('y',tilt).as_matrix().T@rot(yaw).T
    bin_parts.append(p+[centre_r*np.cos(t),centre_r*np.sin(t),centre_z])
bin_points=np.vstack(bin_parts)

folder=ASSETS/'SugarCube001';xml=ET.parse(folder/'model.xml').getroot()
meshes={m.get('name'):m for m in xml.findall('./asset/mesh')}
chunks=[]
for b in xml.findall('.//body'):assert not set(b.attrib)&{'pos','quat','euler'}
for g in xml.findall('./worldbody//geom'):
    if g.get('class')!='collision':continue
    assert not set(g.attrib)&{'pos','quat','euler'}
    m=meshes[g.get('mesh')];path=folder/m.get('file')
    v=np.array([[float(x) for x in ln.split()[1:4]] for ln in path.read_text().splitlines() if ln.startswith('v ')])
    chunks.append(v*np.fromstring(m.get('scale','1 1 1'),sep=' ')*C['PICK_DEBRIS_SCALE']*100)
debris=np.vstack(chunks)

def arc_bounds(p,degrees):
    p=p[:,:2];lo,hi=np.deg2rad(degrees);phase=np.arctan2(p[:,1],p[:,0]);r=np.linalg.norm(p,axis=1);out=[]
    for off in (0,-np.pi/2):
        phi=phase+off;vals=[r*np.cos(phi+lo),r*np.cos(phi+hi)]
        for k in range(-4,5):
            t=k*np.pi-phi
            vals.append(np.where((t>=lo)&(t<=hi),r*((-1.)**k),np.nan))
        a=np.vstack(vals);out.append([float(np.nanmin(a)),float(np.nanmax(a))])
    return np.array(out).T

# Bounds selected jointly. Three debris slots are distinct zones, not one shared box.
DOM={
 'pan':{'x':[-28,-7],'y':[-65,-46],'yaw':[-45,45]},
 'bin':{'x':[-29,-5],'y':[4,26],'yaw':[-90,90]},
 'debris_1':{'x':[-32,-22],'y':[-30,-12],'yaw':[-180,180]},
 'debris_2':{'x':[-17,-9],'y':[-30,-12],'yaw':[-180,180]},
 'debris_3':{'x':[-4,2],'y':[-30,-12],'yaw':[-180,180]},
}
POINTS={'pan':pan,'bin':bin_points,**{f'debris_{i}':debris for i in range(1,4)}}
LABEL={'pan':'簸箕','bin':'垃圾桶','debris_1':'碎屑 1','debris_2':'碎屑 2','debris_3':'碎屑 3'}
COLORS={'pan':'#b99568','bin':'#698f7e','debris_1':'#ba755d','debris_2':'#ca9855','debris_3':'#a38e64'}
table=np.array([[-42.450020474,-120.90002076],[78.450021905,120.90002076]])
ENV={};GEOMETRY={}
for k,d in DOM.items():
    bb=arc_bounds(POINTS[k],d['yaw']);w=bb+np.array([[d['x'][0],d['y'][0]],[d['x'][1],d['y'][1]]]);ENV[k]=w
    margin=float(min((w[0]-table[0]).min(),(table[1]-w[1]).min()))
    assert margin>=1,(k,'table',margin)
    GEOMETRY[k]={'local_mesh_bounds_cm':[POINTS[k].min(0).tolist(),POINTS[k].max(0).tolist()],
      'local_yaw_envelope_cm':bb.tolist(),'all_parameters_world_envelope_cm':w.tolist(),'table_margin_cm':margin}
PAIRS=[]
for a,b in combinations(DOM,2):
    aa,bb=ENV[a],ENV[b];gaps=np.maximum(bb[0]-aa[1],aa[0]-bb[1]);axis=int(gaps.argmax());gap=float(gaps[axis])
    assert gap>=2,(a,b,gap)
    PAIRS.append({'a':a,'b':b,'axis':'XY'[axis],'guaranteed_gap_cm':gap})

# A separate heuristic, never promoted to a 3D/IK reach certificate.
REACH={}
for k,d in DOM.items():
    target=grip_center if k=='pan' else np.zeros(3);ds=[]
    for angle in np.linspace(*d['yaw'],1801):
        for x,y in product(d['x'],d['y']):
            p=target@rot(angle).T+[x,y,0];ds.append(float(np.linalg.norm(p[:2]-[-87,-22])))
    REACH[k]={'max_corner_target_planar_distance_cm':max(ds),'min_corner_target_planar_distance_cm':min(ds),
      'target':'sleeve center' if k=='pan' else 'actor origin',
      'note':'corner ranges only, not extrema over interior positions; no Z, wrist pose or collision/IK; bin is a pour target not a grasp target'}

# Loaded subtask: retain native local entry distribution, do not invent an independent world zone.
floor_band=pan_mesh[pan_mesh[:,2]<pan_mesh[:,2].min()+1.2]
m=(.012+C['PICK_DEBRIS_SCALE']*C['DEBRIS_SIZE']/2)*100
native_floor={'x':[float(floor_band[:,0].min()+m),float(floor_band[:,0].max()-m)],
 'y':[float(floor_band[:,1].min()+m),float(floor_band[:,1].max()-m)],
 'source':'pre-CoACD mesh counterpart of _measure_pan_interior; cooked/runtime values may differ',
 'loaded_rule':'native 3 evenly spaced local X positions; Y within 0.75 of native interior interval; no new variation range proposed',
 'warning':'native loaded pose uses cooked geometry and current piece orientations; not certified by this mesh-only floor bounding box; not a support-surface polygon'}

boundaries=[]
for k,d in DOM.items():
    angles=[-180,-135,-90,-45,0,45,90,135] if k.startswith('debris') else d['yaw']
    for i,(x,y,yaw) in enumerate(product(d['x'],d['y'],angles)):
        boundaries.append({'object':k,'point_id':f'{k}-B{i}','x_cm':x,'y_cm':y,'yaw_offset_deg':yaw,'status':'geometry_only_not_initialized'})
with (OUT/'BOUNDARIES.csv').open('w',newline='',encoding='utf-8-sig') as f:
    w=csv.DictWriter(f,fieldnames=boundaries[0]);w.writeheader();w.writerows(boundaries)
with (OUT/'CLEARANCES.csv').open('w',newline='',encoding='utf-8-sig') as f:
    w=csv.DictWriter(f,fieldnames=PAIRS[0]);w.writeheader();w.writerows(PAIRS)

hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in ASSETS.rglob('*') if p.is_file() and p.suffix in ['.xml','.obj','.npz','.json']}
report={'units':'cm_deg','version':'table_cleaning_regions_v1_proposal','source_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
 'scope':'range and conservative geometry only; no sampling method, production mutation, initialization, simulator or GPU',
 'tasks':{'PickDebris':{'hand':'right','initial':'pan+bin+3 loose pieces; brush absent','horizon':900},
          'DumpDustpan':{'hand':'right','initial':'pan+bin+3 pieces in pan by default','horizon':600},
          'Long':{'hand':'right','initial':'same loose scene as PickDebris','horizon':1200}},
 'ranges':DOM,'geometry':GEOMETRY,'pairwise_checks':PAIRS,'reach_heuristic':REACH,
 'loaded_pan':native_floor,'debris_footprint_radius_cm':float(np.linalg.norm(debris[:,:2],axis=1).max()),
 'proof':'Analytic continuous yaw extrema of every source mesh / added collision vertex. Pan sleeve enclosed by cuboid. Bin includes source mesh, floor slabs and all 24 tapered wall panels. Pairwise AABB separating axis gaps >=2cm.',
 'limitations':['Source GLB plus procedural shapes, not actual cooked CoACD hulls; source convex hull of full mesh contains ordinary convex parts but backend preprocessing tolerance not validated',
 'No proof of CoACD containment after cooking; backend hull checks required before final no-overlap acceptance',
 'No robot collision/IK, settling or task feasibility; tall bin pour clearance and loaded-pan stability need separate checks',
 'Static initialization envelopes only: do not reserve an arbitrary dustpan carry/tip trajectory',
 'Dump native loaded debris is not independently partitioned in world coordinates; intentional containment',
 'Table boundary uses shared rig historical measurement, not a fresh reset',
 'Bin angular range is geometric proposal: current bin builder/root has no yaw initialization option',
 'Current pan/debris yaw reset helpers may accumulate from current pose; deterministic explicit variation not implemented'],
 'asset_identity':identity,'local_file_hashes':hashes}
(OUT/'DESIGN.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

font=Path('C:/Windows/Fonts/msyh.ttc')
if font.exists():font_manager.fontManager.addfont(str(font));plt.rcParams['font.family']=font_manager.FontProperties(fname=str(font)).get_name()
plt.rcParams.update({'font.size':11,'axes.unicode_minus':False})
def setup(ax,lim):
    ax.set_facecolor('#f6f3eb');ax.add_patch(Rectangle(table[0],*(table[1]-table[0]),fc='#e7dfcb',ec='#605c50',lw=2))
    ax.set(xlim=lim[0],ylim=lim[1],aspect='equal',xlabel='世界 X（cm）',ylabel='世界 Y（cm）');ax.grid(alpha=.18)
def draw(ax,names,focus=None):
    for k in names:
        d=DOM[k];b=ENV[k];color=COLORS[k];xy=[sum(d['x'])/2,sum(d['y'])/2]
        ax.add_patch(Rectangle(b[0],*(b[1]-b[0]),fc=color,ec=color,hatch='//',alpha=.20))
        ax.add_patch(Rectangle((d['x'][0],d['y'][0]),d['x'][1]-d['x'][0],d['y'][1]-d['y'][0],fc='#2087c9',ec='#2087c9',alpha=.35))
        p=POINTS[k][:,:2];p=p[ConvexHull(p).vertices]+xy
        ax.add_patch(Polygon(p,fc=color,ec='#534c40',alpha=.8))
        label=k[-1] if k.startswith('debris') else LABEL[k]
        ax.text(xy[0]+1,xy[1]+2,label,fontsize=10,weight='bold')
        ax.scatter(*xy,c='#c83942',s=24,zorder=8)
        if focus is None or focus==k:
            for i,(x,y) in enumerate(product(d['x'],d['y'])):
                ax.scatter(x,y,facecolor='white',edgecolor='#292e2c',s=24,zorder=9)
                if focus is not None:ax.annotate(str(i),(x,y),xytext=(3,3),textcoords='offset points')
def figure(title,subtitle,names,filename,focus=None):
    fig,axes=plt.subplots(1,2,figsize=(16,9),gridspec_kw={'width_ratios':[1,1.2]});fig.patch.set_facecolor('#f6f3eb')
    fig.subplots_adjust(top=.78,bottom=.17,wspace=.24);fig.text(.06,.93,title,fontsize=25,weight='bold');fig.text(.06,.87,subtitle,fontsize=12)
    setup(axes[0],((-105,85),(-130,130)));setup(axes[1],((-45,25),(-90,48)))
    for ax in axes:draw(ax,names,focus)
    axes[0].scatter(-87,-22,marker='+',c='#292e2c');axes[0].text(-100,-15,'右臂根')
    axes[0].set_title('完整桌面与布局',loc='left',weight='bold');axes[1].set_title('等比例局部 / 完整占地包络',loc='left',weight='bold')
    fig.legend(handles=[Patch(fc='#2087c9',alpha=.35,label='原点采样域'),Patch(fc='#b99568',alpha=.2,hatch='//',label='全部位置和转角占地包络')],loc='upper right',bbox_to_anchor=(.96,.995),ncol=2)
    fig.text(.06,.08,'源码几何分区检查通过；未验证机器人可达、碰撞烹制、释放稳定或倾倒路径。图中红点为新域中心，不是 native。',fontsize=11)
    fig.savefig(OUT/filename,dpi=160);plt.close(fig)
figure('Table Cleaning / 全物体互不交叉分区','PickDebris / Long · 右手 · 簸箕、桶、3块桌面碎屑；刷子未加载',list(DOM),'01_overall.png')
figure('簸箕 / XY 与朝向联合范围','X −28～−7 cm；Y −65～−46 cm；相对原生朝向 yaw ±45°',list(DOM),'02_pan.png','pan')
figure('垃圾桶 / XY 与朝向联合范围','X −29～−5 cm；Y +4～+26 cm；相对原生朝向 yaw ±90°',list(DOM),'03_bin.png','bin')
figure('桌面碎屑 / 三块分别分区','每块独立矩形；完整 yaw −180°～+180°；各块及容器占地包络保持分离',list(DOM),'04_debris.png','debris_1')
print(json.dumps({'ranges':DOM,'pairs':PAIRS,'reach':REACH,'loaded':native_floor},ensure_ascii=False,indent=2))
