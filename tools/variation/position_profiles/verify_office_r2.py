"""Reproduce the TypeKeys R2 layout, appearance and controller check on native and profiled entries."""
import argparse
from contextlib import closing
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import gymnasium as gym
import numpy as np
from PIL import Image
import torch

from tasks.office_desk.office_desk_type_keys import _key_target_marker_pose
from tools.variation import check_office_devices_runtime as office
from tools.variation import check_ten_environment_paired as paired
from . import register
from .office import STAGES


# Prime both controller rows and instrument the same callbacks as the archived R2 run.
CALLBACKS = ("evaluate", "get_obs")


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


def prime(base):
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


def frames(root, images):
    files = {}
    for camera, batch in images.items():
        for i, rgb in enumerate(batch):
            key = sha256(rgb.tobytes()).hexdigest()
            path = root / (key + ".png")
            if not path.exists():
                Image.fromarray(rgb).save(path)
            files[f"{camera}/env{i}"] = path.name
    return files


def markers(base):
    result = []
    for i, links in enumerate(base._target_links):
        slot = int(base.sequence_index[i])
        key = links[slot]
        target = _key_target_marker_pose(key, pose=key.pose.sp).p
        raw = base.key_target_marker.pose.raw_pose[i].tolist()
        result.append(dict(slot=slot, key=key.name, key_pose=key.pose.raw_pose[0].tolist(),
                           marker_pose=raw, target_xyz_m=target.tolist(),
                           error_m=float(np.linalg.norm(np.asarray(raw[:3]) - target))))
    return result


def position(env, profile, case, indices):
    base = env.unwrapped
    if profile == "original":
        if case == "nominal":
            return {"position_layout": {str(i): {} for i in indices}}
        return {"workspace_placement": {str(i): case for i in indices}}
    xy, yaw = base.position_workspace.fixed("reference" if case == "nominal" else case)
    point = {"keyboard_xy_m": list(xy), "keyboard_yaw_deg": yaw}
    for device in ("laptop", "mouse"):
        (x, y), deg = base.position_workspace.fixed("reference", device)
        point.update({device + "_xy_m": [x, y], device + "_yaw_deg": deg})
    return {"profile_layout": {str(i): deepcopy(point) for i in indices}}


def run(profile, root):
    selected_ids = {"office_devices_appearance": "variant_1", "office_keyboard_appearance": "variant_2"}
    original = {k: {"scheme_id": "original"} for k in selected_ids}
    variant = {k: {"scheme_id": v} for k, v in selected_ids.items()}
    kw = dict(model_id="13106", show_guidance_markers=True, robot_init_qpos_noise=0,
              num_envs=2, sim_backend="physx_cuda", render_backend="gpu", obs_mode="rgb+segmentation",
              render_mode="rgb_array", control_mode="pd_joint_pos", reconfiguration_freq=0, reward_mode="sparse",
              sim_config={"gpu_memory_config": {"max_rigid_contact_count": 2**17,
                          "max_rigid_patch_count": 2**16, "found_lost_pairs_capacity": 2**20}},
              **{k: {"enabled": True, **v} for k, v in original.items()})
    uid = STAGES["TypeKeys"] if profile == "original" else register("office", profile, "TypeKeys")
    if profile == "original":
        kw["position_workspace"] = True
    with closing(gym.make(uid, **kw)) as env:
        base = env.unwrapped
        base._office_checker_keycap_atlas = True
        rgb_refs = {}
        for case in ("far", "nominal"):
            obs, _ = env.reset(seed=717, options={**position(env, profile, case, (0, 1)), **original})
            rgb_refs[case] = (read_rgb(env, obs, office), base.keyboard.pose.raw_pose.clone())
        initial = {**position(env, profile, "near", (0, 1)), **original}
        obs, _ = env.reset(seed=717, options=initial)
        before = read_rgb(env, obs, office)
        native_materials = office.materials(base)
        bindings = shape_bindings(base, office, selected_ids)
        rows = []
        for row, case in ((1, "far"), (0, "nominal")):
            held = 1 - row
            marker_before = markers(base)
            primed = prime(base)
            state = base.get_state()[held].clone()
            held_material = office.materials(base)[held]
            previous_records = {k: deepcopy(getattr(base, "_" + k).records) for k in selected_ids}
            request = {"env_idx": [row], **position(env, profile, case, [row]), **variant}
            (obs, _), trace = reset_trace(env, request, paired.control_targets)
            deltas = target_deltas(primed["targets"], trace, held)
            marker_after = markers(base)
            after = read_rgb(env, obs, office)
            reference, expected = rgb_refs[case]
            errors = (base.keyboard.pose.raw_pose[row] - expected[row]).abs()
            selected_visible = visual_deltas(reference, after, row, bindings)
            held_rgb = paired.image_diff(before[0], after[0], held, strict=False)
            actual_ids = {k: list(getattr(base, "_" + k).schemes) for k in selected_ids}
            expected_ids = {k: (["original", v] if row else [v, v]) for k, v in selected_ids.items()}
            office.verify(base, expected_ids["office_devices_appearance"], native_materials,
                         keycap_ids=expected_ids["office_keyboard_appearance"])
            records_ok = True
            for name, previous in previous_records.items():
                records = getattr(base, "_" + name).records
                records_ok &= (records[:-1] == previous and records[-1]["env_idx"] == row and
                               records[-1]["scheme_id"] == selected_ids[name])
            state_error = (state - base.get_state()[held]).abs().max().item()
            evidence = dict(selected=row, case=case, request=request, actual=base.keyboard.pose.raw_pose.tolist(),
                            selected_reference=expected[row].tolist(), max_component_error=errors.max().item(),
                            held_state_max_abs=state_error, held_rgb=held_rgb, schemes=actual_ids,
                            held_material_identical=office.materials(base)[held] == held_material,
                            material_bindings_verified=True, records_appended_to_selected=records_ok,
                            primed=primed, callback_targets=trace, held_target_deltas=deltas,
                            marker_before=marker_before, marker_after=marker_after, selected_visible=selected_visible,
                            frames_before=frames(root, before[0]), frames_after=frames(root, after[0]),
                            original_at_selected_pose=frames(root, reference[0]))
            evidence["passed"] = bool(
                actual_ids == expected_ids and records_ok and evidence["held_material_identical"] and
                state_error == 0 and evidence["max_component_error"] < 1e-5 and
                all(max(t["max_abs_by_field"].values()) == 0 for t in deltas) and
                all(v["channels"] == 0 for v in held_rgb.values()) and
                marker_before[held] == marker_after[held] and
                all(m["error_m"] < 2e-6 for m in marker_before + marker_after) and
                all(any(cam[k]["entity_pixels_changed_over_8"] for cam in selected_visible.values()) for k in selected_ids))
            rows.append(evidence)
            before = after
        return dict(uid=uid, seed=717, constructor=kw, initial=initial, rows=rows,
                    asset_hashes=office.asset_hashes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=("original", "rectangular"))
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    office.configure_runtime()
    directory = args.directory
    directory.mkdir(parents=True, exist_ok=True)
    result = run(args.profile, directory)
    (directory / (args.profile + ".json")).write_text(json.dumps(result, indent=2) + "\n")
    passed = sum(item["passed"] for item in result["rows"])
    print("Passed", passed, "/", len(result["rows"]))
    raise SystemExit(int(passed != len(result["rows"])))
