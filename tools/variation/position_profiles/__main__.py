"""Inspect an opt-in position profile on the rendered table or print actual reset receipts."""
import argparse
import json
from contextlib import closing

import gymnasium as gym

from . import PROFILES, families, register
from .review import select_point


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=families())
    parser.add_argument("profile", choices=PROFILES)
    parser.add_argument("stage", help="Native short stage name, Long or overview")
    parser.add_argument("--backend", choices=("physx_cpu", "physx_cuda"), default="physx_cpu")
    parser.add_argument("--case", help="Named point from the family operator sheet")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--point", type=json.loads, help="Single-row JSON with *_uv or *_xy_m and yaw angles")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--count", type=int, help="Stop after this many layouts (headless default: one)")
    args = parser.parse_args()
    select_point(args, parser)
    if args.count is not None and args.count < 1:
        parser.error("--count must be positive")
    uid = register(args.family, args.profile, args.stage)
    options = {} if args.point is None else {"profile_layout": {"0": args.point}}
    with closing(gym.make(uid, sim_backend=args.backend, reconfiguration_freq=0,
                          render_backend="none" if args.headless else "sapien_cuda",
                          render_mode="human" if not args.headless else "rgb_array")) as env:
        fixed = False
        def reset(seed=None):
            nonlocal fixed
            _, info = env.reset(seed=args.seed if fixed else seed, options=options)
            record = info["profile_layout"]["0"]
            fixed = record["mode"] == "fixed"
            print(json.dumps(record, sort_keys=True), flush=True)
        reset(args.seed)
        if args.headless:
            for _ in range((args.count or 1) - 1):
                reset()
        else:
            from mani_skill.utils import sapien_utils
            import time

            viewer = env.render()
            viewer.set_camera_pose(sapien_utils.look_at([1.25, -.25, 1.8], [-.16, .10, .10]).sp)
            shown = 1
            while not viewer.closed and (args.count is None or shown < args.count):
                viewer.render()
                if not viewer.closed and viewer.window.key_press("space"):
                    reset()
                    shown += 1
                time.sleep(.02)


if __name__ == "__main__":
    main()
