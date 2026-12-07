"""Replay the bundled joint targets from real profile resets and check native task success."""
import argparse
from contextlib import ExitStack, closing
from hashlib import sha256
import json
from pathlib import Path

import gymnasium as gym
import numpy as np
import sapien
import torch

from . import PROFILES, families, register
from .geometry import UnavailableLayout
from .review import evidence_directory


def replay(family, profile, case):
    directory = evidence_directory(family)
    manifest = json.loads((directory / "actions.json").read_text(encoding="utf-8"))
    trials = manifest["cases"].get(case)
    if trials is None:
        raise ValueError(f"Available {family} cases: {', '.join(manifest['cases'])}")
    archive = directory / "actions.npz"
    if sha256(archive.read_bytes()).hexdigest() != manifest["actions_sha256"]:
        raise ValueError("The action archive differs from its manifest")
    rows = []
    previous = None
    with np.load(archive, allow_pickle=False) as tapes, ExitStack() as scenes:
        for trial in trials:
            uid = register(family, profile, trial["stage"])
            env = scenes.enter_context(closing(gym.make(
                uid, num_envs=1, sim_backend="physx_cpu", render_backend="none", obs_mode="state",
                control_mode="pd_joint_pos", reconfiguration_freq=0,
            )))
            base = env.unwrapped
            _, info = env.reset(seed=trial["seed"], options={"profile_layout": {"0": trial["point"]}})
            row = {"stage": trial["stage"], "env_id": uid, "reset": info["profile_layout"]["0"],
                   "reset_success": bool(info["success"].item()), "first_step": {}}
            rows.append(row)
            if trial["transfer"]:
                if previous is None or not rows[-2]["passed"]:
                    row["blocked"] = "Previous stage did not meet its replay requirements"
                    break
                try:
                    row["handoff"] = previous.unwrapped.transfer_to(env)
                except UnavailableLayout as exc:
                    row["blocked"] = str(exc)
                    break
            actions = tapes[trial["tape"]]
            if actions.ndim != 2 or actions.shape[1:] != env.action_space.shape[-1:] or not np.isfinite(actions).all():
                raise ValueError(f"Invalid command array for {uid}")
            measure_guides = getattr(base.family_spec, "tube_guide_margins", None)
            if measure_guides:
                row["guide_at_start"] = all(measure_guides(base))
                row["first_guide_failure_step"] = None if row["guide_at_start"] else 0
                row["tube_guide_frames"] = {"axis_inside_both": 0, "outer_wall_inside_both": 0}
            for step, action in enumerate(actions, 1):
                _, _, _, truncated, info = env.step(torch.as_tensor(action[None], dtype=torch.float32))
                if measure_guides:
                    axis, wall = measure_guides(base)
                    if not (axis and wall) and row["first_guide_failure_step"] is None:
                        row["first_guide_failure_step"] = step
                    row["tube_guide_frames"]["axis_inside_both"] += int(axis)
                    row["tube_guide_frames"]["outer_wall_inside_both"] += int(wall)
                for key in trial["milestones"]:
                    if key in info and bool(info[key].item()):
                        row["first_step"].setdefault(key, step)
                if bool(truncated.item()):
                    break
            row["duration"] = step
            row["native_success"] = row["final_success"] = bool(info["success"].item())
            row["guide_passed"] = (row["first_guide_failure_step"] is None) if measure_guides else None
            row["passed"] = row["native_success"] and row["guide_passed"] is not False and step == len(actions)
            print(uid, "first native success", row["first_step"].get("success"), "final", row["final_success"], flush=True)
            previous = env
    return {"passed": len(rows) == len(trials) and all(r.get("passed", False) for r in rows),
            "family": family, "profile": profile, "case": case, "trials": len(trials), "rows": rows,
            "actions_sha256": manifest["actions_sha256"], "sapien": sapien.__version__, "torch": str(torch.__version__),
            "sapien_binding_sha256": sha256(Path(sapien.pysapien.__file__).read_bytes()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=families())
    parser.add_argument("profile", choices=PROFILES)
    parser.add_argument("--case", default="representative")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = replay(args.family, args.profile, args.case)
    if args.output:
        args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    successes = sum(row.get("final_success", False) for row in result["rows"])
    executed = sum("native_success" in row for row in result["rows"])
    print(f"Final native success {successes}/{executed} executed stages")
    complete = sum(row.get("passed", False) for row in result["rows"])
    print(f"Met replay requirements {complete}/{result['trials']}")
    return int(not result["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
