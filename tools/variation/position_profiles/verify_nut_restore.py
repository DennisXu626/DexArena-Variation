"""Compare direct, same-frame and fresh-episode reads of the native nut task state."""
import argparse
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path

import gymnasium as gym
import numpy as np
import torch

from . import nut_bolt, register
from .review import evidence_directory


def hold(env):
    base = env.unwrapped
    return base.agent.controller.from_action_dict(
        {k: base.agent.robot.qpos[:, c.active_joint_indices].clone() for k, c in base.agent.controller.controllers.items()})


def fields(base, info):
    return dict(elapsed=int(base.elapsed_steps.item()), exit_streak=int(base._nut_aligned_exit_streak.item()),
                engagement_hold=int(base._nut_engage_hold_count.item()), aligned=bool(base._nut_aligned.item()),
                engaged=bool(base._nut_engaged.item()), success=bool(info["success"].item()))


def scene(stage, mode):
    uid = nut_bolt.STAGES[stage] if mode == "original" else register("nut_bolt", mode, stage)
    kw = {"position_workspace": "shared_table"} if mode == "original" else {}
    return closing(gym.make(uid, sim_backend="physx_cpu", render_backend="none", obs_mode="state",
                            reconfiguration_freq=0, control_mode="pd_joint_pos", **kw))


def counters(mode, tape, frame, restore):
    stage = "SeatNut"
    with scene(stage, mode) as env:
        base = env.unwrapped
        options = ({"workspace_placement": {"0": "boundary"}} if mode == "original" else
                   {"profile_layout": {"0": {"axis_uv": [.5, .5], "nut_uv": [.5, .5], "donor_index": 0}}})
        env.reset(seed=717, options=options)
        # The historical boundary tape starts outside the current free-nut rectangle.
        # Keep it on the native task. The rectangular case uses a stationary hold.
        def command(i):
            return torch.from_numpy(tape[i][None]) if mode == "original" else hold(env)

        for i in range(frame):
            *_, info = env.step(command(i))
        row = dict(mode=mode, uid=env.spec.id, saved_frame=frame, restored=restore, options=options, save=fields(base, info))
        if restore:
            state = deepcopy(base.get_state_dict())
            env.reset(seed=23)
            _, info = env.reset(options={"reset_to_env_states": {"env_states": state}})
            row["load"] = fields(base, info)
        row["same_frame"] = fields(base, base.evaluate())
        *_, info = env.step(command(frame))
        row["next_step"] = fields(base, info)
        return row


def restore_stage(stage, mode):
    with scene(stage, mode) as env:
        base = env.unwrapped
        env.reset(seed=17)
        env.step(hold(env))
        state = deepcopy(base.get_state_dict())
        before = base.get_state().clone()
        env.reset(seed=23)
        moved = not torch.equal(base.get_state(), before)
        stream = deepcopy(getattr(base, "_profile_streams", None))
        env.reset(options={"reset_to_env_states": {"env_states": state}})
        after = base.get_state_dict()
        physical = max(float((value - after[group][name]).abs().max()) for group in ("actors", "articulations")
                       for name, value in state[group].items())
        diff = (state["screwing_task_state"] - after["screwing_task_state"])[0].abs()
        changed = torch.where(diff > 2e-6)[0].tolist()
        full = float((base.get_state() - before).abs().max())
        return dict(stage=stage, mode=mode, uid=env.spec.id, full_max_abs=full, physical_max_abs=physical,
                    strict=full < 2e-6, changed_fields=changed, original=state["screwing_task_state"][0].tolist(),
                    restored=after["screwing_task_state"][0].tolist(), passed=moved and physical < 2e-6 and
                    set(changed) <= {1, 21, 23} and all(after["screwing_task_state"][0, i].item() == 0 for i in changed)
                    and stream == getattr(base, "_profile_streams", None))


def indexed_restores():
    uid = register("nut_bolt", "rectangular", "SeatNut")
    point = {"axis_uv": [.5, .5], "nut_uv": [.5, .5], "donor_index": 0}
    rows = []
    for selected in (0, 1):
        with closing(gym.make(uid, sim_backend="physx_cuda", render_backend="none", num_envs=2,
                              obs_mode="state", control_mode="pd_joint_pos", reconfiguration_freq=0)) as env:
            base = env.unwrapped
            env.reset(seed=717, options={"profile_layout": {"0": point, "1": point}})
            env.step(hold(env))
            state = deepcopy(base.get_state_dict())
            def select(value):
                if isinstance(value, dict):
                    return {k: select(v) for k, v in value.items()}
                return value[selected:selected+1].clone()
            saved = select(state)
            held = 1 - selected
            held_state = base.get_state()[held].clone()
            held_elapsed = base.elapsed_steps[held].item()
            def streak():
                return base._nut_aligned_exit_streak.tolist()
            before = streak()
            env.reset(options={"env_idx": [selected], "reset_to_env_states": {"env_states": saved}})
            loaded = streak()
            held_delta = (held_state - base.get_state()[held]).abs().max().item()
            elapsed = base.elapsed_steps.tolist()
            base.evaluate()
            reread = streak()
            env.step(hold(env))
            following = streak()
            rows.append(dict(selected=selected, before=before, load=loaded, same_frame=reread,
                             next_step=following, elapsed_at_load=elapsed, held_state_max_abs=held_delta,
                             passed=before == loaded == reread and following == [v+1 for v in loaded] and
                             elapsed[selected] == 0 and elapsed[held] == held_elapsed and held_delta == 0))
    return rows


def legacy_states():
    rows = []
    with scene("SeatNut", "original") as env:
        base = env.unwrapped
        env.reset(seed=717, options={"workspace_placement": {"0": "boundary"}})
        env.step(hold(env))
        snapshot = deepcopy(base.get_state_dict())
        for width in (19, 20, 22, 24):
            legacy = dict(snapshot, screwing_task_state=snapshot["screwing_task_state"][:, :width].clone())
            _, info = env.reset(options={"reset_to_env_states": {"env_states": legacy}})
            saved = fields(base, info)
            repeat = fields(base, base.evaluate())
            env.step(hold(env))
            rows.append(dict(width=width, load=saved, same_frame=repeat, next_streak=int(base._nut_aligned_exit_streak.item()),
                             passed=saved == repeat and base._nut_aligned_exit_streak.item() == saved["exit_streak"] + 1))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--paired", action="store_true", help="Exercise indexed SeatNut restores on CUDA")
    args = parser.parse_args()
    if args.paired:
        rows = indexed_restores()
        args.output.write_text(json.dumps(rows, indent=2) + "\n")
        print("Indexed restore and next step", sum(r["passed"] for r in rows), "/", len(rows))
        return int(not all(r["passed"] for r in rows))
    legacy = legacy_states()
    directory = evidence_directory("nut_bolt")
    case = json.loads((directory / "actions.json").read_text())["cases"]["recorded-boundary"][0]
    restored, counts = [], []
    with np.load(directory / "actions.npz", allow_pickle=False) as tapes:
        tape = tapes[case["tape"]]
        for mode in ("original", "rectangular"):
            restored.extend(restore_stage(stage, mode) for stage in nut_bolt.STAGES if stage != "Long")
            for frame in ((1, 553, 554) if mode == "original" else (1, 4, 5)):
                direct, resumed = (counters(mode, tape, frame, restore) for restore in (False, True))
                keys = set(direct["save"]) - {"elapsed"}
                matched = all(direct["save"][k] == resumed["load"][k] == resumed["same_frame"][k] ==
                              direct["same_frame"][k] and direct["next_step"][k] == resumed["next_step"][k]
                              for k in keys)
                if mode == "rectangular":
                    matched = (matched and direct["save"]["exit_streak"] == frame
                               and direct["next_step"]["exit_streak"] == frame + 1)
                counts.append(dict(direct=direct, resumed=resumed, passed=matched))
    args.output.write_text(json.dumps(dict(restore=restored, counters=counts, legacy=legacy), indent=2) + "\n")
    for name, group in (("physical and counters, with rebased clocks", restored), ("same-frame and next step", counts)):
        print(name, sum(r["passed"] for r in group), "/", len(group))
    print("Strict full state", sum(r["strict"] for r in restored), "/", len(restored))
    return int(not all(r["passed"] for r in restored + counts + legacy))


if __name__ == "__main__":
    raise SystemExit(main())
