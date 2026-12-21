"""Check shared registration and isolation of the four families in one Python process."""
import argparse
from contextlib import ExitStack, closing
from importlib import import_module
import json
from pathlib import Path

import gymnasium as gym
from mani_skill.utils.registration import REGISTERED_ENVS
import torch

from tools.variation.position_profiles import families, register


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    ids = []
    originals = {}
    specs = {family: import_module("tools.variation.position_profiles." + family) for family in families()}
    for family, spec in specs.items():
        for uid in spec.STAGES.values():
            originals[uid] = REGISTERED_ENVS[uid].cls
        for profile in ("wide", "rectangular"):
            for stage in (*spec.STAGES, "overview"):
                uid = register(family, profile, stage)
                ids.append(dict(family=family, profile=profile, stage=stage, uid=uid,
                                repeat_same_id=uid == register(family, profile, stage)))
    native = sum(REGISTERED_ENVS[uid].cls is cls for uid, cls in originals.items())
    with ExitStack() as stack:
        scenes = [stack.enter_context(closing(gym.make(register(family, "wide", next(iter(spec.STAGES))),
                  sim_backend="physx_cpu", render_backend="none", obs_mode="state", control_mode="pd_joint_pos")))
                  for family, spec in specs.items()]
        for scene in scenes:
            scene.reset(seed=17)
        rows = []
        for i, donor in enumerate(scenes):
            for j, receiver in enumerate(scenes):
                if i != j:
                    state = receiver.unwrapped.get_state().clone()
                    try:
                        donor.unwrapped.transfer_to(receiver)
                    except ValueError as exc:
                        ok = str(exc) == "Both stages must belong to the same family and profile"
                    else:
                        ok = False
                    rows.append(dict(donor=donor.spec.id, receiver=receiver.spec.id,
                                     passed=ok and torch.equal(state, receiver.unwrapped.get_state())))
    passed = (len(specs)==4 and len(ids)==len({r["uid"] for r in ids})==30 and all(r["repeat_same_id"] for r in ids)
              and len(originals)==native==11 and len(rows)==12 and all(r["passed"] for r in rows))
    args.output.write_text(json.dumps(dict(registrations=ids, native_preserved=native, native_total=len(originals),
                                          cross_family=rows, passed=passed),indent=2)+"\n")
    print("Distinct profile IDs",len({r["uid"] for r in ids}),"/",len(ids),"native",native,"/",len(originals),
          "cross-family refusals",sum(r["passed"] for r in rows),"/",len(rows))
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
