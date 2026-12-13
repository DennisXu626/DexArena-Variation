"""Read the stage rectangles from native resets. No action replay or motion judgement."""
from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
from importlib import metadata
import json
from pathlib import Path
import platform
import subprocess

import gymnasium as gym
import numpy as np

from .display_camera import DisplayCamera
from .position_profiles import register
from .position_profiles.pipette_campaign import POINT, STAGES, reset_readback
from .position_profiles.pipette_candidate import BOUNDS, HISTORY, current


def stamp(path):
    return sha256(path.read_bytes()).hexdigest()


def point(label):
    if label == "anchor":
        return POINT
    if label == "outer":
        return dict(POINT, stand_xy_m=[-.27, .12], cup_xy_m=[-.18, -.35], rack_xy_m=[-.22, .54],
                    tube_hole=8, stand_yaw_deg=105., rack_yaw_deg=-15.,
                    pipette_tip_offset_xy_m=[.002, -.001], pipette_tilt_xy_deg=[-.5, .3])
    raise ValueError(label)


def reset(env, seed, request=None):
    kwargs = {} if request is None else {"options":{"profile_layout":{"0":request}}}
    _, info = env.reset(seed=seed, **kwargs)
    record = info["profile_layout"]["0"]
    actual = record["layout"]
    observed = reset_readback(env.unwrapped, actual)
    if (not observed["passed"] or env.unwrapped.device.type != "cpu" or info["elapsed_steps"].item()
            or record["profile"] != "rectangular"):
        raise ValueError("Native pose or simulation mismatch")
    if request is not None:
        for key, value in request.items():
            np.testing.assert_allclose(actual[key], value, atol=1e-9, rtol=0)
    return dict(request=request, seed=seed, profile=record, measured=observed)


def audit(env):
    first = reset(env, None)
    trial = reset(env, 717)
    following = reset(env, None)
    repeat = reset(env, 717)
    if (trial["profile"]["mode"] != "random" or trial["profile"]["layout"] != repeat["profile"]["layout"]
            or trial["profile"]["layout"] == following["profile"]["layout"]):
        raise ValueError("Seeded random draw mismatch")
    result = dict(default=first, seeded=trial, subsequent=following, repeated=repeat)
    for label in ("anchor", "outer"):
        result[label] = reset(env, 717, point(label))
    for i in range(9):
        result["hole_" + str(i)] = reset(env, 717, dict(POINT, tube_hole=i,
            rack_yaw_deg=-30 + 7.5*i, stand_yaw_deg=60 + 7.5*i))
    bounds = current()["rect_mm"]
    for side, index in (("low", 0), ("high", 2)):
        poses = {role + "_xy_m":[v/1000 for v in box[index:index+2]] for role,box in bounds.items()}
        result[side] = reset(env, 717, dict(POINT, **poses))
    invalid = [dict(tube_hole=9), dict(tube_hole=True), dict(stand_yaw_deg=120.01), dict(rack_yaw_deg=-30.01),
               dict(pipette_tip_offset_xy_m=[.005,0]), dict(pipette_tilt_xy_deg=[0.,5.]),
               dict(stand_uv=[0,0]), dict(stand_xy_m=[-.20,-.17])]
    for role, box in bounds.items():
        for i, edge in enumerate(box):
            xy = list(POINT[role + "_xy_m"])
            xy[i % 2] = (edge + (-1 if i < 2 else 1))/1000
            invalid.append({role + "_xy_m":xy})
    refused = []
    for values in invalid:
        try:
            reset(env, 717, dict(POINT, **values))
        except ValueError as exc:
            if "Native pose or simulation" in str(exc):
                raise
            refused.append(dict(override=values, reason=str(exc)))
        else:
            raise ValueError(f"Invalid layout accepted {values}")
    result["after_rejections"] = reset(env, 717, POINT)
    return dict(accepted=result, refused=refused)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--frame", action="store_true")
    parser.add_argument("--renderer", choices=["sapien_cpu","sapien_cuda"], default="sapien_cpu")
    args = parser.parse_args()
    dest = args.out
    dest.mkdir(parents=True, exist_ok=True)
    config = dict(num_envs=1, sim_backend="physx_cpu", render_backend=args.renderer if args.frame else "none",
                  obs_mode="state", control_mode="pd_joint_pos", reconfiguration_freq=0, display_views=args.frame)
    data = dict(version=subprocess.check_output(["git","rev-parse","HEAD"], text=True).strip(),
                platform=platform.platform(), python=platform.python_version(),
                dependencies={key:metadata.version(key) for key in ("sapien","mani_skill","gymnasium","torch","numpy")},
                script_sha256=stamp(Path(__file__)), bounds_sha256=stamp(BOUNDS), history_sha256=stamp(HISTORY),
                current=current(), make_kwargs=config, reset_only=True, stages={})
    for stage in (("Long",) if args.frame else STAGES):
        uid = register("pipette","rectangular",stage)
        with closing(gym.make(uid, **config)) as env:
            if args.frame:
                records = {}
                for label in ("anchor","outer"):
                    sample = reset(env, 717, point(label))
                    frame = DisplayCamera(env.unwrapped).save(dest / (label + ".png"), "still", 0)
                    records[label] = dict(sample, main_camera=frame)
                row = dict(accepted=records)
            else:
                row = audit(env)
            data["stages"][stage] = dict(uid=uid, **row)
            print(stage, len(row["accepted"]), len(row.get("refused", [])), flush=True)
    output = dest / ("frames.json" if args.frame else "resets.json")
    output.write_bytes((json.dumps(data, indent=2, allow_nan=False) + "\n").encode())


if __name__ == "__main__":
    main()
