"""Isolate FastenScrew RGB across camera reads, same-layout and moved resets."""
import argparse
from contextlib import closing
import csv
import json
from pathlib import Path

import gymnasium as gym
import numpy as np

from tools.variation.position_profiles import register
from tools.variation.position_profiles.review import evidence_directory
from tools.variation.position_profiles.verify import capture_rows, reference_point, save_pair


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--physx-gpu-dir", type=Path, help="Provided by the Windows SDK launcher")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    out = args.output
    out.mkdir(exist_ok=True, parents=True)
    stage = "FastenScrew"
    with (evidence_directory("furniture") / "operator_points.csv").open(encoding="utf-8") as stream:
        point = reference_point(stage, [r for r in csv.DictReader(stream) if r["stage"] == stage])
    uid = register("furniture", "rectangular", stage)
    kw = dict(num_envs=2, sim_backend="physx_cuda", render_backend="gpu", obs_mode="rgb",
              control_mode="pd_joint_pos", reconfiguration_freq=0)
    initial = {"0": point, "1": point}
    result = dict(uid=uid, constructor=kw, initial=initial, seed=17, arm_delta=[.055, -.055], rows=[])
    with closing(gym.make(uid, **kw)) as env:
        base = env.unwrapped
        for op in ("render", "same", "move", "move", "same", "render"):
            _, info = env.reset(seed=17, options={"profile_layout": initial})
            group = base.agent.controller
            action = group.from_action_dict({k: base.agent.robot.qpos[:, c.active_joint_indices].clone()
                                             for k, c in group.controllers.items()})
            action[:, group.action_mapping["arm"][0]] += action.new_tensor(result["arm_delta"])
            before, a = capture_rows(base, env.step(action)[0], True)
            request = None
            if op == "render":
                obs = base.get_obs()
            else:
                request = dict(point)
                if op == "move":
                    lo, hi = np.asarray(info["profile_layout"]["0"]["bounds_m"]["panel"])
                    request.update(panel_xy_m=(lo + (hi - lo) * [.3, .55]).tolist(), panel_yaw_deg=-3.)
                obs, _ = env.reset(options={"env_idx": [0], "profile_layout": {"0": request}})
            after, b = capture_rows(base, obs, True)
            rgb = save_pair(out / "frames", a, b)
            changed = sorted(k for k in before[1].keys() | after[1].keys()
                             if before[1].get(k) != after[1].get(k))
            passed = not changed and (op != "move" or before[0]["object/panel"] != after[0]["object/panel"])
            result["rows"].append(dict(op=op, selected=0, held=1, request=request, rgb=rgb,
                                       before=before, after=after, held_changes=changed, passed=passed))
    (out / "controls.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return int(not all(row["passed"] for row in result["rows"]))


if __name__ == "__main__":
    raise SystemExit(main())
