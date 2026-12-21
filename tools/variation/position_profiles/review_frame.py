"""Save the initial display frame and sensor poses of a named Long task."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path

import gymnasium as gym

from . import families, register
from .review import evidence_directory, select_point
from ..display_camera import DisplayCamera


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=families())
    parser.add_argument("case")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.stage, args.profile, args.point, args.seed = "Long", "rectangular", None, None
    select_point(args, parser)
    uid = register(args.family, args.profile, args.stage)
    config = dict(sim_backend="physx_cpu", render_backend="sapien_cpu", num_envs=1,
                  control_mode="pd_joint_pos", reconfiguration_freq=0,
                  obs_mode="state", display_views=True)
    options = {"profile_layout": {"0": args.point}}
    with closing(gym.make(uid, **config)) as env:
        _, info = env.reset(seed=args.seed, options=options)
        record = info["profile_layout"]["0"]
        scene = env.unwrapped
        if int(scene.elapsed_steps[0]) or record["request"] != args.point:
            raise RuntimeError("Expected a fresh reset of the named layout")
        frame = DisplayCamera(scene).save(args.output)
        sheet = evidence_directory(args.family) / "operator_points.csv"
        frame.update(uid=uid, case=args.case, seed=args.seed, constructor=config,
                     options=options, record=record, actions=0,
                     sheet_sha256=hashlib.sha256(sheet.read_bytes()).hexdigest())
        args.output.with_suffix(".json").write_text(
            json.dumps(frame, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
