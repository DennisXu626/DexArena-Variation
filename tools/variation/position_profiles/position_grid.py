"""World-space collision, fixed-camera and bounded-arm geometry on whole XY/yaw cells."""
from contextlib import closing
from functools import lru_cache
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

import gymnasium as gym
import numpy as np
from scipy.spatial import ConvexHull, cKDTree
from scipy.spatial.transform import Rotation
from scipy.stats import qmc

from .geometry import UnavailableLayout, rotation
from .rectangles import maximum_rectangle

GRID_MM = 10
PINCH_TOL_M = .015
SIGNS = np.array(list(product((-1,1), repeat=3)))


def cameras(env):
    out = []
    sensors = list(env._default_sensor_configs)
    external = env._default_human_render_camera_configs
    sensors.extend(external if isinstance(external,(tuple,list)) else [external])
    for cfg in sensors:
        if cfg.mount is not None:
            continue
        tf = cfg.pose.to_transformation_matrix()[0].cpu().numpy().astype(float)
        ty = np.tan(cfg.fov / 2)
        tx = ty * cfg.width / cfg.height
        # SAPIEN camera convention: +X forward, +Y left, +Z up.
        normals = np.array([[tx, 1, 0], [tx, -1, 0], [ty, 0, 1], [ty, 0, -1], [1, 0, 0], [-1, 0, 0]])
        limits = np.array([0., 0., 0., 0., cfg.near, -cfg.far])
        scales = np.linalg.norm(normals, axis=1)
        out.append((cfg.uid, tf[:3, 3], normals @ tf[:3, :3].T / scales[:, None], limits / scales, cfg.height / (2 * ty)))
    return out



def forward(q, model, jacobian=False):
    origins, axes, home, _, tip = model
    r = np.broadcast_to(np.eye(3), (len(q), 3, 3)).copy()
    p = np.zeros((len(q), 3))
    world_origins, world_axes = [], []
    for j, (origin, axis) in enumerate(zip(origins, axes)):
        jpos = r @ origin + p
        if jacobian:
            world_origins.append(jpos)
            world_axes.append(r @ axis)
        r = r @ Rotation.from_rotvec((q[:, j] - home[j])[:, None] * axis).as_matrix()
        p = jpos - r @ origin
    tip = r @ tip + p
    if jacobian:
        jac = np.cross(np.stack(world_axes, 1), tip[:, None] - np.stack(world_origins, 1))
        return tip, jac.swapaxes(1, 2)
    return tip



def unique_hull(points):
    points = np.unique(np.round(np.concatenate(points),9),axis=0)
    return points[ConvexHull(points).vertices]


def body_vertices(actor):
    """Convex collision solids from the simulator, in world metres."""
    links = getattr(actor,"links",None)
    result=[]
    for part in links if links is not None else (actor,):
        body=part._bodies[0]
        link=part.pose.to_transformation_matrix()[0].cpu().numpy()
        for shape in body.get_collision_shapes():
            kind=type(shape).__name__
            if hasattr(shape,"half_size"):
                points=SIGNS*np.asarray(shape.half_size)
            elif hasattr(shape,"vertices"):
                points=np.asarray(shape.vertices)*np.asarray(shape.scale)
            elif kind.endswith("Sphere"):
                points=SIGNS*shape.radius
            elif hasattr(shape,"half_length") and hasattr(shape,"radius"):
                # Axial primitives use +X in SAPIEN. Circumscribe the cross section.
                a=np.arange(32)*2*np.pi/32
                yz=shape.radius*np.column_stack((np.cos(a),np.sin(a)))/np.cos(np.pi/32)
                height=shape.half_length+(shape.radius if kind.endswith("Capsule") else 0.)
                points=np.vstack([np.column_stack((np.full(32,x),yz)) for x in (-height,height)])
            else:
                raise ValueError(f"Unmeasured collision solid {kind}")
            tf=link @ shape.local_pose.to_transformation_matrix()
            result.append(points @ tf[:3,:3].T + tf[:3,3])
    return result


def get_table(base):
    points=np.concatenate(body_vertices(base.table_scene.table))
    return np.array([points[:,:2].min(0),points[:,:2].max(0)])


def turn(points,angle):
    out=np.array(points,dtype=float,copy=True)
    out[...,:2]=out[...,:2] @ rotation(angle).T
    return out


def chain(base,hand,index_only):
    robot=base.agent.robot
    controllers=base.agent.controller.controllers
    arm=controllers.get(hand+"_arm",controllers.get("arm"))
    frames=np.array([j.global_pose.raw_pose[0].cpu().numpy() for j in arm.joints])
    axes=Rotation.from_quat(frames[:,[4,5,6,3]]).as_matrix()[:,:,0]
    fingers=["index"] if index_only else ["index","thumb"]
    tip=np.mean([robot.links_map[f"{hand}_{f}_fingertip"].pose.p[0].cpu().numpy() for f in fingers],axis=0)
    return frames[:,:3].astype(float),axes,robot.qpos[0,arm.active_joint_indices].cpu().numpy(),         robot.get_qlimits()[0,arm.active_joint_indices].cpu().numpy(),tip


class Reach:
    """Each accepted witness is an FK evaluated at a joint-limited configuration."""
    def __init__(self,model):
        self.model=model
        self.q=qmc.scale(qmc.Sobol(7,scramble=False).random_base2(16),*model[3].T)
        self.tree=cKDTree(forward(self.q,model))
        self.layers={}

    def layer(self,z,centres):
        key=round(float(z),6)
        if key not in self.layers:
            # The reach witness mesh must be finer than the centre grid.
            # Otherwise a translated hole half way between two witness columns
            # can lose every cell at a heading even in the middle of the workspace.
            lo,hi=centres.min(0)-.24,centres.max(0)+.24
            xx,yy=np.meshgrid(np.arange(lo[0],hi[0]+.002,.004),np.arange(lo[1],hi[1]+.002,.004))
            goals=np.column_stack((xx.ravel(),yy.ravel(),np.full(xx.size,key)))
            d,idx=self.tree.query(goals)
            # Beyond this distance retain the original Sobol witness.
            near=d<.075
            qq=self.q[idx[near]].copy()
            goals=goals[near]
            for _ in range(7):
                tip,j=forward(qq,self.model,True)
                err=goals-tip
                active=np.linalg.norm(err,axis=1)>.0004
                if not active.any():break
                jac=j[active]
                dq=(jac.swapaxes(1,2) @ np.linalg.solve(jac @ jac.swapaxes(1,2)+.00012*np.eye(3),
                                                     err[active,:,None]))[:,:,0]
                qq[active]=np.clip(qq[active]+np.clip(dq,-.17,.17),*self.model[3].T)
            self.layers[key]=cKDTree(np.vstack([forward(qq,self.model),self.tree.data]))
        return self.layers[key]

    def test(self,centres,point,uncertainty):
        tree=self.layer(point[2],centres)
        goal=np.column_stack((centres+point[:2],np.full(len(centres),point[2])))
        return tree.query(goal,distance_upper_bound=PINCH_TOL_M-uncertainty)[0]<=PINCH_TOL_M-uncertainty


def hull_xy(vertices):
    xy=np.asarray(vertices)[:,:2]
    return xy[ConvexHull(xy).vertices]


def separated(centres,polygon,other,gap):
    """A separating axis for an entire cell and heading interval."""
    broad=np.any((centres+polygon.min(0)>=other.max(0)+gap) |
                 (centres+polygon.max(0)<=other.min(0)-gap),axis=1)
    if broad.all():return broad
    edges=np.vstack([np.roll(p,-1,axis=0)-p for p in (polygon,other)])
    n=np.column_stack((-edges[:,1],edges[:,0]))
    n=n[np.linalg.norm(n,axis=1)>1e-10]
    n/=np.linalg.norm(n,axis=1)[:,None]
    pa,pb=polygon@n.T,other@n.T
    move=centres[~broad]@n.T
    diff=np.maximum(move+pa.min(0)-pb.max(0),pb.min(0)-pa.max(0)-move)
    broad[~broad]=np.max(diff,axis=1)>=gap
    return broad


def outside_box(eye,end,lo,hi):
    d=end-eye
    flat=abs(d)<1e-12
    inv=np.divide(1.,d,out=np.zeros_like(d),where=~flat)
    a,b=(lo-eye)*inv,(hi-eye)*inv
    t0=np.where(flat,-np.inf,np.minimum(a,b)).max(-1)
    t1=np.where(flat,np.inf,np.maximum(a,b)).min(-1)
    return np.any(flat & ((eye<lo)|(eye>hi)),axis=-1) | (np.maximum(0.,t0)>np.minimum(1.,t1))


def in_view(centres,vertices,features,views,pad,angle_error,blockers):
    """Use a projected physical feature diameter and a clear camera-to-centre ray."""
    good=np.zeros(len(centres),dtype=bool)
    for _,eye,planes,offset,focal in views:
        margin=((vertices-eye)@planes.T).min(0)-offset
        framed=np.all(centres@planes[:,:2].T+margin>=pad,axis=1)
        forward_axis=planes[4]
        origin=np.column_stack((centres,np.zeros(len(centres))))
        for xyz,diameter in features:
            target=origin+xyz
            # A circle on the horizontal plane has a horizontal diameter normal
            # to the optical axis. Its two endpoints have equal optical depth.
            depth=(target-eye)@forward_axis
            framed &= (diameter*focal/np.maximum(1e-6,depth+pad)>=2.)
            for ob in blockers:
                framed &= hull_clear(eye,target,ob,pad)
        good |= framed
    return good


def snapshot(spec):
    tables=[];scenes={};arms={}
    for stage,hands in spec.SCENES.items():
        with closing(spec.calibration_scene(stage)) as base:
            base.reset(seed=17)
            tables.append(get_table(base))
            scenes[stage]=cameras(base)
            for hand in hands:
                arms[stage,hand]=Reach(chain(base,hand,spec.FAMILY=="office"))
            if stage=="Long":roles=spec.measured(base)
    table=np.stack((np.max(np.array(tables)[:,0],0),np.min(np.array(tables)[:,1],0)))
    return table,scenes,arms,roles


def prepare(spec,report,mask_path,plot_path):
    table,views,arms,roles=snapshot(spec)
    x,y=[np.arange(np.floor(lo*1000/GRID_MM),np.ceil(hi*1000/GRID_MM)+1,dtype=int)*GRID_MM for lo,hi in table.T]
    xx,yy=np.meshgrid((x[1:]+x[:-1])/2000,(y[1:]+y[:-1])/2000)
    centres=np.column_stack((xx.ravel(),yy.ravel()))
    grid_radius=GRID_MM/1000/np.sqrt(2)
    data=dict(x=x,y=y)
    meta=dict(family=spec.FAMILY,grid_mm=GRID_MM,table_m=table.tolist(),coordinate_frame="world XY",
              reach_tolerance_m=PINCH_TOL_M,tie_rule="lexicographic (xmin,ymin,xmax,ymax) in integer mm",
              method="Largest rectangle of certified whole cells in the intersection of the declared conditions.",
              source="Native collision solids, fixed cameras and bounded seven-joint forward kinematics.",
              calibration=spec.CALIBRATION,roles={},geometry={},cameras={})
    for stage,items in views.items():
        meta["cameras"][stage]=[[name,eye.tolist(),pl.tolist(),ofs.tolist(),fl] for name,eye,pl,ofs,fl in items]
    for role,params in roles.items():
        points=unique_hull([np.asarray(params["vertices"])])
        params["vertices"]=points
        meta["geometry"][role]=dict(vertices=points.tolist(),skin_m=params["skin"],
               features={k:[[np.asarray(xyz).tolist(),d] for xyz,d in c["visible"]] for k,c in params["conditions"].items()},
               tasks=[list(t) for t in params["tasks"]])
    for role,p in roles.items():
        edges=np.asarray(p["angles"])
        data[role+"_angles"]=edges
        neighbours=spec.NEIGHBOURS[role]
        blockers=[]
        for other,pose in neighbours.items():
            op=roles[other]
            obs=turn(op["vertices"],pose[2])+[*pose[:2],0.]
            if op["skin"]:
                obs=unique_hull([obs+s*op["skin"] for s in SIGNS])
            blockers.append(obs)
        states={}
        for cond,c in p["conditions"].items():
            independent=[];conditional=[]
            for low,high in zip(edges[:-1],edges[1:]):
                yaw=(low+high)/2
                vertices=turn(p["vertices"],yaw)
                angle=2*np.sin(np.radians(high-low)/4)
                angle_error=angle*np.linalg.norm(vertices[:,:2],axis=1).max()
                skin=p["skin"]
                xy_pad=GRID_MM/2000+angle_error+skin
                inside=np.all(centres+vertices[:,:2].min(0)>=table[0]+xy_pad,axis=1)
                inside &= np.all(centres+vertices[:,:2].max(0)<=table[1]-xy_pad,axis=1)
                targets=turn(c["reach"],yaw)
                features=[(turn(xyz,yaw),d) for xyz,d in c["visible"]]
                reach_ok=inside.copy()
                for stage,side in p["tasks"]:
                    model=arms[stage,side]
                    for goal in targets:
                        uncertainty=grid_radius+angle*np.linalg.norm(goal[:2])+p.get("target_play",0.)
                        reach_ok &= model.test(centres,goal,uncertainty)
                alone=reach_ok.copy();joint=reach_ok.copy()
                poly=hull_xy(vertices)
                for obstacle in blockers:
                    joint &= separated(centres,poly,hull_xy(obstacle),p["gap"]+grid_radius+angle_error+skin)
                for stage in dict(p["tasks"]):
                    pad=grid_radius+angle_error+skin
                    alone &= in_view(centres,vertices,features,views[stage],pad,angle_error,[])
                    joint &= in_view(centres,vertices,features,views[stage],pad,angle_error,blockers)
                independent.append(alone.reshape(xx.shape));conditional.append(joint.reshape(xx.shape))
            prefix=role+"_"+cond
            data[prefix]=np.asarray(independent);data[prefix+"_fixed"]=np.asarray(conditional)
            states[cond]=np.logical_and.reduce(conditional)
        common=np.logical_and.reduce(list(states.values()))
        fit=maximum_rectangle(common,x,y)
        fit.update(neighbours=neighbours,conditions=list(states),yaw_edges_deg=edges.tolist(),
                   gap_m=p["gap"],cell_counts=[int(v.sum()) for v in states.values()])
        meta["roles"][role]=fit
        print(role,fit["rectangle_mm"],fit["area_mm2"],"mm2",fit["whole_cells"],"/",fit["grid_cells"],flush=True)
    condition_fits(data,meta)
    data["metadata"]=np.array(json.dumps(meta,allow_nan=False))
    mask_path.parent.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(mask_path,**data)
    meta["mask_sha256"]=sha256(mask_path.read_bytes()).hexdigest()
    report.parent.mkdir(parents=True,exist_ok=True)
    report.write_text(json.dumps(meta,indent=1,allow_nan=False)+"\n")
    plot(data,meta,plot_path)
    return meta


def plot(data,meta,out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap
    from matplotlib.patches import Patch,Rectangle
    roles=meta["roles"]
    fig,axes=plt.subplots(1,len(roles),sharex=True,sharey=True,figsize=(4*len(roles),8),constrained_layout=True)
    for ax,(role,rec) in zip(axes,roles.items()):
        conditional=np.concatenate([data[role+"_"+c+"_fixed"] for c in rec["conditions"]])
        hull=np.any(conditional,axis=0).astype(int)+np.all(conditional,axis=0)
        ax.pcolormesh(data["x"],data["y"],hull,cmap=ListedColormap(["white","#c4dbe3","#287187"]),vmin=0,vmax=2)
        for layer,style in ((hull>0,"-"),(hull==2,":")):
            from matplotlib.collections import LineCollection
            x,y=data["x"],data["y"]
            lines=[]
            for j,i in zip(*np.nonzero(layer)):
                corners=[(x[i],y[j]),(x[i+1],y[j]),(x[i+1],y[j+1]),(x[i],y[j+1])]
                for k,(dj,di) in enumerate(((-1,0),(0,1),(1,0),(0,-1))):
                    jj,ii=j+dj,i+di
                    if not (0<=jj<layer.shape[0] and 0<=ii<layer.shape[1] and layer[jj,ii]):
                        lines.append([corners[k],corners[(k+1)%4]])
            ax.add_collection(LineCollection(lines,colors="#185264",linestyles=style,linewidths=.7))
        if rec["rectangle_mm"]:
            x0,y0,x1,y1=rec["rectangle_mm"]
            ax.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,fill=False,edgecolor="#b3412e",linewidth=1.6))
        ax.set(title=role.replace("_"," ").title(),xlabel="World X (mm)",aspect="equal")
    axes[0].set_ylabel("World Y (mm)")
    fig.legend(handles=[Patch(color="#c4dbe3",label="At least one condition"),Patch(color="#287187",label="Common domain"),
                        Patch(fill=False,edgecolor="#b3412e",label="Starting rectangle")],loc="outside lower center",ncol=3)
    fig.suptitle(meta["family"].replace("_"," ").title()+" geometry with the declared neighbours fixed")
    fig.savefig(out,dpi=145);plt.close(fig)


@lru_cache(maxsize=4)
def load(path):
    with np.load(path,allow_pickle=False) as f:data=dict(f)
    return data,json.loads(data["metadata"].item())


def allowed(data,role,condition,degrees):
    e=data[role+"_angles"]
    layers=(e[:-1]<=degrees)&(e[1:]>=degrees)
    return np.any(data[role+"_"+condition][layers],axis=0)


def require_cell(role,mask,data,xy):
    x,y=data["x"],data["y"]
    indices=[]
    for edges,value in zip((x,y),np.round(xy*1000,8)):
        a=max(0,np.searchsorted(edges,value,"left")-1)
        b=min(len(edges)-1,np.searchsorted(edges,value,"right"))
        indices.append(range(a,b))
    if not any(mask[j,i] for i in indices[0] for j in indices[1]):
        raise UnavailableLayout(f"{role} outside geometric cells","geometry:"+role)


def placement(draw,role,mask,data):
    jj,ii=np.nonzero(mask)
    if not len(ii):raise UnavailableLayout(f"No geometric cells for {role} under the requested conditions")
    x,y=data["x"],data["y"]
    lo=np.array([x[ii.min()],y[jj.min()]])/1000;hi=np.array([x[ii.max()+1],y[jj.max()+1]])/1000
    if role+"_xy_m" in draw.request or role+"_uv" in draw.request:
        xy=draw.xy(role,[lo,hi])
        require_cell(role,mask,data,xy)
    else:
        i=draw.rng.integers(len(ii));xy=(np.array([x[ii[i]],y[jj[i]]])+GRID_MM*draw.rng.random(2))/1000
        draw.sampled=True
        draw.used.update((role+"_xy_m",role+"_uv"));draw.bounds[role]=[lo.tolist(),hi.tolist()]
        draw.applied[role+"_uv"]=((xy-lo)/(hi-lo)).tolist()
    return xy


def joint(meta,poses,conditions):
    world={}
    for role,(xy,yaw) in poses.items():
        p=meta["geometry"][role]
        vertices=turn(p["vertices"],yaw)
        world[role]=vertices+[*xy,0.]
    for role,(xy,yaw) in poses.items():
        p=meta["geometry"][role]
        vertices=turn(p["vertices"],yaw)
        centres=np.array([xy])
        others=[]
        for name,obs in world.items():
            if name==role:continue
            skin=meta["geometry"][name]["skin_m"]
            if skin:obs=unique_hull([obs+s*skin for s in SIGNS])
            gap=meta["roles"][role]["gap_m"]+p["skin_m"]
            if not separated(centres,hull_xy(vertices),hull_xy(obs),gap).item():
                raise UnavailableLayout(f"{role} and {name} lack clearance","clearance:"+role+"/"+name)
            others.append(obs)
        f=[(turn(xyz,yaw),d) for xyz,d in p["features"][conditions[role]]]
        for stage in dict(p["tasks"]):
            views=[(n,np.array(eye),np.array(planes),np.array(offset),fl) for n,eye,planes,offset,fl in meta["cameras"][stage]]
            if not in_view(centres,vertices,f,views,p["skin_m"],0.,others).item():
                raise UnavailableLayout(f"{role} obscured in {stage}","view:"+role)

def hull_clear(eye,end,vertices,pad):
    """Clip sight lines against the half spaces of an inflated 3D collision hull."""
    eye,end=np.broadcast_arrays(eye,end)
    clear=outside_box(eye,end,vertices.min(0)-pad,vertices.max(0)+pad)
    indices=np.flatnonzero(~clear)
    if not len(indices):return clear
    planes=cached_planes(np.ascontiguousarray(vertices,dtype="float64").tobytes())
    normal=planes[:,:3]
    for batch in np.array_split(indices,max(1,int(np.ceil(len(indices)/2048)))):
        d=(end[batch]-eye[batch])@normal.T
        start=eye[batch]@normal.T+planes[:,3]-pad
        par=abs(d)<1e-12
        bound=np.divide(-start,d,out=np.zeros_like(d),where=~par)
        lo=np.maximum(0.,np.where(d< -1e-12,bound,-np.inf).max(1))
        hi=np.minimum(1.,np.where(d>1e-12,bound,np.inf).min(1))
        clear[batch]=np.any(par & (start>0),axis=1) | (lo>hi)
    return clear


@lru_cache(maxsize=128)
def cached_planes(vertices):
    hull=ConvexHull(np.frombuffer(vertices,dtype="float64").reshape(-1,3))
    return np.unique(hull.equations.round(10),axis=0)


def fixed_pose(data, meta):
    """Choose a reproducible fixed-neighbour witness from the native nominal poses."""
    roles = list(meta["roles"])
    conditions = {r: ("h11" if "h11" in meta["roles"][r]["conditions"] else "all") for r in roles}
    rng = np.random.default_rng(20261208)
    count = 16384
    xy, yaw, nominal, swept, radii = {}, {}, {}, {}, {}
    for role in roles:
        record = meta["roles"][role]
        native = next(v["neighbours"][role] for v in meta["roles"].values() if role in v["neighbours"])
        nominal[role], yaw[role] = np.array(native[:2]), native[2]
        common = np.logical_and.reduce(np.concatenate([data[role+"_"+c] for c in record["conditions"]]))
        j, i = np.nonzero(common)
        if not len(j):
            raise ValueError(f"No common geometric cells for {role}")
        pool = np.column_stack([data["x"][i]+GRID_MM/2, data["y"][j]+GRID_MM/2])/1000
        pool = pool[np.argsort(np.linalg.norm(pool-nominal[role],axis=1),kind="stable")]
        ranks = rng.integers(len(pool),size=count)
        ranks[:count//2] = np.minimum(len(pool)-1,rng.exponential(max(1,len(pool)/4),count//2)).astype(int)
        ranks[0] = 0
        xy[role] = pool[ranks].copy()
        if np.any(np.all(abs(pool-nominal[role]) <= GRID_MM/2000,axis=1)):
            xy[role][0] = nominal[role]
        p = meta["geometry"][role]
        e = data[role+"_angles"]
        verts = np.asarray(p["vertices"])
        radius = np.linalg.norm(verts[:,:2],axis=1).max()
        # The sagitta bounds the unsampled arc between the two exact end headings.
        radii[role] = p["skin_m"] + radius*(1-np.cos(np.radians(np.diff(e).max())/2))
        swept[role] = unique_hull([turn(verts,d) for d in e])
    valid = np.ones(count,dtype=bool)
    for i,role in enumerate(roles):
        for peer in roles[i+1:]:
            gap = max(meta["roles"][role]["gap_m"],meta["roles"][peer]["gap_m"])
            clearance = gap + radii[role] + radii[peer] + GRID_MM/1000/np.sqrt(2)
            valid &= separated(xy[role]-xy[peer],hull_xy(swept[role]),hull_xy(swept[peer]),clearance)
    # Neighbours must not obscure a target as its heading or hole changes.
    for role in roles:
        p, rec = meta["geometry"][role], meta["roles"][role]
        e = data[role+"_angles"]
        for lo, hi in zip(e[:-1],e[1:]):
            indices = np.flatnonzero(valid)
            if not len(indices):
                raise ValueError("No joint reference fixture certifies the geometry of all moving objects")
            h = (lo+hi)/2
            verts = turn(p["vertices"],h)
            pad = GRID_MM/1000/np.sqrt(2) + p["skin_m"] + 2*np.sin(np.radians(hi-lo)/4)*np.linalg.norm(verts[:,:2],axis=1).max()
            feature_values = {(tuple(v),d) for c in rec["conditions"] for v,d in p["features"][c]}
            feats = [(turn(v,h),d) for v,d in sorted(feature_values)]
            here = xy[role][indices]
            for stage in dict(p["tasks"]):
                seen = np.zeros(len(indices),dtype=bool)
                for name,eye,planes,ofs,fl in meta["cameras"][stage]:
                    v = (name,np.array(eye),np.array(planes),np.array(ofs),fl)
                    usable = in_view(here,verts,feats,[v],pad,0.,[])
                    for peer in roles:
                        if peer == role: continue
                        shift = np.column_stack([xy[peer][indices],np.zeros(len(indices))])
                        origin = np.column_stack([here,np.zeros(len(indices))])-shift
                        for pt,_ in feats:
                            usable &= hull_clear(v[1]-shift,origin+pt,swept[peer],pad+radii[peer])
                    seen |= usable
                valid[indices] &= seen
    if not valid.any():
        raise ValueError("No common visible, reachable and separated reference fixture")
    cost = sum(np.sum((xy[r]-nominal[r])**2,axis=1) for r in roles)
    best = int(np.argmin(np.where(valid,cost,np.inf)))
    meta["neighbour_candidate_count"] = count
    meta["neighbour_valid_count"] = int(valid.sum())
    return {r:[*xy[r][best].tolist(),yaw[r]] for r in roles},conditions


def condition_fits(data,meta):
    fixed,conditions=fixed_pose(data,meta)
    meta["fixed_layout_m_deg"]=fixed
    meta["fixed_conditions"]=conditions
    meta["neighbour_selection"]="Minimum squared distance to native nominal locations among 16384 seeded proposals certified for rotating outlines, sight lines and reach."
    x,y=data["x"],data["y"]
    xx,yy=np.meshgrid((x[1:]+x[:-1])/2000,(y[1:]+y[:-1])/2000)
    centres=np.column_stack((xx.ravel(),yy.ravel()))
    centres3=np.column_stack((centres,np.zeros(len(centres))))
    baseline={r:turn(meta["geometry"][r]["vertices"],pose[2])+[*pose[:2],0.] for r,pose in fixed.items()}
    views={stage:[(n,np.array(eye),np.array(planes),np.array(ofs),fl) for n,eye,planes,ofs,fl in values]
           for stage,values in meta["cameras"].items()}
    for role,rec in meta["roles"].items():
        p=meta["geometry"][role]
        neighbours={r:v for r,v in fixed.items() if r!=role}
        blockers=[baseline[r] for r in neighbours]
        states={c:[] for c in rec["conditions"]}
        e=data[role+"_angles"]
        for bi,(lo,hi) in enumerate(zip(e[:-1],e[1:])):
            yaw=(lo+hi)/2;vertices=turn(p["vertices"],yaw);poly=hull_xy(vertices)
            pad=GRID_MM/1000/np.sqrt(2)+2*np.sin(np.radians(hi-lo)/4)*np.linalg.norm(vertices[:,:2],axis=1).max()+p["skin_m"]
            joint_ok=np.ones(len(centres),dtype=bool)
            for ob in neighbours:
                op=meta["geometry"][ob]
                joint_ok &= separated(centres,poly,hull_xy(baseline[ob]),rec["gap_m"]+pad+op["skin_m"])
                # The moving hull can hide a previously visible stationary device.
                xy=np.array(fixed[ob][:2]);h=fixed[ob][2]
                features=[(turn(xyz,h),d) for xyz,d in op["features"][conditions[ob]]]
                static_obstacles=[baseline[q] for q in neighbours if q!=ob]
                for stage in dict(op["tasks"]):
                    seen=np.zeros(len(centres),dtype=bool)
                    for view in views[stage]:
                        if not in_view(xy[None],baseline[ob]-[*xy,0.],features,[view],op["skin_m"],0.,static_obstacles).item():
                            continue
                        clear=np.ones(len(centres),dtype=bool)
                        for xyz,_ in features:
                            clear &= hull_clear(view[1]-centres3,xyz+[*xy,0.]-centres3,vertices,pad)
                        seen |= clear
                    joint_ok &= seen
            for cond in rec["conditions"]:
                good=data[role+"_"+cond][bi].ravel().copy() & joint_ok
                features=[(turn(xyz,yaw),d) for xyz,d in p["features"][cond]]
                for stage in dict(p["tasks"]):
                    good &= in_view(centres,vertices,features,views[stage],pad,0.,blockers)
                states[cond].append(good.reshape(xx.shape))
        for cond,layers in states.items():data[role+"_"+cond+"_fixed"]=np.asarray(layers)
        common=np.logical_and.reduce(np.concatenate(list(states.values())))
        rec.update(maximum_rectangle(common,x,y),neighbours=neighbours,
                   cell_counts=[int(np.logical_and.reduce(layers).sum()) for layers in states.values()])
        print(role,"joint geometry",rec["rectangle_mm"],rec["area_mm2"],"mm2",flush=True)
