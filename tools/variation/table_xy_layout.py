"""Explicit fixed-yaw layouts for one-environment Table Cleaning experiments.

No sampler. The static bin is built at the requested XY; it is never moved after
construction. Loaded debris retain the native pan-local placement procedure.
These experiments do not certify a position domain until actions are validated.
"""
import types
import numpy as np


def _xy(value, name):
    result = np.asarray(value, dtype=float)
    if result.shape != (2,) or not np.isfinite(result).all():
        raise ValueError(name+' must contain two finite metre coordinates')
    return result.tolist()


def install_layout(env, *, pan_xy=None, bin_xy=None, debris_xy=None, case_id=None):
    task = env.unwrapped if hasattr(env, 'unwrapped') else env
    if task.num_envs != 1:
        raise ValueError('Table XY experiments currently support num_envs=1 only')
    layout = {'pan_xy': None if pan_xy is None else _xy(pan_xy, 'pan_xy'),
        'bin_xy': None if bin_xy is None else _xy(bin_xy, 'bin_xy'),
        'debris_xy': None, 'case_id': case_id, 'units': 'm', 'yaw_offset_rad': 0,
        'status': 'explicit_experimental_layout_not_a_feasibility_certificate'}
    if debris_xy is not None:
        if len(debris_xy) != len(task.debris):
            raise ValueError('one XY pair is required for every debris actor')
        layout['debris_xy'] = [_xy(xy, 'debris_xy') for xy in debris_xy]
        points = np.array(layout['debris_xy'])
        from tasks.table_cleaning.table_cleaning_long import DEBRIS_MIN_SEPARATION
        for i in range(len(points)):
            for j in range(i):
                if np.linalg.norm(points[i]-points[j]) < DEBRIS_MIN_SEPARATION-1e-9:
                    raise ValueError('debris centres violate native minimum separation')
    if not hasattr(task, '_table_xy_previous_methods'):
        names = ('_bin_layout_xy', '_place_scene_start')
        task._table_xy_previous_methods = {n: task.__dict__.get(n) for n in names}
        task._table_xy_original_bin = task._bin_layout_xy
        task._table_xy_original_start = task._place_scene_start
    task._table_xy_layout = layout

    def bin_position(self, index=0):
        requested = self._table_xy_layout['bin_xy']
        return tuple(requested) if requested is not None else self._table_xy_original_bin(index)

    def start(self, env_idx, options):
        import torch
        self._table_xy_original_start(env_idx, options)
        selected = env_idx.tolist()
        current = self.pan.pose.p[selected].clone()
        requested = self._table_xy_layout['pan_xy']
        if requested is not None:
            current[:, :2] = current.new_tensor(requested)
        quat = current.new_tensor(np.asarray(self._built_pan_q)).reshape(1, 4)
        self._place_batch(self.pan, current, quat)
        for i, actor in enumerate(self.debris):
            current = actor.pose.p[selected].clone()
            requested = self._table_xy_layout['debris_xy']
            if requested is not None:
                current[:, :2] = current.new_tensor(requested[i])
            quat = current.new_tensor(np.asarray(self._built_debris_q[i])).reshape(1, 4)
            self._place_batch(actor, current, quat)

    task._bin_layout_xy = types.MethodType(bin_position, task)
    task._place_scene_start = types.MethodType(start, task)
    return layout


def remove_layout(env):
    task = env.unwrapped if hasattr(env, 'unwrapped') else env
    previous = getattr(task, '_table_xy_previous_methods', None)
    if previous is None:
        return
    for name, value in previous.items():
        if value is None:
            delattr(task, name)
        else:
            setattr(task, name, value)
    for name in ('_table_xy_previous_methods', '_table_xy_original_bin',
                 '_table_xy_original_start', '_table_xy_layout'):
        delattr(task, name)
