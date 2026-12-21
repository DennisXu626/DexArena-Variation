"""Reproduce the settled SeatNut handoff, including near-limit measured yaw."""
import argparse
from contextlib import closing
import json
from pathlib import Path

import gymnasium as gym
from scipy.spatial.transform import Rotation

from . import register
from .geometry import UnavailableLayout
from .nut_bolt import seat_nut_replay
from tasks.nut_bolt.workspace import _shared_receiving_catalog


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    uid = register("nut_bolt", "rectangular", "SeatNut")
    kw = dict(num_envs=1, sim_backend="physx_cpu", render_backend="none", obs_mode="state",
              control_mode="pd_joint_pos", reconfiguration_freq=0)
    layouts = _shared_receiving_catalog()["SeatNut"]["layouts"]
    result = dict(uid=uid, constructor=kw, seed=717, donor_count=len(layouts), checks=[], rejected=[])
    with closing(gym.make(uid, **kw)) as env:
        def reset(request):
            return env.reset(seed=717, options={"profile_layout": {"0": request}})[1]["profile_layout"]["0"]

        samples = [dict(donor_index=i) for i, row in enumerate(layouts)
                   if abs(row["free_nut_yaw_deg"]) > 30]
        samples += [dict(donor_index=66, nut_yaw_deg=yaw) for yaw in (-30., 30.)]
        for sample in samples:
            point = dict(axis_uv=[.5, .5], nut_xy_m=[-.04, -.735], **sample)
            first = reset(point)
            seed, options = seat_nut_replay(first)
            again = env.reset(seed=seed, options=options)[1]["profile_layout"]["0"]
            quat = first["poses_xyz_wxyz"]["nut"][3:]
            yaw = float(Rotation.from_quat(quat[1:] + quat[:1]).as_euler("xyz", degrees=True)[2])
            matches = (first["layout"] == again["layout"] and
                       first["poses_xyz_wxyz"] == again["poses_xyz_wxyz"])
            result["checks"].append(dict(request=point, measured_deg=yaw, replay=options,
                                         first=first, second=again, passed=matches))
            if sample == {"donor_index": 66}:
                for invalid in (yaw, -30.001, 30.001):
                    try:
                        reset(dict(point, nut_yaw_deg=invalid))
                    except UnavailableLayout as exc:
                        if "nut_yaw_deg" not in str(exc):
                            raise
                        result["rejected"].append([invalid, str(exc)])
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
    return int(len(result["rejected"]) != 3 or not all(r["passed"] for r in result["checks"]))


if __name__ == "__main__":
    raise SystemExit(main())
