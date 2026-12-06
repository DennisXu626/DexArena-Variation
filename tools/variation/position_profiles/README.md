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

## Resume a physical stage

Capture the profile checkpoint at the donor that produced the physical state. The payload contains the native state dictionary, the original reset record and the next draw counter for each selected row. It can be serialized with `torch.save` and read with `torch.load(..., weights_only=True)`.

```python
saved = donor.unwrapped.get_profile_checkpoint()
resume.reset(options={"reset_to_env_states": saved})
obs, reward, terminated, truncated, info = resume.step(next_action)
transfer = resume.unwrapped.transfer_to(receiver)
```

The last call requires native success on the fresh step, a compatible current physical pose and a freshly reset single-scene CPU receiver. A raw `get_state_dict()` remains a valid physical restore. It carries no original position record for a later transfer. The checkpoint checksum detects mismatched layouts, sampling streams and physical channels before a write. Use the same family, profile and stage. The checksum binds data supplied by the application and provides no signer identity.

The flat form returned by `get_state()` includes stage fields such as the Office spawn coordinates, Pipette latches and Nut alignment counters. The profiled decoder restores these alongside the bodies. Historical physical-only vectors carry only the physical channels they contain.

For a batched restore, both `env_states` and optional `obs` are in the exact order of the requested indices. For example, `get_profile_checkpoint([2, 0])` returns row 2 followed by row 0. Pass the same order in `options["env_idx"]` to resume those scenes and their sampling streams. Use the profile record in `info["profile_layout"]` to identify the selected rows. A raw write invalidates their profile records. For Pipette the public transfer remeasures parking, stillness, release and the two tube guides at the current frame. Whole-action guide coverage is recorded by the replay command.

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

## Object scope and verification

1. Open the native short task. Record its start, intended contact, release condition and next stage's receiving state. List every co-present free object, fixture, support, passive device and target marker. Assign each a world or fixture frame. Record which poses can be chosen independently, which follow a parent and which serve as obstacles. Inspect the scene through `overview` and confirm the roles again at the actual short-task reset.
2. For each independent XY or yaw variable, hold the others at a published point. Measure the old reference, centre, corners, edge midpoints and angle limits. Check the real collision footprint, moving parts and the smallest projected clearance. Then try coupled extremes, a nearby acceptable control, a known out-of-domain request and points in the interpolation and outer test ranges. Report accepted requests, expected refusals and mismatches separately. A rejection has no measured post-reset pose for the requested scene.
3. Use `profile_layout` to pin only the variables under inspection. An unseeded partial reset advances the chosen row when it consumes random choices. A complete point stays fixed. To replay the robot posture as well as the objects in one scene, use the receipt's full `coordinates` and `native_reset_seed`. Verify that a rejected transaction preserves the previous row, stream and state.
4. Compare the requested position with the actor after an ordinary reset. In a two-scene CUDA run, move the active device or assembly frame in each selection direction. Compare the selected pose with the world-coordinate request and an independent full reset. Check the held row's physical channels, elapsed time, controller targets, marker and cameras. Apply a wrong-position control to the same comparison. An articulated target also needs a link or joint readback.
5. Test the complete native action at the reference and at named difficult points. Record seed, first contact, first native success, terminal success and any additional physical constraint. Where stages exchange objects, transfer from a successful control step into a fresh receiver, check each transferred channel and record any receiver refusal separately. Keep reachability residuals, rejected requests, artificial predicate probes and completed action sequences identifiable in the evidence.
6. Package the bounds, independent figures, point ledger, construction and reset calls, source versions, backend, SDK and raw receipts. The per-family verification directory identifies the measured code and the archived controls. The PR body pins the published review head. Dennis or the designated reviewer decides engineering acceptance.

## Human review after engineering sign-off

Use the published operator sheet to choose the stage, hand, seed and profile. First perform the native action at the centre. Then try the named far edge, largest evidenced rotation, close neighbour combination and receiving pose, followed by several free draws. Track which object moves with its fixture and the clearance along the approach, manipulation and release. Try both profiles where the row lists both. Moving to the next stage requires recording its receiving result as well as the donor's native success.

Record task ID, profile, point and actual reset coordinates, approach side, grip, first difficult step, native result and any physical condition such as tube guidance. A software dry run verifies the launch and starting scene. A human trial requires an operator's action and feedback. The current family worklists reserve those fields for the later session.

[Position workflow (#39)](https://github.com/DennisXu626/DexArena-Variation/pull/39) · [Delivery template (#51)](https://github.com/DennisXu626/DexArena-Variation/pull/51) · [Cabinet and Pouring reference (#57)](https://github.com/DennisXu626/DexArena-Variation/pull/57)

[Review method, object scope and later human checks](../../../docs/variation/position_profiles/REVIEW_METHOD.md)
