"""Run a profiled task in an installed MANUS operator or its matching VR mirror."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import PROFILES, families, register
from .review import select_point


LEGACY = {
    "LayFlatPanel": "furniture_panel_lay_flat", "InsertRail": "furniture_rail_insert_groove",
    "FastenScrew": "furniture_screw_fasten", "OpenLaptop": "office_laptop", "TypeKeys": "office_keyboard",
    "ClickMouse": "office_mouse", "AspirateLiquid": "pipette_aspirate", "DispenseLiquid": "pipette_dispense",
    "PickBolt": "screwing_bolt_pick_place", "SeatNut": "screwing_nut_pick_place", "TurnNut": "screwing_turn",
}


def main():
    from mani_skill.utils.registration import REGISTERED_ENVS, register_env

    argv = sys.argv[1:]
    split = argv.index("--") if "--" in argv else len(argv)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=families())
    parser.add_argument("profile", choices=PROFILES)
    parser.add_argument("stage", choices=LEGACY)
    parser.add_argument("--teleop-root", type=Path, required=True)
    parser.add_argument("--mirror", action="store_true", help="Launch the VR display process")
    parser.add_argument("--case", help="Named point from the family operator sheet")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--point", type=json.loads)
    args = parser.parse_args(argv[:split])
    select_point(args, parser)
    root = args.teleop_root.expanduser().resolve()
    if not (root / "data_gen/teleop/manus_teleop.py").is_file():
        parser.error("The teleop root must contain data_gen/teleop/manus_teleop.py")
    uid = register(args.family, args.profile, args.stage)
    spec = REGISTERED_ENVS[uid]

    class OperatorTrial(spec.cls):
        def reset(self, seed=None, options=None):
            options = dict(options or {})
            if "reset_to_env_states" not in options:
                if args.point is not None:
                    options["profile_layout"] = {"0": deepcopy(args.point)}
                if seed is not None or getattr(self, "_fixed_operator_trial", True):
                    seed = args.seed
            obs, info = super().reset(seed=seed, options=options)
            if "profile_layout" in info:
                record = info["profile_layout"]["0"]
                self._fixed_operator_trial = record["mode"] == "fixed"
                print(json.dumps(record, sort_keys=True), flush=True)
            return obs, info

    suffix = sha256(json.dumps([args.seed, args.point], sort_keys=True).encode()).hexdigest()[:12]
    trial_id = uid.replace("-v1", f"-Trial{suffix}-v1")
    register_env(trial_id, max_episode_steps=spec.max_episode_steps,
                 asset_download_ids=spec.asset_download_ids, **spec.default_kwargs)(OperatorTrial)
    native = REGISTERED_ENVS[spec.cls.family_spec.STAGES[args.stage]]
    hand = "left" if "_left_" in native.default_kwargs["robot_uids"] else "right"
    module = LEGACY[args.stage]
    sys.path.append(str(root))
    # The legacy task package imports its own classes during startup. The unique
    # trial ID above selects the profiled class when either process calls gym.make.
    if args.mirror:
        from data_gen.teleop.vr_native import mirror as runner
        flags = []
    else:
        from data_gen.teleop import manus_teleop as runner
        flags = ["--hand-model", "sharpa", "--hand", hand, "--arm-ik", "nullspace"]
    sys.argv = [runner.__file__, "--task", module, "--env-id", trial_id, *flags, *argv[split + 1:]]
    runner.main()


if __name__ == "__main__":
    main()
