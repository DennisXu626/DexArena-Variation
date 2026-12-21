"""Compare original near-neighbour poses with an equal-root new-profile replay."""
import argparse
from contextlib import closing, ExitStack
import json
import math
from pathlib import Path

import gymnasium as gym
import numpy as np

from tools.variation.position_profiles import register, office


def snapshot(base, active):
    neighbours = base._workspace_neighbours
    devices = {k: items[0] for k, items in neighbours.devices.items()}
    devices[active] = getattr(base, active)
    config = neighbours.laptop_cfg
    opening = devices['laptop'].qpos[0, config['hinge_joint_index']].item() - config['qpos_closed']
    return dict(roots={k: a.pose.raw_pose[0].cpu().tolist() for k, a in devices.items()},
                lid_deg=math.degrees(opening))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows = []
    for stage in ('TypeKeys', 'ClickMouse'):
        active = office.ACTIVE[stage]
        bounds = office.DEVICES[active]
        xy = bounds['near_xy_m'][0]
        with ExitStack() as stack:
            def scene(uid, **kw):
                return stack.enter_context(closing(gym.make(uid, sim_backend='physx_cpu', render_backend='none',
                             obs_mode='state', control_mode='pd_joint_pos', reconfiguration_freq=0, **kw)))
            original = scene(office.STAGES[stage], position_workspace=True)
            profiles = {p: scene(register('office', p, stage)) for p in ('wide', 'rectangular')}
            for yaw in (0, -15, 15):
                previous = {active + '_xy_m': xy, active + '_yaw_offset_deg': yaw}
                original.reset(seed=17, options={'workspace_placement': {'0': previous}})
                old = snapshot(original.unwrapped, active)
                fixtures = bounds['neighbours_m_deg']['near' if yaw else 'regular']
                request = {active + '_xy_m': xy, active + '_yaw_deg': yaw}
                for name, (x,y,heading) in fixtures.items():
                    request[name + '_xy_m'] = [x, y]
                    request[name + '_yaw_deg'] = heading
                for profile, env in profiles.items():
                    env.reset(seed=17, options={'profile_layout': {'0': request}})
                    new = snapshot(env.unwrapped, active)
                    max_xy = max(float(np.max(np.abs(np.array(new['roots'][k][:2]) - value[:2])))
                                 for k, value in old['roots'].items())
                    rows.append(dict(stage=stage, profile=profile, seed=17, active_yaw=yaw,
                                     native_request=previous, profile_request=request, original=old, current=new,
                                     max_xy_delta_m=max_xy, hinge_difference_deg=new['lid_deg'] - old['lid_deg']))
                    print(stage, profile, yaw, old['lid_deg'], new['lid_deg'], max_xy, flush=True)
    args.output.write_text(json.dumps(rows, indent=2) + "\n")
    passed = sum(r["max_xy_delta_m"] < 1e-6 and abs(r["hinge_difference_deg"]) < .001 for r in rows)
    print("Native hinge and roots", passed, "/", len(rows))
    return int(passed != len(rows))


if __name__ == "__main__":
    raise SystemExit(main())
