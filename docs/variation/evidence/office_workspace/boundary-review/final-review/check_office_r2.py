"""Capture Office row isolation through the real reset, material, and RGB paths."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import json
import os
import sys
import traceback

import argparse
import subprocess
parser = argparse.ArgumentParser()
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--physx-gpu-dir', type=Path, required=True)
parser.add_argument('--task', choices=['TypeKeys','ClickMouse','OpenLaptop'], required=True)
args = parser.parse_args()
ROOT = args.output.resolve()
ROOT.mkdir(parents=True)
REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO/'tools/variation'))
TASKS = {'OpenLaptop': 'laptop', 'TypeKeys': 'keyboard', 'ClickMouse': 'mouse'}
CALLBACKS = ('evaluate', 'get_obs')


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def write(path, record):
    pending = path.with_suffix('.pending')
    pending.write_text(json.dumps(record, indent=2) + '\n')
    pending.replace(path)


def verify_prime(actual, issued, qpos):
    assert len(actual) == len(issued) == 2
    for row in range(2):
        arms = actual[row]['arm_impedance_qpos']
        assert arms and arms.keys() == qpos[row].keys() == issued[row].keys()
        for name, target in arms.items():
            assert len(target) == len(issued[row][name]) == len(qpos[row][name])
            assert max(abs(a-b) for a, b in zip(target, issued[row][name])) <= 1e-6, ('wrong action row', row, name)
            assert abs(target[0] - qpos[row][name][0]) > .01, ('target at joint position', row, name)
            assert any(abs(x) > .01 for x in target), ('zero arm target', row, name)
            assert abs(target[0] - actual[1-row]['arm_impedance_qpos'][name][0]) > .01


def target_deltas(before, trace, held):
    import numpy as np
    assert {row['point'] for row in trace}.issuperset(
        {f'{name}/{point}' for name in CALLBACKS for point in ('entry', 'exit')} | {'returned'})
    expected = before[held]
    result = []
    for sample in trace:
        target = sample['rows'][held]
        assert len(sample['rows']) == 2 and expected.keys() == target.keys()
        deltas = {}
        for name in ('drive_targets', 'drive_velocities'):
            assert len(expected[name]) == len(target[name])
            deltas[name] = float(np.max(np.abs(np.asarray(expected[name])-target[name])))
        assert expected['arm_impedance_qpos'].keys() == target['arm_impedance_qpos'].keys()
        for arm, values in expected['arm_impedance_qpos'].items():
            after = target['arm_impedance_qpos'][arm]
            assert len(values) == len(after)
            deltas[arm] = float(np.max(np.abs(np.asarray(values)-after)))
        assert all(np.isfinite(list(deltas.values())))
        result.append({'point': sample['point'], 'max_abs_by_field': deltas})
    return result


def assert_held(deltas, held):
    assert all(max(sample['max_abs_by_field'].values()) == 0 for sample in deltas), ('held target changed', held, deltas)


def prime(base, paired):
    import torch
    controller = base.agent.controller
    actions = {}
    positions = [{}, {}]
    issued = [{}, {}]
    for name, child in controller.controllers.items():
        qpos = child.qpos
        space = child.single_action_space
        low = torch.as_tensor(space.low, device=qpos.device, dtype=qpos.dtype)
        high = torch.as_tensor(space.high, device=qpos.device, dtype=qpos.dtype)
        action = torch.zeros((2, *space.shape), device=qpos.device, dtype=qpos.dtype)
        absolute = not child.config.normalize_action and not getattr(child.config, 'use_delta', False)
        if absolute and action.shape == qpos.shape:
            action = qpos.clone()
        is_arm = isinstance(child, paired.FrankaJointImpedanceController)
        if is_arm:
            assert absolute and action.shape == qpos.shape
            action[:, 0] += torch.tensor([.125, -.125], device=qpos.device)
        action = torch.clamp(action, min=low, max=high)
        actions[name] = action
        if is_arm:
            for row in range(2):
                key = 'controller/' + name
                issued[row][key] = action[row].tolist()
                positions[row][key] = qpos[row].tolist()
    command = controller.from_action_dict(actions)
    base.agent.set_action(command)
    px = base.scene.px
    px.gpu_apply_articulation_target_position()
    px.gpu_apply_articulation_target_velocity()
    px.gpu_fetch_articulation_target_qpos()
    px.gpu_fetch_articulation_target_qvel()
    actual = paired.control_targets(base)
    verify_prime(actual, issued, positions)
    return {'targets': actual, 'issued_arms': issued, 'arm_qpos': positions, 'action': command.tolist()}


def reset_trace(env, options, target_reader):
    base = env.unwrapped
    trace = []

    def sample(point):
        trace.append({'point': point, 'rows': target_reader(base)})

    def instrument(name, wrapped):
        def run(*args, **kwargs):
            sample(name+'/entry')
            result = wrapped(*args, **kwargs)
            sample(name+'/exit')
            return result
        return run

    old = {name: vars(base).get(name) for name in CALLBACKS}
    for name in CALLBACKS:
        setattr(base, name, instrument(name, getattr(base, name)))
    try:
        result = env.reset(options=options)
        sample('returned')
    finally:
        for name, value in old.items():
            if value is None:
                delattr(base, name)
            else:
                setattr(base, name, value)
    return result, trace


def read_rgb(env, obs, office):
    rgb = office.reset_images(env, obs)
    seg = {name: value['segmentation'].detach().cpu().numpy()[..., 0].copy()
           for name, value in obs['sensor_data'].items()}
    human = next(iter(env.unwrapped.scene.human_render_cameras.values()))
    seg['human'] = human.get_obs(rgb=False, depth=False, position=False, segmentation=True)['segmentation'].detach().cpu().numpy()[..., 0].copy()
    assert rgb.keys() == seg.keys()
    assert all(rgb[n].shape[:-1] == seg[n].shape for n in rgb)
    return rgb, seg


def save_frames(out, tag, rgb):
    from PIL import Image
    import numpy as np
    paths = {}
    assert len(rgb) <= 4
    for camera, frames in rgb.items():
        assert len(frames) == 2
        for row, image in enumerate(frames):
            assert image.dtype == np.uint8 and image.nbytes <= 3*1024*1024
            path = out / f'{tag}_{camera}_env{row}.png'
            Image.fromarray(image).save(path)
            assert path.stat().st_size < 4 << 20
            paths[f'{camera}/env{row}'] = {'path': str(path.relative_to(ROOT)), 'sha256': digest(path),
                                          'bytes': path.stat().st_size, 'shape': list(image.shape)}
    return paths


def shape_bindings(base, office, channels):
    slots = office.logical_slots(base)
    result = []
    for row in range(2):
        roles = {}
        for name in channels:
            appearance = getattr(base, '_'+name)
            by_role = {}
            for role, part, _, _ in appearance.bindings[row]:
                match, = [slot for slot in slots[row] if slot['part'] == part]
                by_role.setdefault(role, []).append({'index': match['entity'].per_scene_id, **match['metadata']})
            assert by_role
            roles[name] = by_role
        result.append(roles)
    return result


def visual_deltas(reference, current, row, bindings):
    import numpy as np
    result = {}
    for camera, img in current[0].items():
        delta = np.abs(img[row].astype(np.int16)-reference[0][camera][row].astype(np.int16))
        by_channel = {}
        for name, roles in bindings[row].items():
            ids = {entry['index'] for entries in roles.values() for entry in entries}
            mask = np.isin(current[1][camera][row], list(ids)) & np.isin(reference[1][camera][row], list(ids))
            before, after = reference[0][camera][row][mask], img[row][mask]
            by_channel[name] = {'overlapping_entity_pixels': int(mask.sum()),
                                'entity_pixels_changed_over_8': int((delta[mask].max(axis=1)>8).sum()),
                                'original_median_rgb': np.median(before, axis=0).tolist() if before.size else None,
                                'observed_median_rgb': np.median(after, axis=0).tolist() if after.size else None}
        result[camera] = by_channel
    return result


def marker(base, row):
    if not hasattr(base, 'key_target_marker'):
        return None
    assert base.key_target_marker is not None
    return {'pose': base.key_target_marker.pose.raw_pose[row].tolist(),
            'sequence_index': int(base.sequence_index[row]),
            'links': [link.name for link in base._target_links[row]]}


def run_task(task):
    import gymnasium as gym
    import numpy as np
    import sapien
    import torch
    from tools.variation import check_office_devices_runtime as office
    from tools.variation import check_ten_environment_paired as paired
    import tasks  # register the real task entry points

    assert torch.cuda.device_count() == 1
    assert sapien.physx.indexed_gpu_apply_patch_version() == 1
    office.configure_runtime()
    if sys.platform == 'win32':
        args.experimental_windows_cuda = True
        loaded = office.require_cuda_runtime(args)
    else:
        sapien.physx.enable_gpu()
    out = ROOT/task
    out.mkdir()
    device = TASKS[task]
    selected_ids = ({'mouse_appearance': 'ivory_matte'} if device == 'mouse' else
                    {'office_devices_appearance': 'variant_1', 'office_keyboard_appearance': 'variant_2'})
    original = {name: {'scheme_id': 'original'} for name in selected_ids}
    candidates = {name: {'scheme_id': selected} for name, selected in selected_ids.items()}
    kwargs = dict(position_workspace=True, num_envs=2, sim_backend='physx_cuda', render_backend='gpu', obs_mode='rgb+segmentation',
                  render_mode='rgb_array', control_mode='pd_joint_pos', reconfiguration_freq=0, reward_mode='sparse',
                  robot_init_qpos_noise=0, sim_config={'gpu_memory_config': {'max_rigid_contact_count': 2**17,
                      'max_rigid_patch_count': 2**16, 'found_lost_pairs_capacity': 2**20}})
    if task == 'TypeKeys':
        kwargs.update(model_id='13106', show_guidance_markers=True)
    if task == 'OpenLaptop':
        from mani_skill.utils import sapien_utils
        from tasks.office_desk.office_desk_open_laptop import LAPTOP_SPAWN_CENTER
        x = float(LAPTOP_SPAWN_CENTER[0])
        kwargs['human_render_camera_configs'] = {'pose': sapien_utils.look_at(eye=[x-.31, -.06, .48], target=[x, 0., .18]), 'fov': .78}
    serialized=dict(kwargs)
    if 'human_render_camera_configs' in kwargs:
        camera=kwargs['human_render_camera_configs']
        serialized['human_render_camera_configs']={**camera,'pose':{'p':camera['pose'].p.tolist(),'q':camera['pose'].q.tolist()}}
    write(out/'input.json', {'task_id': f'OfficeDesk{task}-Sharpa-v1',
        'constructor': {**serialized, **{n:{'enabled': True, **v} for n,v in original.items()}},
        'head': subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip(),
        'tree': subprocess.check_output(['git','rev-parse','HEAD^{tree}'],cwd=REPO,text=True).strip(),
        'source_sha256': {str(p.relative_to(REPO).as_posix()):digest(p) for p in
            (Path(__file__), REPO/'tasks/office_desk/office_desk_type_keys.py')},
        'models_sha256': office.asset_hashes()})
    env = gym.make(f'OfficeDesk{task}-Sharpa-v1', **kwargs,
                   **{name: {'enabled': True, **value} for name, value in original.items()})
    try:
        base = env.unwrapped
        assert base.num_envs == 2 and base.scene.gpu_sim_enabled and base.scene._gpu_sim_initialized
        base._office_checker_keycap_atlas = task == 'TypeKeys'
        samples = []
        def sample(point, request=None):
            if task != 'TypeKeys':
                return
            from tasks.office_desk.office_desk_type_keys import _key_target_marker_pose
            rows=[]
            marker=base.key_target_marker
            for i, links in enumerate(base._target_links):
                slot=int(base.sequence_index[i])
                key=links[slot]
                pose=key.pose.sp
                rows.append({'row':i,'key':key.name,'slot':slot,'link_xyz':pose.p.tolist(),
                    'link_quat':pose.q.tolist(),'expected_marker_xyz':_key_target_marker_pose(key,pose=pose).p.tolist(),
                    'marker_xyz':marker.pose.p[i].tolist(),'body_index':int(marker._body_data_index[i])})
            samples.append({'point':point,'request':request,'reset_mask':base.scene._reset_mask.tolist(),
                'requested_rows':None if getattr(base,'_furniture_reset_env_idx',None) is None else
                    [int(i) for i in base._furniture_reset_env_idx],'rows':rows})
            write(out/'marker-trace.json',samples)
        for obj, name in [(base.scene,'_gpu_fetch_all'),(base,'_update_key_target_marker')] if task=='TypeKeys' else []:
            def observe(*a, fn=getattr(obj,name), label=name, **kw):
                sample(label+'/entry')
                result=fn(*a,**kw)
                sample(label+'/exit')
                return result
            setattr(obj,name,observe)
        workspace = base.position_workspace
        device_handle = getattr(base, device)
        ref = {}
        for name, options, row in [('far', {'workspace_placement': {'0': 'near', '1': 'far'}}, 1),
                                   ('nominal', {'position_layout': {'0': {}, '1': {}}}, 0)]:
            obs, _ = env.reset(seed=717, options={**options, **original})
            sample('full/'+name, {**options, **original, 'seed':717})
            ref[name] = {'rgb': read_rgb(env, obs, office), 'xy': device_handle.pose.p[row, :2].tolist()}
            ref[name]['files'] = save_frames(out, 'original_'+name, ref[name]['rgb'][0])
        base_material = office.materials(base)
        bindings = shape_bindings(base, office, selected_ids)
        obs, _ = env.reset(seed=717, options={'workspace_placement': {'0': 'near', '1': 'near'}, **original})
        sample('full/near', {'workspace_placement':{'0':'near','1':'near'}, **original,'seed':717})
        images = read_rgb(env, obs, office)
        files = save_frames(out, 'before_both', images[0])
        material = office.materials(base)
        records = lambda: {name: deepcopy(getattr(base, '_'+name).records) for name in selected_ids}
        for row, name, placement in [(1, 'far', {'workspace_placement': {'1': 'far'}}),
                                      (0, 'nominal', {'position_layout': {'0': {}}})]:
            held = 1-row
            path = out/f'environment_{row}.json'
            options = {'env_idx': [row], **placement, **candidates}
            evidence = {'status': 'running', 'task': task, 'selected': row, 'held': held,
                        'request_without_seed': options, 'bindings': bindings, 'original_ref_frames': ref[name]['files'],
                        'frames_before': files, 'records_before': records(), 'material_before': material,
                        'marker_before_held': marker(base, held), 'workspace_before': deepcopy(workspace.episodes)}
            try:
                evidence['device_poses_before']=device_handle.pose.raw_pose.tolist()
                evidence['issued'] = prime(base, paired)
                before_state = base.get_state().detach().clone()
                (obs, info), trace = reset_trace(env, options, paired.control_targets)
                sample('returned/partial',options)
                evidence['device_poses_after']=device_handle.pose.raw_pose.tolist()
                evidence['trace'] = trace
                deltas = target_deltas(evidence['issued']['targets'], trace, held)
                evidence['target_deltas'] = deltas
                evidence['state_held_max_abs'] = float((base.get_state()[held]-before_state[held]).abs().max())
                actual_rgb = read_rgb(env, obs, office)
                evidence['frames_after'] = save_frames(out, f'after_env{row}', actual_rgb[0])
                evidence['material_after'] = office.materials(base)
                evidence['records_after'] = records()
                evidence['workspace_after'] = deepcopy(workspace.episodes)
                evidence['marker_after_held'] = marker(base, held)
                evidence['xy_both'] = device_handle.pose.p[:, :2].tolist()
                expected_xy = list(workspace.fixed('far')[0]) if row else list(base._position_center[:2])
                evidence['expected_xy'] = expected_xy
                evidence['position_ref_xy'] = ref[name]['xy']
                evidence['selected_visible'] = visual_deltas(ref[name]['rgb'], actual_rgb, row, bindings)
                evidence['held_rgb'] = paired.image_diff(images[0], actual_rgb[0], held, strict=False)
                if task=='TypeKeys':
                    for s in samples:
                        if s['point'].startswith('full/') or s['point']=='returned/partial':
                            for r in s['rows']:
                                np.testing.assert_allclose(r['marker_xyz'],r['expected_marker_xyz'],atol=1e-6,rtol=0)
                assert_held(deltas, held)
                assert evidence['state_held_max_abs'] == 0
                np.testing.assert_allclose(evidence['xy_both'][row], expected_xy, rtol=0, atol=1e-5)
                np.testing.assert_allclose(evidence['xy_both'][row], ref[name]['xy'], rtol=0, atol=1e-5)
                assert evidence['workspace_before'][held] == evidence['workspace_after'][held]
                assert evidence['marker_before_held'] == evidence['marker_after_held']
                assert material[held] == evidence['material_after'][held]
                assert all(v['channels'] == 0 for v in evidence['held_rgb'].values()), evidence['held_rgb']
                expectations = {n: ['original', s] if row else [s, s] for n, s in selected_ids.items()}
                evidence['scheme_readbacks'] = {n: list(getattr(base, '_'+n).schemes) for n in selected_ids}
                assert expectations == evidence['scheme_readbacks']
                for channel, before in evidence['records_before'].items():
                    after = evidence['records_after'][channel]
                    assert after[:len(before)] == before and len(after) == len(before)+1
                    assert after[-1]['scheme_id'] == selected_ids[channel] and after[-1]['env_idx'] == row
                if device == 'mouse':
                    office.verify(base, expectations['mouse_appearance'], base_material)
                else:
                    office.verify(base, expectations['office_devices_appearance'], base_material,
                                  keycap_ids=expectations['office_keyboard_appearance'])
                for channel in selected_ids:
                    assert any(cam[channel]['entity_pixels_changed_over_8']>0 for cam in evidence['selected_visible'].values()), channel
                evidence['status'] = 'passed'
                images, files, material = actual_rgb, evidence['frames_after'], evidence['material_after']
            except BaseException:
                evidence['status'] = 'failed'
                evidence['error'] = traceback.format_exc()[-8000:]
                raise
            finally:
                write(path, evidence)
    finally:
        env.close()



if __name__ == "__main__":
    run_task(args.task)
