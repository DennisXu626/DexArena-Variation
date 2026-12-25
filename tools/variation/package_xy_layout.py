"""Explicit one-environment XY initialization for reproducing measured layouts.

Coordinates are metres, box/plate are world roots, apple is box-root local.
No random sampler, yaw variation, height change or task-predicate change.
Install before reset so native evaluator initialization sees the actual layout.
"""
import types
import json
from pathlib import Path
import numpy as np
import torch
from mani_skill.utils.structs.pose import Pose


def _xy(value,name):
    v=np.asarray(value,dtype=float)
    if v.shape!=(2,) or not np.isfinite(v).all():raise ValueError(name+' must contain two finite metre coordinates')
    return v.tolist()


def _inside(point,vertices):
    point=np.array(point,float);poly=np.array(vertices,float);hit=False
    eps=1e-6  # One micrometre, matching float32 scene-pose precision.
    for a,b in zip(poly,np.roll(poly,-1,axis=0)):
        ab=b-a;ap=point-a
        if abs(ab[0]*ap[1]-ab[1]*ap[0])<=eps*np.linalg.norm(ab) and np.all(point>=np.minimum(a,b)-eps) and np.all(point<=np.maximum(a,b)+eps):return True
        if (a[1]>point[1])!=(b[1]>point[1]) and point[0]<(b[0]-a[0])*(point[1]-a[1])/(b[1]-a[1])+a[0]:hit=not hit
    return hit


def install_layout(env,*,box_xy=None,plate_xy=None,apple_local_xy=None,case_id=None,
                   regions=None,region='polygon',allow_unverified=False):
    task=env.unwrapped if hasattr(env,'unwrapped') else env
    if task.num_envs!=1:raise ValueError('This reproduction helper is verified only for num_envs=1')
    cfg=task.scene_config
    layout={'box_xy':_xy(cfg.box_xy if box_xy is None else box_xy,'box_xy'),
        'plate_xy':_xy(cfg.plate_pos[:2] if plate_xy is None else plate_xy,'plate_xy'),
        'apple_local_xy':_xy((0.,0.) if apple_local_xy is None else apple_local_xy,'apple_local_xy'),
        'case_id':case_id,'units':'m','yaw_offset_rad':0.}
    if region not in ('polygon','rectangle'):raise ValueError('region must be polygon or rectangle')
    if not allow_unverified:
        if regions is None:regions=Path(__file__).resolve().parents[2]/'docs/variation/evidence/package_xy_v1/PACKAGE_OPENING_XY_V1.json'
        data=json.loads(Path(regions).read_text(encoding='utf-8')) if isinstance(regions,(str,Path)) else regions
        if data.get('units')!='m':raise ValueError('region data must use metres')
        supplied={'box':box_xy is not None,'plate':plate_xy is not None,'apple_local':apple_local_xy is not None}
        for name,key in (('box','box_xy'),('plate','plate_xy'),('apple_local','apple_local_xy')):
            xy=layout[key];entry=data['objects'][name]
            kind=region if supplied[name] else 'polygon'
            if kind=='polygon':valid=_inside(xy,entry['polygon']['vertices'])
            else:
                rect=entry['rectangle'];valid=rect['x'][0]-1e-6<=xy[0]<=rect['x'][1]+1e-6 and rect['y'][0]-1e-6<=xy[1]<=rect['y'][1]+1e-6
            if not valid:raise ValueError(f'{name} XY {xy} is outside the {kind} region')
        layout['region_version']=data.get('version');layout['requested_region']=region
    if not hasattr(task,'_package_xy_saved_randomize'):
        task._package_xy_saved_randomize=task.__dict__.get('_randomize_layout')
        task._package_xy_hook_installed=True
    task._package_xy_explicit_layout=layout
    def explicit(self,env_idx):
        cfg=self.scene_config;l=self._package_xy_explicit_layout
        for name,loaded in (('box',self.LOAD_PACKAGE),('plate',self.LOAD_PLATE),('apple',self.LOAD_APPLE)):
            if not loaded:continue
            p=np.array(getattr(cfg,name+'_pos'),dtype=float)
            p[:2]=np.array(l['box_xy'])+np.array(l['apple_local_xy']) if name=='apple' else l[name+'_xy']
            position=torch.as_tensor(p,dtype=torch.float32,device=self.device)[None].repeat(len(env_idx),1)
            quat=position.new_tensor([[1.,0.,0.,0.]]).repeat(len(env_idx),1)
            getattr(self,name).set_pose(Pose.create_from_pq(p=position,q=quat))
    task._randomize_layout=types.MethodType(explicit,task)
    return layout


def remove_layout(env):
    task=env.unwrapped if hasattr(env,'unwrapped') else env
    if not getattr(task,'_package_xy_hook_installed',False):return
    previous=task._package_xy_saved_randomize
    if previous is None:del task._randomize_layout
    else:task._randomize_layout=previous
    del task._package_xy_saved_randomize
    del task._package_xy_hook_installed
    del task._package_xy_explicit_layout
