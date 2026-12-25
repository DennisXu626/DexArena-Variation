"""PackageOpening joint geometry ranges, no sampling, resets, GPU or simulator."""
from pathlib import Path
from itertools import product
import ast, csv, hashlib, json
import xml.etree.ElementTree as ET
import numpy as np
from scipy.spatial import ConvexHull
from scipy.spatial.transform import Rotation
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon
from matplotlib import font_manager

ROOT=Path(__file__).resolve().parents[2]
ASSETS=ROOT/'outputs/package_position_assets'
OUT=ROOT/'docs/variation/evidence/package_regions_v1'
OUT.mkdir(parents=True,exist_ok=True)
SOURCE=ROOT/'tasks/package_opening/package_opening_long.py'
tree=ast.parse(SOURCE.read_text(encoding='utf-8'))
def literal(name,body=tree.body):
    for n in body:
        if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in n.targets):return ast.literal_eval(n.value)
        if isinstance(n,ast.AnnAssign) and isinstance(n.target,ast.Name) and n.target.id==name:return ast.literal_eval(n.value)
    raise KeyError(name)
cfg=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='PackageSceneConfig')
scale=literal('box_scale',cfg.body);closed=np.array(literal('closed_box',cfg.body));opened=np.array(literal('fully_open_box',cfg.body))
offset=np.array(literal('MOBILE_LAYOUT_OFFSET_XY'))*100
native_box=np.array(literal('box_xy',cfg.body))*100+offset
native_plate=np.array(literal('plate_pos',cfg.body))[:2]*100+offset
ns={'np':np,'ET':ET,'Path':Path,'FLAP_TAB_SIZE':literal('FLAP_TAB_SIZE')}
func=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_flap_tab_pose')
exec(compile(ast.Module(body=[func],type_ignores=[]),str(SOURCE),'exec'),ns)

def vec(e,key,default=(0,0,0)):return np.fromstring(e.get(key,' '.join(map(str,default))),sep=' ') if e is not None else np.array(default,dtype=float)
def corners(half):return np.array(list(product(*[(-s,s) for s in half])))
def vertices(path):return np.array([[float(x) for x in ln.split()[1:4]] for ln in path.read_text().splitlines() if ln.startswith('v ')])
def rz(yaw):return Rotation.from_euler('z',yaw,degrees=True).as_matrix()
urdf_path=ASSETS/'package/mobility.urdf';urdf=ET.parse(urdf_path).getroot()
links={l.get('name'):l for l in urdf.findall('link')};joints={j.find('child').get('link'):j for j in urdf.findall('joint')}
local={};visual_missing=[]
for name,link in links.items():
    chunks=[]
    for geom in [*link.findall('collision'),*link.findall('visual')]:
        shape=geom.find('geometry');mesh=shape.find('mesh');o=geom.find('origin')
        if mesh is not None:
            path=urdf_path.parent/mesh.get('filename')
            if not path.exists():visual_missing.append(str(path));continue
            p=vertices(path)*vec(mesh,'scale',(1,1,1))
        else:p=corners(vec(shape.find('box'),'size')/2)
        r=Rotation.from_euler('xyz',vec(o,'rpy')).as_matrix();chunks.append((p@r.T+vec(o,'xyz'))*scale*100)
    if name in ('link_0','link_1'):
        center,half,q=ns['_flap_tab_pose'](urdf_path,name,scale)
        r=Rotation.from_quat([q[1],q[2],q[3],q[0]]).as_matrix()
        chunks.append((corners(half)@r.T+center)*100)
    if chunks:local[name]=np.unique(np.vstack(chunks),axis=0)
assert not visual_missing,visual_missing

def parent_transform(name):
    if name=='base':return np.eye(3),np.zeros(3)
    j=joints[name];assert j.get('type')=='fixed'
    r,p=parent_transform(j.find('parent').get('link'));o=j.find('origin')
    return r@Rotation.from_euler('xyz',vec(o,'rpy')).as_matrix(),p+r@vec(o,'xyz')*scale*100
def part(name,q):
    j=joints[name];r,p=parent_transform(j.find('parent').get('link'));o=j.find('origin');r=r@Rotation.from_euler('xyz',vec(o,'rpy')).as_matrix()
    center=p+parent_transform(j.find('parent').get('link'))[0]@vec(o,'xyz')*scale*100
    jr=Rotation.from_rotvec(vec(j.find('axis'),'xyz')*q).as_matrix() if j.get('type')=='revolute' else np.eye(3)
    return local[name]@jr.T@r.T+center

body=part('link_2',0);closed_parts={'link_2':body};sweep_parts=[body];errors={};ranges={};lever={}
for i,name in enumerate(('link_0','link_1')):
    j=joints[name];lim=j.find('limit');lo,hi=float(lim.get('lower')),float(lim.get('upper'));ranges[name]=[lo,hi]
    n=int(np.ceil((hi-lo)/np.deg2rad(.1)))+1;angles=np.linspace(lo,hi,n)
    axis=vec(j.find('axis'),'xyz');axis/=np.linalg.norm(axis)
    radius=float(np.linalg.norm(local[name]-np.outer(local[name]@axis,axis),axis=1).max());lever[name]=radius
    errors[name]=radius*(angles[1]-angles[0])/2
    points=np.vstack([part(name,q) for q in angles]);sweep_parts.append(points[ConvexHull(points[:,:2]).vertices])
    closed_parts[name]=part(name,closed[i])
sweep=np.vstack(sweep_parts);sweep=sweep[ConvexHull(sweep[:,:2]).vertices];error=max(errors.values())

def mjcf(folder,visual):
    root=ET.parse(folder/'model.xml').getroot();meshes={m.get('name'):m for m in root.findall('./asset/mesh')};chunks=[]
    for b in root.findall('.//body'):assert not set(b.attrib)&{'pos','quat','euler'}
    for g in root.findall('./worldbody//geom'):
        if (g.get('group')=='1')!=visual:continue
        assert not set(g.attrib)&{'pos','quat','euler'}
        m=meshes[g.get('mesh')];assert np.allclose(vec(m,'refquat',(1,0,0,0)),[1,0,0,0])
        chunks.append(vertices(folder/m.get('file'))*vec(m,'scale',(1,1,1))*100)
    return np.vstack(chunks)
apple=mjcf(ASSETS/'apple_0',True) # Actual collision is the convex hull of the visual.
plate=np.vstack([mjcf(ASSETS/'plate_1',False),mjcf(ASSETS/'plate_1',True)])

def arc_bounds(points,degrees):
    p=points[:,:2];a,b=np.deg2rad(degrees);phase=np.arctan2(p[:,1],p[:,0]);radius=np.linalg.norm(p,axis=1);out=[]
    for off in (0,-np.pi/2):
        phi=phase+off;values=[radius*np.cos(phi+a),radius*np.cos(phi+b)]
        for k in range(-4,5):
            t=k*np.pi-phi;values.append(np.where((t>=a)&(t<=b),radius*((-1.)**k),np.nan))
        zz=np.vstack(values);out.append([float(np.nanmin(zz)),float(np.nanmax(zz))])
    return np.array(out).T

DOM={'box':{'x':[-18,2],'y':[-26,-8],'yaw':[-45,45]},
     'plate':{'x':[-32,-14],'y':[28,40],'yaw':[-180,180]}}
POINTS={'box':sweep,'plate':plate};ENV={};geometry={}
table=np.array([[-42.450020474,-120.90002076],[78.450021905,120.90002076]])
for name,d in DOM.items():
    bounds=arc_bounds(POINTS[name],d['yaw']);pad=error if name=='box' else 0;bounds+=np.array([[-pad,-pad],[pad,pad]])
    world=bounds+np.array([[d['x'][0],d['y'][0]],[d['x'][1],d['y'][1]]]);ENV[name]=world
    margin=float(min((world[0]-table[0]).min(),(table[1]-world[1]).min()))
    assert margin>=1,(name,'table',margin,bounds)
    geometry[name]={'local_full_yaw_bounds_cm':bounds.tolist(),'world_all_combinations_bounds_cm':world.tolist(),'table_margin_cm':margin}
gaps=np.maximum(ENV['plate'][0]-ENV['box'][1],ENV['box'][0]-ENV['plate'][1]);axis=int(gaps.argmax());gap=float(gaps[axis])
assert gap>=2,('box-plate',gap,ENV)

# Actual inward faces of four thick walls, not an assumed symmetric carton.
walls={}
for col in links['link_2'].findall('collision'):
    if col.get('name') is None:continue
    points=corners(vec(col.find('geometry/box'),'size')/2)+vec(col.find('origin'),'xyz')
    r,p=parent_transform('link_2');walls[col.get('name')]=points*scale*100@r.T+p
inner=np.zeros((2,2));walls4=[v for k,v in walls.items() if k!='thick_bottom']
for axis_index in (0,1):
    pair=sorted(walls4,key=lambda v:np.ptp(v[:,axis_index]))[:2];pair=sorted(pair,key=lambda v:v[:,axis_index].mean())
    inner[0,axis_index]=pair[0][:,axis_index].max();inner[1,axis_index]=pair[1][:,axis_index].min()
APPLE={'x':[-4,5],'y':[-4.5,4.5],'yaw':[-180,180],'frame':'box root local cm'}
ab=arc_bounds(apple,APPLE['yaw']);aw=ab+np.array([[APPLE['x'][0],APPLE['y'][0]],[APPLE['x'][1],APPLE['y'][1]]])
apple_margin=float(min((aw[0]-inner[0]).min(),(inner[1]-aw[1]).min()));assert apple_margin>=1.5
root_z=(.391345+.02+.004)*scale*100
floor_z=root_z-.165803*scale*100
apple_z=floor_z+literal('apple_half_height',cfg.body)*100+.2
apple_world_z=apple[:,2]+apple_z
closed_low=min(closed_parts[k][:,2].min() for k in ['link_0','link_1'])+root_z
closed_apple_gap=float(closed_low-apple_world_z.max())
assert closed_apple_gap>0

report={'version':'package_regions_v1_proposal','units':'cm_deg','status':'offline_geometry_only_no_sampling_or_runtime_changes',
 'tasks':{'OpenPackage':{'hand':'both','objects':['package only'],'initial':'both flaps closed','horizon':500},
          'ExtractApple':{'hand':'right','objects':['package','apple','plate'],'initial':'both flaps about 110deg open; apple inside','horizon':700},
          'Long':{'hand':'both for opening; right for extraction','objects':['package','apple','plate'],'initial':'closed flaps with apple inside','horizon':800}},
 'native_box_xy_cm':native_box.tolist(),'native_plate_xy_cm':native_plate.tolist(),'mobile_layout_offset_cm':offset.tolist(),
 'ranges':DOM,'geometry':geometry,'box_plate_gap_cm':gap,'separating_axis':'XY'[axis],
 'flap_joint_ranges_rad':ranges,'closed_qpos':closed.tolist(),'open_qpos':opened.tolist(),'flap_discretization_error_cm':errors,
 'sweep_note':'Independent joints: each flap swept through its full physical joint limits, other flap need not move synchronously. Union of independent link envelopes covers arbitrary asynchronous combinations.',
 'apple_local':APPLE,'apple_inner_walls_xy_cm':inner.tolist(),'apple_full_yaw_local_bounds_cm':ab.tolist(),
 'apple_min_wall_axis_margin_cm':apple_margin,'apple_initial_bottom_above_cfg_floor_cm':float(apple_world_z.min()-floor_z),
 'apple_to_closed_flap_global_z_gap_cm':closed_apple_gap,
 'limits':['No robot collision/IK, physical release, runtime cooked hulls or VR; geometry pass is not reachability',
 'Full flap envelope includes angles far past task entry 110deg, including mechanical upper limits that fold back over the carton',
 'Apple and carton intentional containment; wall XY and initial closed lid height are checked, not a complete moving-flap vs apple 3D collision proof',
 'Plate is kinematic and collision contains rim; plate range is not the apple placement success radius (strictly <5cm)',
 'Apple height remains original, not randomized; food-floor contact still needs backend settling check',
 'Current apple layout transform does not expose local offsets/yaw; integration not implemented',
 'Old report uses pre-MOBILE_LAYOUT_OFFSET coordinates (8,8)/(8,54), not current native values; do not reuse as current baseline',
 'Table dimensions reused from shared rig historical measurement, not fresh Package reset'],
 'source_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'tasks/package_opening').glob('*.py')},
 'asset_sha256':{str(p.relative_to(ASSETS)):hashlib.sha256(p.read_bytes()).hexdigest() for p in ASSETS.rglob('*') if p.is_file() and p.suffix in ['.obj','.xml','.urdf']}}
(OUT/'DESIGN.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
with (OUT/'BOUNDARIES.csv').open('w',newline='',encoding='utf-8-sig') as f:
    w=csv.writer(f);w.writerow(['object','point_id','x_cm','y_cm','yaw_offset_deg','status'])
    for name,d in {**DOM,'apple_local':APPLE}.items():
        angles=d['yaw'] if name=='box' else [-180,-135,-90,-45,0,45,90,135]
        for i,(x,y,yaw) in enumerate(product(d['x'],d['y'],angles)):w.writerow([name,f'{name}-B{i}',x,y,yaw,'not_initialized'])
with (OUT/'CLEARANCES.csv').open('w',newline='',encoding='utf-8-sig') as f:
    w=csv.writer(f);w.writerow(['condition','min_margin_cm']);w.writerows([
        ['box_full_sweep_vs_plate',gap],['box_sweep_vs_table',geometry['box']['table_margin_cm']],
        ['plate_vs_table',geometry['plate']['table_margin_cm']],['apple_vs_inner_wall_xy',apple_margin],
        ['apple_vs_closed_flaps_z',closed_apple_gap]])

font=Path('C:/Windows/Fonts/msyh.ttc')
if font.exists():font_manager.fontManager.addfont(str(font));plt.rcParams['font.family']=font_manager.FontProperties(fname=str(font)).get_name()
plt.rcParams.update({'font.size':11,'axes.unicode_minus':False})
colors={'box':'#b89573','plate':'#78a08e'};labels={'box':'包装盒','plate':'接收盘'}
def setup(ax,lim):
    ax.set_facecolor('#f6f3eb');ax.add_patch(Rectangle(table[0],*(table[1]-table[0]),fc='#e7dfcb',ec='#605c50',lw=2));ax.set(xlim=lim[0],ylim=lim[1],aspect='equal',xlabel='世界 X（cm）',ylabel='世界 Y（cm）');ax.grid(alpha=.18)
def draw(ax,focus=None):
    for name,d in DOM.items():
        b=ENV[name];xy=np.array([sum(d['x'])/2,sum(d['y'])/2]);ax.add_patch(Rectangle(b[0],*(b[1]-b[0]),fc=colors[name],ec=colors[name],alpha=.2,hatch='//'))
        ax.add_patch(Rectangle((d['x'][0],d['y'][0]),d['x'][1]-d['x'][0],d['y'][1]-d['y'][0],fc='#2087c9',ec='#2087c9',alpha=.35))
        p=np.vstack(list(closed_parts.values())) if name=='box' else plate
        p=p[:,:2];p=p[ConvexHull(p).vertices]+xy;ax.add_patch(Polygon(p,fc=colors[name],ec='#594f42',alpha=.85));ax.text(xy[0]+1,xy[1]+2,labels[name],weight='bold')
        ax.scatter(*xy,c='#c83942',s=24,zorder=8)
        if focus is None or focus==name:
            for x,y in product(d['x'],d['y']):ax.scatter(x,y,facecolor='white',edgecolor='#292e2c',s=24,zorder=9)
for title,filename,focus in [('Package Opening / 整体保守分区','01_overall.png',None),('包装盒 / XY 与转角联合范围','02_box.png','box'),('接收盘 / XY 与转角联合范围','03_plate.png','plate')]:
    fig,axes=plt.subplots(1,2,figsize=(16,9),gridspec_kw={'width_ratios':[1,1.3]});fig.patch.set_facecolor('#f6f3eb');fig.subplots_adjust(top=.79,bottom=.17,wspace=.25)
    fig.text(.06,.93,title,fontsize=25,weight='bold');fig.text(.06,.87,'两盖独立全机械行程 + 拉片 + 连续根 yaw；蓝域为原点允许范围，斜线为完整包络')
    setup(axes[0],((-105,85),(-130,130)));setup(axes[1],((-48,35),(-58,65)))
    for ax in axes:draw(ax,focus)
    axes[0].scatter([-87,-87],[22,-22],c='#292e2c',marker='+');axes[0].text(-102,30,'左右臂根');axes[0].set_title('完整桌面',loc='left',weight='bold');axes[1].set_title('等比例局部 / 完整扫掠与盘区分离',loc='left',weight='bold')
    fig.text(.06,.08,'源码几何候选；未验证机器人可达、烹制形状、释放稳定或操作轨迹。红点为新域中心，不是 native。',fontsize=11)
    fig.savefig(OUT/filename,dpi=160);plt.close(fig)
fig,ax=plt.subplots(figsize=(8,8));fig.patch.set_facecolor('#f6f3eb');ax.set_facecolor('#f6f3eb')
ax.add_patch(Rectangle(inner[0],*(inner[1]-inner[0]),fc='#e7dfcb',ec='#605c50',lw=2))
ax.add_patch(Rectangle((APPLE['x'][0],APPLE['y'][0]),np.ptp(APPLE['x']),np.ptp(APPLE['y']),fc='#2087c9',ec='#2087c9',alpha=.3))
for x,y in product(APPLE['x'],APPLE['y']):
    p=apple[:,:2];p=p[ConvexHull(p).vertices]+[x,y];ax.add_patch(Polygon(p,fill=False,ec='#b35f47'));ax.scatter(x,y,facecolor='white',edgecolor='#292e2c')
ax.scatter(.5,0,c='#c83942');ax.set(xlim=(-13,14),ylim=(-13,14),aspect='equal',xlabel='盒根局部 X（cm）',ylabel='盒根局部 Y（cm）',title='苹果 / 盒内局部域与完整轮廓');ax.grid(alpha=.18);fig.tight_layout();fig.savefig(OUT/'04_apple_local.png',dpi=160);plt.close(fig)
print(json.dumps({k:report[k] for k in ['native_box_xy_cm','native_plate_xy_cm','ranges','geometry','box_plate_gap_cm','apple_min_wall_axis_margin_cm','apple_to_closed_flap_global_z_gap_cm']},ensure_ascii=False,indent=2))
