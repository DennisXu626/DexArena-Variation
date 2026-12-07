"""Cold-replay a frozen two-stage action tape from the public Pipette tasks."""

import argparse
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path

import gymnasium as gym
import numpy as np
import sapien
import torch
from tasks.pipette_transfer import pipette_transfer_aspirate_liquid, pipette_transfer_dispense_liquid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("actions", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    record = json.loads(args.receipt.read_bytes())
    exact = sha256(args.actions.read_bytes()).hexdigest()
    if "issued_sha256" in record:
        assert record["issued_sha256"] == exact
    results = []
    donor = None
    with np.load(args.actions, allow_pickle=False) as tape:
        for i, stem in enumerate(("AspirateLiquid", "DispenseLiquid")):
            noise = record["robot_noises"][i]
            kw = {"robot_init_qpos_noise": noise} if noise is not None else {}
            with closing(gym.make(f"PipetteTransfer{stem}-Sharpa-v1", num_envs=1, sim_backend="physx_cpu",
                                  render_backend="none", obs_mode="state", control_mode="pd_joint_pos",
                                  reconfiguration_freq=0, position_workspace="shared_table", **kw)) as env:
                env.reset(seed=record["seed"], options={"workspace_placement": {"0": record["layout"]}})
                base = env.unwrapped
                handoff = {}
                if donor:
                    target = base.get_state_dict()
                    for section in ("actors", "articulations"):
                        target[section].update(donor[section])
                    target["pipette_task_state"] = donor["pipette_task_state"]
                    base.set_state_dict(target)
                    checked = base.get_state_dict()
                    for section in ("actors", "articulations"):
                        for name, value in donor[section].items():
                            handoff[name] = (checked[section][name] - value).abs().max().item()
                    handoff["pipette_task_state"] = (
                        checked["pipette_task_state"] - donor["pipette_task_state"]).abs().max().item()
                    assert max(handoff.values()) <= 2e-5
                first = None
                first_press = None
                for number, command in enumerate(tape[stem], 1):
                    _, _, _, _, info = env.step(torch.as_tensor(command[None], dtype=torch.float32))
                    if info["success"].item() and first is None:
                        first = number
                    if info["second_press"].item() and first_press is None:
                        first_press = number
                assert first == record["stages"][i]["first_native_step"]
                assert info["success"].item() and info["pipette_returned"].item()
                snapshot = base.get_state_dict()
                donor = {section: {name: value.clone() for name, value in snapshot[section].items()
                                   if name != base.agent.uid} for section in ("actors", "articulations")}
                donor["pipette_task_state"] = snapshot["pipette_task_state"].clone()
                results.append({"stage": stem, "first": first, "first_second_press": first_press,
                                "duration": number, "handoff_readback": handoff})
                print(stem, first, flush=True)
    binary = Path(sapien.pysapien.__file__)
    args.output.write_text(json.dumps({"seed": record["seed"], "layout": record["layout"],
        "robot_noises": record["robot_noises"], "sapien": sapien.__version__, "torch": str(torch.__version__),
        "loaded_sapien_sha256": sha256(binary.read_bytes()).hexdigest(), "actions_sha256": exact,
        "results": results}, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
