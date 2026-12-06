"""Compare fresh and reused CPU scenes at the northwest fixed request and seed."""
import argparse
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path

import gymnasium as gym
import numpy as np
import torch

from . import register, pipette
from .review import evidence_directory


def channels(base):
    return {section + "/" + name: sha256(value.detach().cpu().numpy().tobytes()).hexdigest()
            for section, entries in base.get_state_dict().items()
            for name, value in (entries.items() if isinstance(entries, dict) else [("state", entries)])}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    out = p.parse_args().output
    d = evidence_directory("pipette")
    manifest = json.loads((d / "actions.json").read_text())
    action = manifest["cases"]["northwest"][0]
    if sha256((d / "actions.npz").read_bytes()).hexdigest() != manifest["actions_sha256"]:
        raise ValueError("Frozen actions differ")
    with np.load(d / "actions.npz", allow_pickle=False) as z:
        tape = z[action["tape"]]
    rows = []
    for profile in ("original", "wide", "rectangular"):
        native = profile == "original"
        uid = pipette.STAGES[action["stage"]] if native else register("pipette", profile, action["stage"])
        options = {"workspace_placement" if native else "profile_layout": {"0": action["point"]}}
        extra = {"position_workspace": "shared_table"} if native else {}
        with closing(gym.make(uid, num_envs=1, reconfiguration_freq=0, sim_backend="physx_cpu", render_backend="none",
                              obs_mode="state", control_mode="pd_joint_pos", **extra)) as env:
            for repeat in range(3):
                env.reset(seed=action["seed"], options=options)
                state = channels(env.unwrapped)
                first = None
                for step, cmd in enumerate(tape, 1):
                    *_, info = env.step(torch.from_numpy(cmd[None]))
                    if info["success"].item() and first is None:
                        first = step
                rows.append(dict(profile=profile, repeat=repeat, seed=action["seed"], reset_state=state,
                                 first_success=first, terminal=bool(info["success"].item())))
    base = rows[:3]
    for row in rows:
        match = base[row["repeat"]]
        row["matches_native_reset"] = row["reset_state"] == match["reset_state"]
        row["matches_native_terminal"] = row["terminal"] == match["terminal"]
    out.write_text(json.dumps(rows, indent=2) + "\n")
    count = sum(r["matches_native_terminal"] and r["matches_native_reset"] for r in rows)
    print("Native/reset and terminal agreement", count, "/", len(rows))
    return int(count != len(rows))


if __name__ == "__main__":
    raise SystemExit(main())
