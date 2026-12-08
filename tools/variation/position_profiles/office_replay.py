"""Cold-replay the frozen Office commands and report native events and physical state."""
import argparse
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path

import gymnasium as gym
import numpy as np
import torch

from . import register

SCREEN = Path(__file__).resolve().parents[3] / "docs/variation/position_profiles/office/screen"


def scalar_events(info):
    return {key: val.item() for key, val in info.items() if torch.is_tensor(val) and val.numel() == 1}


def snapshot(base):
    robot = base.agent.robot
    data = {"robot_qpos": robot.qpos[0], "robot_qvel": robot.qvel[0]}
    for role, (actor, index) in base.profile_objects(0).items():
        if actor is None:
            continue
        data[role] = actor.pose.raw_pose[index]
        if hasattr(actor, "get_qpos"):
            data[role + "_qpos"] = actor.qpos[index]
            data[role + "_qvel"] = actor.qvel[index]
    for name, ctrl in base.agent.controller.controllers.items():
        if name.endswith("arm"):
            data[name + "_wrist"] = ctrl.joints[-1].child_link.pose.raw_pose[0]
        if hasattr(ctrl, "_target_qpos") and ctrl._target_qpos is not None:
            data[name + "_target"] = ctrl._target_qpos[0]
    for link in robot.links:
        if link.name.endswith(("_fingertip", "_elastomer")):
            data[link.name] = link.pose.raw_pose[0]
    return {key: val.detach().cpu().numpy().copy() for key, val in data.items()}


def watch_contacts(base):
    """Collect integrated impulses involving the robot across every physics substep."""
    entities = {p._bodies[0].entity for p in base.agent.robot.links}
    previous = base._after_simulation_step
    impulses = {}
    def capture():
        previous()
        for contact in base.scene.px.get_contacts():
            a, b = [body.entity for body in contact.bodies]
            if a not in entities and b not in entities:
                continue
            value = sum(float(np.linalg.norm(pt.impulse)) for pt in contact.points)
            if value > 1e-7:
                names = tuple(sorted((a.name, b.name)))
                impulses[names] = impulses.get(names, 0.) + value
    base._after_simulation_step = capture
    return previous, impulses


def run(case_id, manifest, output, profile, archive=None):
    spec = json.loads(manifest.read_bytes())
    row = spec["cases"][case_id]
    tape_path = manifest.parent / spec["commands"]
    if sha256(tape_path.read_bytes()).hexdigest() != spec["commands_sha256"]:
        raise ValueError("Command archive digest mismatch")
    if archive is None:
        with np.load(tape_path, allow_pickle=False) as arrays:
            commands = arrays[case_id].copy()
    else:
        commands = archive[case_id]
    if sha256(commands.tobytes()).hexdigest() != row["action_sha256"] or not np.isfinite(commands).all():
        raise ValueError("Invalid action tape")
    uid = register("office", profile, row["stage"])
    config = dict(sim_backend="physx_cpu", render_backend="none", control_mode="pd_joint_pos",
                  obs_mode="state", reconfiguration_freq=0, num_envs=1)
    with closing(gym.make(uid, **config)) as env:
        _, info = env.reset(seed=row["seed"], options={"profile_layout":{"0":row["point"]}})
        if bool(info["success"].item()):
            raise ValueError("Native success at reset")
        initial = info["profile_layout"]["0"]
        base = env.unwrapped
        if commands.ndim != 2 or commands.shape[1] != env.action_space.shape[-1]:
            raise ValueError("Action and native controller dimensions differ")
        flags = [scalar_events(info)]
        states = [snapshot(base)]
        labels, contact_rows = {}, []
        hook, impulses = watch_contacts(base)
        first = None
        try:
            for tick in range(1,row["max_steps"]+1):
                command = commands[min(tick,len(commands))-1]
                _, _, _, cut, info = env.step(torch.as_tensor(command[None], device=base.device))
                flags.append(scalar_events(info))
                states.append(snapshot(base))
                for pair, value in impulses.items():
                    label = labels.setdefault(pair,len(labels))
                    contact_rows.append((tick,label,value))
                impulses.clear()
                if flags[-1]["success"]:
                    first = tick
                    break
                if bool(cut.item()):
                    break
        finally:
            base._after_simulation_step = hook
    output.mkdir(parents=True,exist_ok=True)
    dest = output / (case_id+".npz")
    if any(t.keys()!=states[0].keys() for t in states):
        raise ValueError("State schema changed during the episode")
    np.savez_compressed(dest, **{k:np.stack([s[k] for s in states]) for k in states[0]},
                        contacts=np.asarray(contact_rows,dtype=float).reshape(-1,3))
    report = dict(id=case_id,uid=uid,config=config,profile=profile,seed=row["seed"],request=row["point"],
                  reset=initial,explicit_resets=1,vote="P" if first is not None else "F",
                  first_native=first,steps=tick,native_terminal=bool(flags[-1]["success"]),events=flags,
                  action_sha256=row["action_sha256"],manifest_sha256=sha256(manifest.read_bytes()).hexdigest(),
                  trace_sha256=sha256(dest.read_bytes()).hexdigest(),contact_pairs=list(labels),
                  terminal={k:v.tolist() for k,v in states[-1].items() if k in ("laptop","mouse","keyboard","laptop_qpos","mouse_qpos")})
    (output/(case_id+".json")).write_text(json.dumps(report,allow_nan=False)+"\n")
    print(case_id,report["vote"],tick,flush=True)
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest",type=Path,default=SCREEN/"regular"/"short-actions.json")
    sel=p.add_mutually_exclusive_group(required=True)
    sel.add_argument("--case")
    sel.add_argument("--all",action="store_true",help="Replay the complete frozen manifest.")
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--profile",choices=("wide","rectangular"),default="rectangular")
    a=p.parse_args()
    if a.case:
        return int(run(a.case,a.manifest,a.output,a.profile)["vote"] != "P")
    spec = json.loads(a.manifest.read_bytes())
    tape_path = a.manifest.parent / spec["commands"]
    with np.load(tape_path, allow_pickle=False) as archive:
        votes = {key: run(key, a.manifest, a.output, a.profile, archive)["vote"] for key in spec["cases"]}
    passed = sum(sum(votes[key] == "P" for key in group["cases"]) >= group["T"] for group in spec["groups"].values())
    print(f"Native successes {sum(v == 'P' for v in votes.values())}/{len(votes)}")
    print(f"Groups at threshold {passed}/{len(spec['groups'])}")
    return int(passed != len(spec["groups"]))


if __name__=="__main__":
    raise SystemExit(main())
