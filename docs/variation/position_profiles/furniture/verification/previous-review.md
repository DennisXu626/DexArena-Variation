# Furniture Assembly position-profile verification

The left hand removes and lays the racked panel. The right hand inserts the loose cross-slot rail and fastens the wing screw. The rack carries the upright panel. The flat panel sets the receiving and fastener frames.

The measured runtime was [`94c67611b0b5`](https://github.com/DennisXu626/DexArena-Variation/commit/94c67611b0b596cd2bfb32dac25dd091962ecee3). Its tree was `b0b6e4651e0a2b54dde6881d5694f1937abb0e70` with main `00cc8e0469207afa03e49981fa65aa5cb2d144fe` integrated. [`6c8c6803f4db`](https://github.com/DennisXu626/DexArena-Variation/commit/6c8c6803f4dbc1fc18a499b60ffd3f991c98e27d) adds the native reference sampler and final PNG renderer. The [point-ledger revision](https://github.com/DennisXu626/DexArena-Variation/commit/51d6483f3ca85d1b5dccecea1d05845b6b7ac8f4) records the constructor and thresholds on every row. It was rerun with the same Gym requests. [Final point run](point-command.json) The final publication head is pinned in the PR body. [CPU commands and SDK](cpu-commands.json) · [CUDA commands and SDK](gpu-commands.json) · [Final figure commands](figure-commands.json) · [Robot and task assets](assets.json)

## Reset range and independent boundaries

The original request grid returned **226 accepted, 2 expected refusals and 0 mismatches out of 228**. The expanded grid returned **406 accepted, 8 expected refusals and 0 mismatches out of 414**. A request can appear again under a separately labelled control. Each accepted row gives the true Gym ID, seed, row, reset arguments, world poses, measured XY and yaw, maximum errors and closest projected pair. Refused rows preserve the request and the actual reason. [Point ledger](points.csv) · [Named joint requests](../joint_requests.json) · [Constructor and group geometry](geometry.json)

| Request group | Expected acceptance observed | Expected refusal observed | Mismatch |
| --- | ---: | ---: | ---: |
| Random reset and same-seed replay | 18 | 0 | 0 |
| Original combined XY/yaw boundary | 124 | 2 | 0 |
| Interpolation sample | 42 | 0 | 0 |
| Outer split sample | 42 | 0 | 0 |
| Independent XY, other inputs fixed | 126 | 0 | 0 |
| Independent yaw at fixed XY | 38 | 4 | 0 |
| Named operator start, machine reset | 12 | 0 | 0 |
| Joint or cross-stage request | 4 | 2 | 0 |

| Stage | Profile | Original sample | Request | Observed reason |
| --- | --- | --- | --- | --- |
| LayFlatPanel | wide | boundary B5 | rack [0.5, 0], yaw 30° | rack and receiving zone lack 0 m of projected clearance |
| LayFlatPanel | rectangular | boundary B5 | rack [0.5, 0], yaw 30° | rack and receiving zone lack 0 m of projected clearance |

The individual figures hold the other variables fixed and show the real table, a local view at equal scale, nominal group outlines, the prior public reference and numbered samples. XY readback tolerance is 0.03 mm. Angular readback tolerance is 0.002°. The gap is the smallest signed separating-axis projection or table margin for the displayed group outlines, in metres. The nominal collision projections move with the measured roots. The Office projection includes the mesh-derived lid sweep. It measures a two-dimensional envelope. [Independent PNGs](figures.md) · [Printable figures](boundaries.pdf) · [Prior workspace resets](native-reference.json) · [Artificial predicate fixtures, separate CSV](predicate-fixtures.csv)

### Joint requests by stage

| Fixture | Receiving stage or independent entry | Mode | Outcome |
| --- | --- | --- | --- |
| rack at receiving-zone edge | LayFlatPanel | wide | expected rejection |
| rack at receiving-zone edge | LayFlatPanel | rectangular | expected rejection |
| rack at receiving-zone edge | InsertRail | wide | expected acceptance |
| rack at receiving-zone edge | InsertRail | rectangular | expected acceptance |
| rack at receiving-zone edge | FastenScrew | wide | expected acceptance |
| rack at receiving-zone edge | FastenScrew | rectangular | expected acceptance |

## Targeted controls

The original rectangular entry rejected a flat, released panel at the centre with 10° yaw. In the matched artificial fixture, native, wide and rectangular now reach success on step 5. Wide accepts the subsequent transfer. Rectangular rejects it because the next stage requires a panel heading within ±7°. The 0° control transfers in both profiles. The 35° control does not reach native success in the 16-step observation. [Before](before-placement.json) · [After](placement.json)

The archived robot action previously transferred one real frame early. On the revised action the frame-137 call leaves the settle counter at 4/5. The first native success is step 138 in both profiles. Wide can transfer on that step. Rectangular can first transfer on step 219. The receiver and donor counter are checked on refused calls. Reset and state restoration invalidate the cached successful control step. [Before](before-handoff.json) · [Real handoff attempts](handoff.json)

The independent far InsertRail point is rail XY (−130, −354) mm. In the revised frozen action the rail reaches native success at step 465 in both profiles. The earlier Linux control that grasped and lifted but did not seat the rail remains relevant to hardware review. [Far replay](rectangular-far.json) · [Earlier platform and approach controls](../machine.json)

## Sampling and isolation

Partially fixed requests formerly repeated the same poses across three unseeded resets. The revised tests check retained fields, free variation, stream advancement, full-state replay and rejected-request rollback in 12/12 case groups. The extra groups exercise the applicable discrete cell, donor or heading selectors. The CLI receipts include three successive partially pinned resets and three full-point replays. [Before](before-sampling.json) · [After](sampling.json) · [Named fixed resets](fixed.json)

Two-scene PhysX CUDA reset checks passed in 12/12 directions. They record the moved task actor, requested world XY, full reset reference, quaternion or yaw error, readback and both held-row hash maps. The largest selected XY error was 0.248 µm. Injecting a 10 mm error in the selected readback was rejected in 12/12 controls. The previous digest-only check admitted the wrong-pose control. Each direction also exercised three partially pinned draws with the other row's stream held. [Old checker control](before-pose-control.json) · [New paired measurements](paired.json)

## Native actions and physical transfer

| Replay and raw receipt | Stage order | First native success steps | Met requirements |
| --- | --- | --- | --- |
| [wide / representative](wide-representative.json) | LayFlatPanel, InsertRail, FastenScrew | 138, 464, 196 | 3/3 |
| [wide / far](wide-far.json) | InsertRail | 465 | 1/1 |
| [rectangular / representative](rectangular-representative.json) | LayFlatPanel, InsertRail, FastenScrew | 138, 464, 196 | 3/3 |
| [rectangular / far](rectangular-far.json) | InsertRail | 465 | 1/1 |

The native cross-slot and wing mechanisms are stage specific. Their frames and applicable velocities cross the handoff. The receiver retains its own mechanism, robot and drive. [Full-state restore](restore.json) · [Summary and additional reproduction commands](summary.json)

## Reproduction and later operator coverage

```bash
python -m tools.variation.position_profiles furniture wide overview --seed 17 --headless
python -m tools.variation.position_profiles.verify_boundaries furniture review-output
python -m tools.variation.position_profiles.measure_reference furniture review-output/native-reference.json
python -m tools.variation.position_profiles.plot_boundaries review-output
python -m tools.variation.position_profiles.verify furniture --paired --output review-output/paired.json
python -m tools.variation.position_profiles.replay furniture rectangular
```

Use the matching indexed SAPIEN build for the two-scene runs. Each recorded local command lists its exit code and wall time. The plot command in the initial CPU run produced a preliminary composite. The final figure receipt identifies the renderer of the published PDF and individual PNGs.

Compare rack clearance at panel lift, groove-up release and receivable yaw. At the far insert point, record grasp, lift, final axial push and release separately. Check the right-hand fastening grip at the panel corner. Software matched the operator and mirror starts in 6/6 stage/profile pairs. There are 6 named hardware worklist rows and 12 applicable profile cases. Human trials completed on this revision: 0. Dennis or the designated reviewer retains engineering sign-off. [Operator points](../operator_points.csv) · [Software-only launch receipts](operator-dry-runs.json) · [Object selection and operator method](../../../../../tools/variation/position_profiles/README.md)

The earlier machine report, native showcase, platform-specific action archives and original votes retain their previous scope. [Archived machine report](../machine.json) · [Earlier native evidence](../../../evidence/furniture_workspace/boundary-review/REPLAY.md) · [Original boundary and updated asset index](../../../evidence/furniture_workspace/boundary-review/review-manifest.json)
