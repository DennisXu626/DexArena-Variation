"""Measure artificial placement witnesses separately from resettable scenes."""
import argparse
from contextlib import ExitStack, closing
import csv
from importlib import import_module
import json
import math
from pathlib import Path

import gymnasium as gym
import torch
from mani_skill.utils.structs import Pose

from tools.variation.position_profiles import register
from tools.variation.position_profiles.review import evidence_directory


def measure(family, profile, label, value):
    spec = import_module("tools.variation.position_profiles." + family)
    stage, following = list(spec.STAGES)[:2]
    with ExitStack() as stack:
        def scene(name):
            native = profile == "original"
            uid = spec.STAGES[name] if native else register(family, profile, name)
            kw = {"position_workspace": spec.workspace_mode(name)} if native else {}
            env = stack.enter_context(closing(gym.make(uid, sim_backend="physx_cpu", render_backend="none",
                obs_mode="state", control_mode="pd_joint_pos", reconfiguration_freq=0, **kw)))
            if native:
                env.reset(seed=17)
            else:
                with (evidence_directory(family) / "operator_points.csv").open() as source:
                    point = next(r for r in csv.DictReader(source) if r["stage"] == name and r["case"] == "center")
                env.reset(seed=17, options={"profile_layout": {"0": json.loads(point["point_json"])}})
            return env
        donor = scene(stage)
        target = None if profile == "original" else scene(following)
        b = donor.unwrapped
        if family == "furniture":
            actor, xy, z, yaw = b.panel, spec.CENTER, spec.lay.PANEL_HALF[2], value
        else:
            actor, xy, z, yaw = b.bolt, [value,0], b.bolt_height/2, 0
        a = math.radians(yaw) / 2
        actor.set_pose(Pose.create_from_pq(p=[*xy,z],q=[math.cos(a),0,0,math.sin(a)]))
        zero = torch.zeros_like(actor.get_linear_velocity())
        actor.set_linear_velocity(zero)
        actor.set_angular_velocity(zero)
        candidate = (b._task_quantities()["placed_now"] if family == "furniture" else b._bolt_placement_state()[0])
        row = dict(stage=stage, uid=donor.spec.id, profile=profile, fixture=label, seed=17,
                   xyz_wxyz=actor.pose.raw_pose[0].tolist(), native_candidate=bool(candidate.item()),
                   first_native_success=None, transfer=None)
        for step in range(1,17):
            action = b.agent.controller.from_action_dict({k:b.agent.robot.qpos[:,c.active_joint_indices].clone()
                       for k,c in b.agent.controller.controllers.items()})
            _, _, _, _, info = donor.step(action)
            if bool(info["success"].item()):
                row["first_native_success"] = step
                if target:
                    try:
                        b.transfer_to(target)
                    except ValueError as exc:
                        row["transfer"] = {"accepted":False,"reason":str(exc)}
                    else:
                        row["transfer"] = {"accepted":True}
                break
        return row


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("family",choices=("furniture","nut_bolt"))
    p.add_argument("output",type=Path)
    args = p.parse_args()
    cases = ([("centre",0.),("native-only-rectangle",10.),("outside-native",35.)] if args.family == "furniture"
             else [("centre",-.120),("native-only-rectangle",-.055),("outside-native",.005)])
    rows = [measure(args.family,m,case,v) for case,v in cases for m in ("original","wide","rectangular")]
    for row in rows:
        inside = row["fixture"] != "outside-native"
        transfer = row["transfer"]
        expected_transfer = row["fixture"] == "centre" or row["profile"] == "wide"
        row["passed"] = (row["native_candidate"] == inside and
                         (row["first_native_success"] is not None) == inside and
                         (transfer is None if row["profile"] == "original" or not inside
                          else transfer is not None and transfer["accepted"] == expected_transfer))
    args.output.write_text(json.dumps(rows, indent=2) + "\n")
    for r in rows:
        print(r["fixture"],r["profile"],r["native_candidate"],r["first_native_success"],r["transfer"])
    print("Placement fixtures", sum(r["passed"] for r in rows), "/", len(rows))
    raise SystemExit(int(not all(r["passed"] for r in rows)))
