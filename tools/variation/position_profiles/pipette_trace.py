"""Record the native task geometry and contact reports after every PhysX step."""
from itertools import combinations
import json
from pathlib import Path

import numpy as np
import torch


def primitive(shape):
    kind = type(shape).__name__.removeprefix("PhysxCollisionShape")
    result = {"kind": kind, "pose": [*map(float, shape.local_pose.p), *map(float, shape.local_pose.q)]}
    if kind == "Box":
        result["half_size"] = shape.half_size.tolist()
    elif kind in ("Cylinder", "Capsule"):
        result.update(radius=float(shape.radius), half_length=float(shape.half_length))
    elif kind == "Sphere":
        result["radius"] = float(shape.radius)
    elif kind == "ConvexMesh":
        result.update(vertices=(shape.vertices * np.asarray(shape.scale)).tolist(),
                      triangles=np.asarray(shape.triangles).reshape(-1, 3).tolist())
    else:
        raise ValueError(f"Unsupported task collision shape {kind}")
    return result


class Trace:
    def __init__(self, base, *, table_contacts=False):
        self.base = base
        self.objects = {k:getattr(base,k) for k in ("sample_cup","test_tube","tube_rack","pipette_stand")}
        self.objects.update({"pipette/" + link.name:link for link in base.pipette.links})
        self.shapes = {k:[primitive(shape) for shape in obj._bodies[0].get_collision_shapes()]
                       for k,obj in self.objects.items()}
        named = {**self.objects, **{"robot/" + link.name:link for link in base.agent.robot.links}}
        if table_contacts:
            named["table"] = base.table_scene.table
        self.bodies = {k:obj._bodies[0] for k,obj in named.items() if obj._bodies[0].get_collision_shapes()}
        if table_contacts and "table" not in self.bodies:
            raise ValueError("Missing the native work-table collision body")
        def side(k):
            return next((s for s in ("left", "right") if s in k), None)
        self.pairs = [(a,b) for a,b in combinations(self.bodies,2) if not (a.startswith("robot/")
                      and b.startswith("robot/")) or {side(a),side(b)} == {"left","right"}]
        self.lookup = {frozenset((self.bodies[a].entity.per_scene_id, self.bodies[b].entity.per_scene_id)):i
                       for i,(a,b) in enumerate(self.pairs)}
        self.gpu = base.device.type == "cuda"
        if self.gpu:
            self.query = base.scene.px.gpu_create_contact_pair_impulse_query(
                [(self.bodies[a],self.bodies[b]) for a,b in self.pairs])
        self.poses, self.contacts, self.states = [], [], []
        self.after = base._after_simulation_step
        self.poses.append(self.read_poses())

    def read_poses(self):
        return torch.stack([obj.pose.raw_pose[0] for obj in self.objects.values()]).detach().cpu().numpy().copy()

    def step(self):
        self.after()
        if self.gpu:
            self.base.scene._gpu_fetch_all()
            self.base.scene.px.gpu_query_contact_pair_impulses(self.query)
            values = self.query.cuda_impulses.torch().norm(dim=-1).detach().cpu().numpy()
            hits = [(int(i),float(values[i])) for i in np.flatnonzero(values > 0)]
        else:
            hits = []
            for contact in self.base.scene.sub_scenes[0].get_contacts():
                key = frozenset(body.entity.per_scene_id for body in contact.bodies)
                index = self.lookup.get(key)
                if index is not None:
                    value = sum(np.linalg.norm(point.impulse) for point in contact.points)
                    if value > 0:
                        hits.append((index,float(value)))
        self.contacts.extend((len(self.poses),code,value) for code,value in hits)
        self.poses.append(self.read_poses())

    def control(self, info):
        self.states.append({k:v.item() for k,v in info.items() if isinstance(v,torch.Tensor) and v.numel()==1})

    def write(self, output):
        output = Path(output)
        output.parent.mkdir(parents=True,exist_ok=True)
        metadata = dict(bodies=list(self.objects),collision_shapes=self.shapes,contact_pairs=self.pairs,
                        native_contact_offset_m=self.base.sim_config.scene_config.contact_offset,
                        layout=self.base.profile_records[0]["layout"],
                        sim_hz=self.base.sim_freq,control_hz=self.base.control_freq,
                        contact_units="N s; CPU sum of impulse norms, CUDA norm of pair impulse",
                        native_control_states=self.states)
        records = {}
        if "table" in self.bodies:
            metadata["robot_links"] = sorted(k for k in self.bodies if k.startswith("robot/"))
            records["ticks"] = np.arange(1, len(self.poses), dtype=np.int64)
        np.savez_compressed(output,metadata=np.array(json.dumps(metadata,allow_nan=False)), **records,
                            poses=np.asarray(self.poses), contacts=np.asarray(self.contacts,dtype=float).reshape(-1,3))


class GpuTraces:
    """Capture every physics step once for a batch of independent GPU environments."""
    def __init__(self, base, block_size=64):
        if base.device.type != "cuda":
            raise ValueError("Batched local-subscene trace requires genuine CUDA physics")
        self.base=base
        self.count=base.num_envs
        self.objects={name:getattr(base,name) for name in ("sample_cup","test_tube","tube_rack","pipette_stand")}
        self.objects.update({"pipette/"+link.name:link for link in base.pipette.links})
        named={**self.objects,**{"robot/"+link.name:link for link in base.agent.robot.links},
               "table": base.table_scene.table}
        self.after=base._after_simulation_step
        shapes=[];native_pairs=[];ordered=None
        for row in range(self.count):
            shapes.append({k:[primitive(s) for s in v._bodies[row].get_collision_shapes()] for k,v in self.objects.items()})
            active={k:v._bodies[row] for k,v in named.items() if v._bodies[row].get_collision_shapes()}
            def side(name):
                return next((s for s in ("left","right") if s in name),None)
            pairs=[(a,b) for a,b in combinations(active,2) if
                   not(a.startswith("robot/") and b.startswith("robot/")) or {side(a),side(b)}=={"left","right"}]
            if "table" not in active:
                raise ValueError("Missing work-table collision body for a parallel scene")
            if ordered is None:
                ordered=pairs
                self.robot_links=sorted(k for k in active if k.startswith("robot/"))
            if pairs!=ordered:raise ValueError("Native links differ between parallel scenes")
            native_pairs.extend((active[a],active[b]) for a,b in pairs)
        self.pairs=ordered;self.shapes=shapes
        self.query=base.scene.px.gpu_create_contact_pair_impulse_query(native_pairs)
        self.block_size=block_size;self.cursor=0;self.recorded=0
        self.pose_block=torch.empty((block_size,self.count,len(self.objects),7),device=base.device)
        self.hit_block=torch.empty((block_size,self.count,len(self.pairs)),device=base.device)
        self.poses=[self.read_poses().detach().cpu().numpy()[None].copy()]
        self.hits=[[] for _ in range(self.count)]
        self.states=[[] for _ in range(self.count)]

    def read_poses(self):
        return torch.stack([v.pose.raw_pose for v in self.objects.values()],dim=1)

    def step(self):
        self.after()
        self.base.scene._gpu_fetch_all()
        self.base.scene.px.gpu_query_contact_pair_impulses(self.query)
        self.pose_block[self.cursor].copy_(self.read_poses())
        self.hit_block[self.cursor].copy_(self.query.cuda_impulses.torch().norm(dim=-1).reshape(self.count,-1))
        self.cursor+=1
        if self.cursor==self.block_size:self.flush()

    def flush(self):
        if self.cursor==0:return
        self.poses.append(self.pose_block[:self.cursor].cpu().numpy().copy())
        hits=self.hit_block[:self.cursor].cpu().numpy()
        for row in range(self.count):
            frame,pair=np.where(hits[:,row]>0)
            if len(pair):
                self.hits[row].append(np.column_stack((self.recorded+frame+1,pair,hits[frame,row,pair])))
        self.recorded+=self.cursor
        self.cursor=0

    def control(self,info):
        columns={k:t.detach().cpu().reshape(-1).tolist() for k,t in info.items()
                 if torch.is_tensor(t) and t.numel()==self.count}
        for row in range(self.count):
            self.states[row].append({k:values[row] for k,values in columns.items()})

    def write(self,row,destination):
        self.flush()
        poses=np.concatenate([a[:,row] for a in self.poses],axis=0)
        if (len(self.states[row])-1)*(self.base.sim_freq//self.base.control_freq)+1!=len(poses):
            raise ValueError("Incomplete per-row physical trace")
        metadata=dict(bodies=list(self.objects),collision_shapes=self.shapes[row],contact_pairs=self.pairs,
                      native_contact_offset_m=self.base.sim_config.scene_config.contact_offset,
                      layout=self.base.profile_records[row]["layout"],
                      sim_hz=self.base.sim_freq,control_hz=self.base.control_freq,
                      contact_units="N s; CUDA norm of pair impulse",native_control_states=self.states[row])
        metadata["robot_links"] = self.robot_links
        np.savez_compressed(destination,metadata=np.array(json.dumps(metadata,allow_nan=False)),poses=poses,
                            ticks=np.arange(1, len(poses), dtype=np.int64), contacts=np.concatenate(self.hits[row]) if self.hits[row] else np.empty((0,3)))
