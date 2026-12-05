# Opt-in position profiles

Run from the DexArena-Variation checkout for the family under review. Use the original PR's task assets, Python environment and Sharpa agents. Run `python -m tools.variation.position_profiles --help` to list the families available in this checkout. Substitute a listed family and its native short stage in the commands below.

```bash
python -m tools.variation.position_profiles "$family" wide overview --seed 17
python -m tools.variation.position_profiles "$family" rectangular "$stage" --case center --headless
python -m tools.variation.position_profiles "$family" wide "$stage" --headless --count 3
python -m tools.variation.position_profiles.replay "$family" rectangular
python -m tools.variation.position_profiles.verify "$family"
python -m tools.variation.position_profiles.verify "$family" --paired
```

`wide` exercises a larger or condition-dependent workspace. `rectangular` uses independent local coordinates inside each object's centre rectangle for interpolation and extrapolation. Geometry and documented neighbour constraints apply to actual combinations. The desktop overview displays simultaneous roles and the native robot. Press Space to sample again. Each family's range diagram, rendered overview, object definitions, action archive, hardware worklist and machine receipts live in `docs/variation/position_profiles/<family>/`.

## Experiments and replay

```python
import gymnasium as gym
from contextlib import closing
from tools.variation.position_profiles import register

uid = register(family, "rectangular", stage)
with closing(gym.make(uid, sim_backend="physx_cpu", reconfiguration_freq=0)) as env:
    _, info = env.reset(seed=17)
    trial = info["profile_layout"]["0"]
    point = dict(trial["coordinates"])
    _, replay = env.reset(seed=trial["native_reset_seed"], options={"profile_layout": {"0": point}})
    assert trial["poses_xyz_wxyz"] == replay["profile_layout"]["0"]["poses_xyz_wxyz"]
```

For a rectangular experiment, set `role_uv` to `[u, v]` in `[0, 1]` or set `role_xy_m` in metres. Use one representation per role. For example, train with `u` in `[0.2, 0.8]`, then hold out `(0.85, 1]` for the same role. Specify the other roles and angles to control them across conditions. The default table frame uses world X followed by Y. The furniture native-cell rail uses panel-local XY. Headings with `_yaw_deg` are signed degrees in the documented family frame.

The receipt includes the layout stream seed, draw index, input request, resolved coordinates and bounds, physical layout, actual actor poses and sampling attempts. A seeded full reset initializes the row streams. Subsequent unseeded resets advance the selected rows. For a single scene, use the receipt's `native_reset_seed` and full `coordinates` to reproduce a later draw's robot start, device joints and object poses. A fixed request retains its inputs and reports a geometry rejection with its seed, row and request. Count rejected requests in each split. Random proposals may retry. Per-PR records include single-proposal counts as well as accepted Gym resets.

Explicit registration creates a separate Gym ID. Native IDs, public presets, default robots and episode horizons are selected by the original task registration. `--paired` requires the indexed SAPIEN build from the family PR. Nut & Bolt also requires its native lock and visibility patches. Desktop review, action replay and physical stage transfer use one CPU scene. The bundled action command opens fresh public Gym environments and sends absolute joint targets. It prints first native success and terminal success for each measured stage.

## Operator and mirror

Set `teleop_root` to a SoftHandGrasping checkout containing the MANUS operator and VR mirror. Choose one case from the family operator sheet. In the hardware session, the two processes use identical family, profile, stage, seed and case. The operator trials use the registered arm side. A fixed case repeats when returning to place. Omitting `--case` and `--point` enables successive random layouts. A machine-only wiring check can append `--dry-run` to either command.

```bash
python -m tools.variation.position_profiles.operator "$family" rectangular "$stage" \
  --case center --teleop-root "$teleop_root" --mirror -- \
  --wrist-pose-source controller --listen-port 31878 --ctrl-port 31876
python -m tools.variation.position_profiles.operator "$family" rectangular "$stage" \
  --case center --teleop-root "$teleop_root" -- \
  --sharpa-source sdk --sharpa-sdk-address tcp://127.0.0.1:6668 \
  --wrist-control --wrist-pose-source controller --wrist-port 31876 \
  --vr-project --vr-project-port 31878 --vr-project-qpos --reset-on-place
```

`operator_points.csv` contains the stage, hand, seed, complete request, intended action, observation prompt and empty human result fields. Record the first difficulty, the grip actually used and native task success. Compare the nominal case, corners, difficult neighbour combinations and receiving positions, then try several random resets. The machine report identifies which layouts also have full robot-driven action evidence.
