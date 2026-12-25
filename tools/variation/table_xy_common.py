"""Shared configuration for explicit, single-env Table Cleaning XY experiments."""
import hashlib
import importlib.metadata
import os
from pathlib import Path
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
TASKS = {'pick': 'TableCleaningPickDebris-Sharpa-v1',
         'dump': 'TableCleaningDumpDustpan-Sharpa-v1',
         'long': 'TableCleaningLong-Sharpa-v1'}


def array(value):
    return value.detach().cpu().numpy()


def configure():
    from tasks.table_cleaning import table_cleaning_long as native
    assets = Path(os.environ.get('TABLE_XY_ASSETS',
                  '/mnt/ceph2/DexArena/assets/task_object_meshes/TableClean'))
    native.GLB_CACHE = assets / 'glb_cache'
    native.ROBOCASA = assets / 'robocasa/lightwheel'
    from render_table_cleaning import use_verified_collision_cache
    use_verified_collision_cache()
    return native


def source_manifest():
    paths = [p for folder in ('tasks/table_cleaning', 'tasks/config', 'tasks/robots')
             for p in (ROOT/folder).glob('*.py')]
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(paths)}


def software():
    return {name: importlib.metadata.version(name)
            for name in ('sapien', 'mani_skill', 'numpy', 'scipy', 'torch')}


def tree(value, device):
    import torch
    if isinstance(value, dict):
        return {key: tree(item, device) for key, item in value.items()}
    return torch.as_tensor(value, device=device)


def demos(stage):
    import json
    root = Path(os.environ.get('TABLE_XY_DEMOS', '/mnt/ceph2/DexArena/data/sharpa'))
    result = []
    for folder in (root/TASKS[stage]/'replay').glob('source_*'):
        meta = json.loads((folder/'meta.json').read_text())
        if meta.get('final_success'):
            result.append((folder, meta))
    return sorted(result, key=lambda pair: pair[1]['num_actions'])


def physical_state(env):
    return {'actors': {name: array(actor.pose.raw_pose[0]).tolist()
            for name, actor in [('pan', env.pan), ('bin', env.bin),
                *[(f'debris_{i+1}', d) for i, d in enumerate(env.debris)]]},
            'robot_qpos': array(env.agent.robot.qpos[0]).tolist(),
            'robot_root_pose': array(env.agent.robot.pose.raw_pose[0]).tolist(),
            'table_pose': array(env.table_scene.table.pose.raw_pose[0]).tolist(),
            'pan_floor_local': env._pan_floor,
            'pan_local_lo': env._pan_lo.tolist(), 'pan_local_hi': env._pan_hi.tolist(),
            'bin_floor_z': env.bin_floor_z}


def tool_manifest():
    paths=[*(ROOT/'tools/variation').glob('*table_xy*.py'),
           ROOT/'tools/variation/render_table_cleaning.py']
    return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}
