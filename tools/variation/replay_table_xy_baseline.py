"""Calibrate recorded successful Table Cleaning actions before XY exploration.

Historical frame-zero restore is not evidence for the new native-reset layouts.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import pickle
import time
import numpy as np
from table_xy_common import (TASKS, array, configure, demos, physical_state,
                             software, source_manifest, tree)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--count', type=int, default=3)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    report = {'status': 'running', 'backend': 'physx_cpu', 'num_envs': 1,
        'job': os.getenv('SLURM_JOB_ID'), 'software': software(),
        'source_sha256': source_manifest(),
        'checker_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'mode': 'historical frame-zero compatibility, not reset-start feasibility',
        'points': [], 'inventory': {}}
    def flush():
        (args.output/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    configure()
    import gymnasium as gym
    import torch
    for stage in ('pick', 'dump'):
        candidates = demos(stage)
        report['inventory'][stage] = [{'source': d.name, 'steps': m['num_actions'],
            'seed': m.get('episode_seed'), 'robot': m['identity_manifest'].get('robot_uids')}
            for d, m in candidates]
        flush()
        for folder, meta in candidates[:args.count]:
            row = {'id': stage+'_'+folder.name, 'stage': stage, 'source': str(folder),
                'status': 'pending', 'recorded_meta': meta,
                'data_sha256': {name: hashlib.sha256((folder/name).read_bytes()).hexdigest()
                    for name in ('episode.npz', 'raw_states.pkl', 'meta.json')}}
            report['points'].append(row); flush()
            env = None
            try:
                raw = pickle.loads((folder/'raw_states.pkl').read_bytes())
                first = dict(raw[0]); context = first.pop('__recording_context__', None)
                row['recorded_actor_keys'] = list(first['actors'])
                actions = np.load(folder/'episode.npz')['actions']
                env = gym.make(TASKS[stage], num_envs=1, sim_backend='physx_cpu',
                    obs_mode='state', render_mode=None, robot_init_qpos_noise=0,
                    robot_uids=meta['identity_manifest']['robot_uids'],
                    control_mode=meta['control_mode'])
                env.reset(seed=meta.get('episode_seed', 7))
                e = env.unwrapped
                row['native_seeded_initial'] = physical_state(e)
                e.set_state_dict(tree(first, e.device))
                if context is not None:
                    e._elapsed_steps.copy_(torch.as_tensor(context['elapsed_steps'],
                        device=e.device).reshape_as(e._elapsed_steps))
                row['restored_initial'] = physical_state(e)
                row['raw_structure'] = {key: list(value) if isinstance(value, dict)
                    else list(np.asarray(value).shape) for key, value in first.items()}
                row['status'] = 'rolling_out'; flush()
                ever = False; first_success = None; start = time.monotonic()
                for step, action in enumerate(actions):
                    _, _, _, _, info = env.step(torch.as_tensor(action,
                        dtype=torch.float32, device=e.device)[None])
                    success = bool(info['success'][0]); ever |= success
                    if success and first_success is None: first_success = step+1
                    if step % 100 == 0:
                        row.update(progress=step+1, ever_success=ever); flush()
                row.update(status='completed', task_success=ever,
                    final_success=success, first_success_step=first_success,
                    steps=len(actions), seconds=time.monotonic()-start,
                    final_state=physical_state(e),
                    final_predicates={k: array(v).tolist() for k,v in info.items()
                        if torch.is_tensor(v) and v.numel() < 12})
                print(row['id'], ever, success, flush=True)
            except Exception as exc:
                row.update(status='failed', error=repr(exc)); print(row['id'], repr(exc), flush=True)
            finally:
                if env is not None: env.close()
                flush()
    report['status'] = 'completed'; flush()


if __name__ == '__main__': main()
