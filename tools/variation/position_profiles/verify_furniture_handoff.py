"""Check the real LayFlatPanel action before success and at the receiving boundary."""
import argparse
from contextlib import ExitStack, closing
from copy import deepcopy
import json
from pathlib import Path

import gymnasium as gym
import numpy as np
import torch

from . import register
from .geometry import UnavailableLayout
from .review import evidence_directory


def probe(source, receiver):
    count = int(source.settle_counter.item())
    state = receiver.unwrapped.get_state().clone()
    try:
        source.transfer_to(receiver)
    except UnavailableLayout as exc:
        result = dict(accepted=False, reason=str(exc), receiver_unchanged=torch.equal(state, receiver.unwrapped.get_state()))
    else:
        result = dict(accepted=True)
    return dict(count_before=count, count_after=int(source.settle_counter.item()), **result)


def measure(profile, trials, actions):
    with ExitStack() as stack:
        envs = []
        for trial in trials[:2]:
            uid = register("furniture", profile, trial["stage"])
            env = stack.enter_context(closing(gym.make(uid, sim_backend="physx_cpu", render_backend="none",
                                      obs_mode="state", control_mode="pd_joint_pos", reconfiguration_freq=0)))
            env.reset(seed=trial["seed"], options={"profile_layout": {"0": trial["point"]}})
            envs.append(env)
        donor, receiver = envs
        source = donor.unwrapped
        rows = []
        first = None
        for step, command in enumerate(actions, 1):
            *_, info = donor.step(torch.from_numpy(command[None]))
            success = bool(info["success"].item())
            if (source.settle_counter.item() == source.SETTLE_STEPS - 1 or success or step in (137, 218)):
                result = probe(source, receiver)
                rows.append(dict(step=step, native_success=success, panel_pose=source.panel.pose.raw_pose[0].tolist(),
                                 **result))
                first = step if success and first is None else first
                if result["accepted"]:
                    state = deepcopy(source.get_state_dict())
                    source.set_state_dict(state)
                    restored = probe(source, receiver)
                    donor.reset(seed=17)
                    reset = probe(source, receiver)
                    break
        else:
            raise RuntimeError("No transferable frame in the archived action")
        passed = (any(not r["native_success"] for r in rows) and all(
            r["count_before"] == r["count_after"] and (r["native_success"] or not r["accepted"]) and
            r.get("receiver_unchanged", True) for r in rows) and not reset["accepted"] and not restored["accepted"])
        return dict(profile=profile, first_native_success=first, first_accepted=step,
                    attempts=rows, after_restore=restored, after_reset=reset, passed=passed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    directory = evidence_directory("furniture")
    trials = json.loads((directory / "actions.json").read_text())["cases"]["representative"]
    with np.load(directory / "actions.npz", allow_pickle=False) as archive:
        rows = [measure(p, trials, archive[trials[0]["tape"]]) for p in ("wide", "rectangular")]
    args.output.write_text(json.dumps(rows, indent=2) + "\n")
    passed = sum(row["passed"] for row in rows)
    print("Handoff controls", passed, "/", len(rows))
    raise SystemExit(int(passed != len(rows)))
