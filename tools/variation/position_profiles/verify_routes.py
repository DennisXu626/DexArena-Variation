"""Screen a small set of real reset poses with the original 11-waypoint path probe."""
import argparse
from contextlib import closing
import json
from pathlib import Path

import gymnasium as gym
import numpy as np
from scipy.spatial.transform import Rotation

from tools.variation.pipette_workspace_motion import capture, screen
from tools.variation.position_profiles import register, pipette


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build = json.loads(Path('docs/variation/evidence/pipette_workspace/BUILD.json').read_text())
    reference = pipette.shared_table()['presets']['reference']
    northwest = pipette.shared_table()['presets']['rack_northwest']
    opposite = dict(stand_xy_m=[-.341,-.313], cup_xy_m=[-.067,.05], rack_xy_m=[-.029,.503], stand_yaw_deg=60)
    inside = dict(stand_xy_m=[-.326,-.300], cup_xy_m=[-.083,.035], rack_xy_m=[-.045,.488], stand_yaw_deg=67.5)
    cases = (('native-reference', reference, 17), ('northwest', northwest, 1917),
             ('opposite-corners', opposite, 17), ('inward', inside, 17))
    rows = []
    for stage, side, vessel, actor in (('AspirateLiquid', 'right', 'cup', 'sample_cup'),
                                      ('DispenseLiquid', 'left', 'rack', 'test_tube')):
        geo = {**build[stage]['geometry'][vessel], 'cell_corner': 0}
        old = {}
        with closing(gym.make(pipette.STAGES[stage], position_workspace='shared_table', sim_backend='physx_cpu',
                              render_backend='none', obs_mode='state', control_mode='pd_joint_pos', reconfiguration_freq=0)) as env:
            for case, point, seed in cases:
                try:
                    _, info = env.reset(seed=seed, options={'workspace_placement': {'0': point}})
                except ValueError as exc:
                    old[case] = dict(accepted=False, reason=str(exc))
                else:
                    old[case] = dict(accepted=True, layout=info['workspace_placement']['0'])
        with closing(gym.make(register('pipette', 'rectangular', stage), sim_backend='physx_cpu',
                              render_backend='none', obs_mode='state', control_mode='pd_joint_pos', reconfiguration_freq=0)) as env:
            for case, point, seed in cases:
                _, info = env.reset(seed=seed, options={'profile_layout': {'0': point}})
                rec = info['profile_layout']['0']
                stand = rec['poses_xyz_wxyz']['pipette_stand']
                target = rec['poses_xyz_wxyz'][actor]
                yaw = Rotation.from_quat([*stand[4:], stand[3]]).as_euler('xyz', degrees=True)[2]
                valid, residual, route, _ = screen(capture(env.unwrapped, side), np.array([stand[:2]]),
                                                  np.array([target[:2]]), yaw, geo, side)
                result = dict(case=case, stage=stage, uid=env.spec.id, profile='rectangular', seed=seed, request=point,
                              original_workspace=old[case],
                              actual_poses=rec['poses_xyz_wxyz'], yaw=float(yaw), accepted=True,
                              route_passed=bool(valid[0]), best_route_index=int(route[0]),
                              max_two_tip_residual_m=float(residual[0]), ik_limit_m=geo['ik_limit'])
                rows.append(result)
                print(stage, case, result['route_passed'], result['max_two_tip_residual_m'], flush=True)
    args.output.write_text(json.dumps(rows, indent=2) + '\n')
    print('Fixed profiles accepted', sum(r['accepted'] for r in rows), '/', len(rows),
          'path probe passed', sum(r['route_passed'] for r in rows), '/', len(rows),
          'original workspace accepted', sum(r['original_workspace']['accepted'] for r in rows), '/', len(rows))
    return int(not all(r["route_passed"] for r in rows))


if __name__ == "__main__":
    raise SystemExit(main())
