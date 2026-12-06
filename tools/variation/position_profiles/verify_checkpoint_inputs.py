"""Check checkpoint serialization and native workspace receipts at each registered short task."""
import argparse
from contextlib import ExitStack, closing
from copy import deepcopy
import csv
from io import BytesIO
import json
from pathlib import Path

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


def run(family, mode, stage, point):
    with ExitStack() as stack:
        uid = register(family, mode, stage)
        def open_scene():
            return stack.enter_context(closing(gym.make(uid, sim_backend="physx_cpu", num_envs=1,
                render_backend="none", obs_mode="state", control_mode="pd_joint_pos", reconfiguration_freq=0)))
        src, dst = open_scene(), open_scene()
        src.reset(seed=17, options={"profile_layout": {"0": point}})
        initial = deepcopy(native_record(src.unwrapped, family))
        snap = src.unwrapped.get_profile_checkpoint()
        dst.reset(seed=23)
        dst.reset(options={"reset_to_env_states": snap})
        verified = native_record(dst.unwrapped, family) == initial

        dst.reset(seed=23)
        dst.reset(options={"reset_to_env_states": {"env_states": snap["env_states"]}})
        raw_record = native_record(dst.unwrapped, family)
        raw = raw_record is None or (raw_record.get("mode") == "restore" and "layout" not in raw_record)
        array_request = {k: np.asarray(v, dtype=np.float32) if k.endswith("_uv") else v for k, v in point.items()}
        src.reset(seed=17, options={"profile_layout": {"0": array_request}})
        try:
            data = BytesIO()
            torch.save(src.unwrapped.get_profile_checkpoint(), data)
            data.seek(0)
            restored = torch.load(data, weights_only=True)
            dst.reset(options={"reset_to_env_states": restored})
            numpy_ok = dst.unwrapped.profile_records[0] == restored["profile_checkpoint"]["rows"][0]["record"]
            error = ""
        except (ValueError, TypeError, RuntimeError) as exc:
            numpy_ok, error = False, f"{type(exc).__name__}: {exc}"

        dst.unwrapped.set_state_dict(deepcopy(snap["env_states"]))
        direct = native_record(dst.unwrapped, family) is None and 0 not in dst.unwrapped.profile_records
        return dict(profile=mode, stage=stage, verified_mirror=verified, raw_clears_mirror=raw,
                    direct_write_clears_record=direct, numpy_checkpoint=numpy_ok, error=error,
                    passed=verified and raw and direct and numpy_ok)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with (evidence_directory(args.family) / "operator_points.csv").open(encoding="utf-8", newline="") as f:
        centers = {r["stage"]: json.loads(r["point_json"]) for r in csv.DictReader(f) if r["case"] == "center"}
    rows = [run(args.family, mode, stage, point) for stage, point in centers.items()
            for mode in ("wide", "rectangular")]
    args.output.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    passed = sum(row["passed"] for row in rows)
    print(f"Checkpoint inputs and native receipts {passed}/{len(rows)}")
    return int(passed != len(rows))


if __name__ == "__main__":
    raise SystemExit(main())
