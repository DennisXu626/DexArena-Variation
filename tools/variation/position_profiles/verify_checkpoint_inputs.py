"""Check checkpoint serialization and native workspace receipts at each registered short task."""
import argparse
from contextlib import closing
from copy import deepcopy
import csv
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch
from tempfile import TemporaryDirectory

import gymnasium as gym
import numpy as np
import torch

from tools.variation.position_profiles import register
from tools.variation.position_profiles.review import evidence_directory


def native_record(base, family):
    if family == "furniture":
        return base.workspace_records.get(0)
    if family == "office":
        return base.position_workspace.episodes[0]
    if family == "nut_bolt":
        return base.get_position_workspace_records()[0]
    return base._workspace_records.get(0)


def open_scene(family, mode, stage, obs_mode):
    uid = register(family, mode, stage)
    return closing(gym.make(uid, sim_backend="physx_cpu", num_envs=1, render_backend="none",
                            obs_mode=obs_mode, control_mode="pd_joint_pos", reconfiguration_freq=0))


def save_source(family, mode, stage, point, obs_mode, path):
    with open_scene(family, mode, stage, obs_mode) as src:
        src.reset(seed=17, options={"profile_layout": {"0": point}})
        initial = deepcopy(native_record(src.unwrapped, family))
        snap = src.unwrapped.get_profile_checkpoint()
        array_request = {k: np.asarray(v, dtype=np.float32) if k.endswith("_uv") else v for k, v in point.items()}
        src.reset(seed=17, options={"profile_layout": {"0": array_request}})
        data = BytesIO()
        torch.save(src.unwrapped.get_profile_checkpoint(), data)
        data.seek(0)
        torch.save((initial, snap, torch.load(data, weights_only=True)), path)


def verify_target(family, mode, stage, obs_mode, path):
    initial, snap, restored = torch.load(path, weights_only=True)
    with open_scene(family, mode, stage, obs_mode) as dst:
        b = dst.unwrapped
        dst.reset(seed=23)
        dst.reset(options={"reset_to_env_states": snap})
        verified = native_record(b, family) == initial
        dst.reset(seed=23)
        dst.reset(options={"reset_to_env_states": {"env_states": snap["env_states"]}})
        raw_record = native_record(b, family)
        raw = raw_record is None or (raw_record.get("mode") == "restore" and "layout" not in raw_record)
        dst.reset(options={"reset_to_env_states": restored})
        numpy_ok = b.profile_records[0] == restored["profile_checkpoint"]["rows"][0]["record"]
        b.set_state_dict(deepcopy(snap["env_states"]))
        direct = native_record(b, family) is None and 0 not in b.profile_records

        obs, _ = dst.reset(seed=23)
        expected = deepcopy(obs)
        cached, info = dst.reset(options={"reset_to_env_states": {**b.get_profile_checkpoint(), "obs": obs}})
        alias_ok = equal_tree(cached, expected) and "profile_layout" in info
        arm = b.agent
        dst.step(arm.controller.from_action_dict({k: arm.robot.qpos[:, c.active_joint_indices].clone()
                                                 for k, c in arm.controller.controllers.items()}))
        before = b.get_state().clone()
        records = deepcopy(b.profile_records)
        mirror = deepcopy(native_record(b, family))
        streams = dict(b._profile_streams)
        clock = b.elapsed_steps.clone()
        last = deepcopy(b._last_obs)
        token = b._successful_step

        damage = torch.zeros((1, 1), device=b.device)
        if isinstance(obs, dict):
            bad_obs = {**obs, "unexpected_field": damage}
            damaged = deepcopy(obs)
            parent = damaged
            while True:
                key = next(iter(parent))
                if not isinstance(parent[key], dict):
                    parent[key] = damage.reshape(1, 1, 1)
                    break
                parent = parent[key]
        else:
            bad_obs = damage
            damaged = torch.zeros((1, 2), device=b.device)
        invalid = deepcopy(snap["env_states"])
        task = next((key for key in invalid if key.endswith("_task_state")), None)
        if task:
            invalid[task] = torch.zeros((1, 2), device=b.device)
        else:
            group = invalid["articulations"]
            group[next(reversed(group))] = damage
        checks = []
        for name, payload in (("obs-schema", {**snap, "obs": bad_obs}), ("obs-width", {**snap, "obs": damaged}),
                              ("native-reset-width", {"env_states": invalid}), ("native-direct-width", None)):
            try:
                if payload is None:
                    b.set_state_dict(invalid)
                else:
                    dst.reset(options={"reset_to_env_states": payload})
            except ValueError as exc:
                reason = str(exc)
            else:
                reason = ""
            intact = (torch.equal(before, b.get_state()) and records == b.profile_records
                      and mirror == native_record(b, family) and streams == b._profile_streams
                      and torch.equal(clock, b.elapsed_steps) and equal_tree(last, b._last_obs)
                      and token == b._successful_step)
            checks.append(dict(case=name, reason=reason, preserved=intact, passed=bool(reason and intact)))
        write = b.scene.set_sim_state
        for operation in ("reset", "direct"):
            calls = []
            def fail_once(*args, **kwargs):
                write(*args, **kwargs)
                calls.append(1)
                if len(calls) == 1:
                    raise RuntimeError("injected after native scene write")
            with patch.object(b.scene, "set_sim_state", fail_once):
                try:
                    if operation == "reset":
                        dst.reset(options={"reset_to_env_states": snap})
                    else:
                        b.set_state_dict(snap["env_states"])
                except RuntimeError as exc:
                    reason = str(exc)
                else:
                    reason = ""
            error = float((before - b.get_state()).abs().max())
            intact = (error <= 2e-5 and records == b.profile_records and mirror == native_record(b, family)
                      and streams == b._profile_streams and torch.equal(clock, b.elapsed_steps)
                      and equal_tree(last, b._last_obs) and token == b._successful_step)
            checks.append(dict(case=operation + "-interrupted-write", reason=reason, preserved=intact,
                               state_max_error=error, passed=intact and len(calls) == 2
                               and reason == "injected after native scene write"))
        return dict(profile=mode, stage=stage, observation_mode=obs_mode, verified_mirror=verified,
                    raw_clears_mirror=raw, direct_write_clears_record=direct, numpy_checkpoint=numpy_ok,
                    native_cached_observation=alias_ok, rejection_controls=checks, elapsed=int(clock.item()),
                    passed=all((verified, raw, direct, numpy_ok, alias_ok)) and all(r["passed"] for r in checks))


def equal_tree(left, right):
    if isinstance(right, dict):
        return left.keys() == right.keys() and all(equal_tree(left[k], v) for k, v in right.items())
    return torch.equal(left, right)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family")
    parser.add_argument("output", type=Path)
    parser.add_argument("--case", nargs=3, metavar=("STAGE", "PROFILE", "OBS_MODE"), help=argparse.SUPPRESS)
    parser.add_argument("--source", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    with (evidence_directory(args.family) / "operator_points.csv").open(encoding="utf-8", newline="") as f:
        centers = {r["stage"]: json.loads(r["point_json"]) for r in csv.DictReader(f) if r["case"] == "center"}
    if args.case:
        stage, mode, obs_mode = args.case
        if args.source is None:
            save_source(args.family, mode, stage, centers[stage], obs_mode, args.output)
            return 0
        row = verify_target(args.family, mode, stage, obs_mode, args.source)
        args.output.write_text(json.dumps(row, indent=2) + "\n", encoding="utf-8")
        return int(not row["passed"])

    # Native CPU scenes own process-level resources. A crashed child must fail
    # its case without discarding the other receipts or marking a retry green.
    rows = []
    with TemporaryDirectory() as scratch:
        for stage in centers:
            for mode in ("wide", "rectangular"):
                for obs_mode in ("state", "state_dict"):
                    output = Path(scratch) / f"{stage}-{mode}-{obs_mode}.json"
                    source = output.with_suffix(".pt")
                    case = ["--case", stage, mode, obs_mode]
                    command = [sys.executable, "-X", "faulthandler", "-m", __spec__.name, args.family]
                    proc = subprocess.run([*command, str(source), *case])
                    if proc.returncode == 0:
                        proc = subprocess.run([*command, str(output), *case, "--source", str(source)])
                    row = json.loads(output.read_bytes()) if output.exists() else {}
                    row.update(stage=stage, profile=mode, observation_mode=obs_mode, exit_code=proc.returncode,
                               passed=proc.returncode == 0 and row.get("passed", False))
                    rows.append(row)
    args.output.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    passed = sum(row["passed"] for row in rows)
    print(f"Checkpoint inputs and native receipts {passed}/{len(rows)}")
    return int(passed != len(rows))


if __name__ == "__main__":
    raise SystemExit(main())
