# Nut & Bolt position-profile verification

The left hand picks and releases the free bolt upright. The right hand seats the loose nut and turns the engaged assembly. The loose spawn positions and receiving axis have separate domains. A recorded donor supplies the receiving orientation and velocities.

The measured runtime was [`8eaba3e580de`](https://github.com/DennisXu626/DexArena-Variation/commit/8eaba3e580def147d870f6771a9343b157a70465). Its tree was `210b664f19ec70f13b75e4871b1b80f5a47a901b` with main `00cc8e0469207afa03e49981fa65aa5cb2d144fe` integrated. [`a32ef5b90dbe`](https://github.com/DennisXu626/DexArena-Variation/commit/a32ef5b90dbed754020fe1819f5cd391e6ac688e) adds the native reference sampler and final PNG renderer. The [point-ledger revision](https://github.com/DennisXu626/DexArena-Variation/commit/7fd03c39f70997bca33794e1d554a187fc85b3e5) records the constructor and thresholds on every row. It was rerun with the same Gym requests. [Final point run](point-command.json) The final publication head is pinned in the PR body. [CPU commands and SDK](cpu-commands.json) · [CUDA commands and SDK](gpu-commands.json) · [Final figure commands](figure-commands.json) · [Robot and task assets](assets.json)

## Reset range and independent boundaries

The original request grid returned **158 accepted, 10 expected refusals and 0 mismatches out of 168**. The expanded grid returned **272 accepted, 22 expected refusals and 0 mismatches out of 294**. A request can appear again under a separately labelled control. Each accepted row gives the true Gym ID, seed, row, reset arguments, world poses, measured XY and yaw, maximum errors and closest projected pair. Refused rows preserve the request and the actual reason. [Point ledger](points.csv) · [Named joint requests](../joint_requests.json) · [Constructor and group geometry](geometry.json)

| Request group | Expected acceptance observed | Expected refusal observed | Mismatch |
| --- | ---: | ---: | ---: |
| Random reset and same-seed replay | 18 | 0 | 0 |
| Original combined XY/yaw boundary | 82 | 8 | 0 |
| Interpolation sample | 30 | 0 | 0 |
| Outer split sample | 28 | 2 | 0 |
| Independent XY, other inputs fixed | 82 | 8 | 0 |
| Independent yaw at fixed XY | 12 | 0 | 0 |
| Named operator start, machine reset | 12 | 0 | 0 |
| Joint or cross-stage request | 8 | 4 | 0 |

| Stage | Profile | Original sample | Request | Observed reason |
| --- | --- | --- | --- | --- |
| SeatNut | wide | boundary B1 | axis [0, 0] | Bolt head extends outside the receiving disc |
| SeatNut | wide | boundary B2 | axis [0, 1] | Bolt head extends outside the receiving disc |
| SeatNut | wide | boundary B3 | axis [1, 0] | Bolt head extends outside the receiving disc |
| SeatNut | wide | boundary B4 | axis [1, 1] | Bolt head extends outside the receiving disc |
| SeatNut | wide | extrapolation 3 | axis [1.0, 0.65] | Bolt head extends outside the receiving disc |
| TurnNut | wide | boundary B1 | axis [0, 0] | Bolt head extends outside the receiving disc |
| TurnNut | wide | boundary B2 | axis [0, 1] | Bolt head extends outside the receiving disc |
| TurnNut | wide | boundary B3 | axis [1, 0] | Bolt head extends outside the receiving disc |
| TurnNut | wide | boundary B4 | axis [1, 1] | Bolt head extends outside the receiving disc |
| TurnNut | wide | extrapolation 3 | axis [1.0, 0.65] | Bolt head extends outside the receiving disc |

The individual figures hold the other variables fixed and show the real table, a local view at equal scale, nominal group outlines, the prior public reference and numbered samples. XY readback tolerance is 0.03 mm. Angular readback tolerance is 0.002°. The gap is the smallest signed separating-axis projection or table margin for the displayed group outlines, in metres. The nominal collision projections move with the measured roots. The Office projection includes the mesh-derived lid sweep. It measures a two-dimensional envelope. [Independent PNGs](figures.md) · [Printable figures](boundaries.pdf) · [Prior workspace resets](native-reference.json) · [Artificial predicate fixtures, separate CSV](predicate-fixtures.csv)

### Joint requests by stage

| Fixture | Receiving stage or independent entry | Mode | Outcome |
| --- | --- | --- | --- |
| axis rim | SeatNut | wide | expected acceptance |
| bounding-box corner | SeatNut | wide | expected rejection |
| outer split versus receiving disc | SeatNut | wide | expected rejection |
| axis rim | SeatNut | rectangular | expected acceptance |
| bounding-box corner | SeatNut | rectangular | expected acceptance |
| outer split versus receiving disc | SeatNut | rectangular | expected acceptance |
| axis rim | TurnNut | wide | expected acceptance |
| bounding-box corner | TurnNut | wide | expected rejection |
| outer split versus receiving disc | TurnNut | wide | expected rejection |
| axis rim | TurnNut | rectangular | expected acceptance |
| bounding-box corner | TurnNut | rectangular | expected acceptance |
| outer split versus receiving disc | TurnNut | rectangular | expected acceptance |

## Targeted controls

The original rectangular entry narrowed the placement marker and lock predicate. PickBolt now uses its native target and lock. For the released upright bolt at world XY (−55, 0) mm the original, wide and rectangular entries each lock and reach native success on step 3. Wide accepts the subsequent transfer. Rectangular declines the measured axis. The centred control transfers and the outside-native control remains unsuccessful. [Before](before-placement.json) · [After](placement.json)

SeatNut previously advanced its exit streak during restoration and same-frame evaluation. In the seed-717 boundary comparison the old save, load, reread and next-step counts were 2, 3, 4 and 5, versus 2 then 3 on the direct path. After repair they are 1, 1, 1 and 2. Additional saves at steps 553 and 554 cover the two steps approaching engagement. The latter restores a hold count of 2 and reaches 3 and native success on the next real step. The direct and restored counts agree in 9/9 mode/frame comparisons. Historical 19-, 20-, 22- and 24-field snapshots can be read. Both indexed CUDA restore directions preserve the held row. [Old counter trace](before-counters.json) · [CPU reads and legacy-width checks](restore.json) · [CUDA row restores](indexed-restore.json)

The nine single-scene restores reproduce the physical channels. Strict serialized full-state matches are 0/9. The changed fields in the revised receipts are last-evaluation timestamps rebased to the fresh episode clock. The independent SeatNut boundary action first reaches success on step 555 using a preliminary sweep to bring the nut closer from about (160.94, −425.32) mm. [Restore field arrays](restore.json) · [Wide boundary action](wide-recorded-boundary.json) · [Rectangular boundary action](rectangular-recorded-boundary.json)

## Sampling and isolation

Partially fixed requests formerly repeated the same poses across three unseeded resets. The revised tests check retained fields, free variation, stream advancement, full-state replay and rejected-request rollback in 10/10 case groups. The extra groups exercise the applicable discrete cell, donor or heading selectors. The CLI receipts include three successive partially pinned resets and three full-point replays. [Before](before-sampling.json) · [After](sampling.json) · [Named fixed resets](fixed.json)

Two-scene PhysX CUDA reset checks passed in 12/12 directions. They record the moved task actor, requested world XY, full reset reference, quaternion or yaw error, readback and both held-row hash maps. The largest selected XY error was 0.103 µm. Injecting a 10 mm error in the selected readback was rejected in 12/12 controls. The previous digest-only check admitted the wrong-pose control. Each direction also exercised three partially pinned draws with the other row's stream held. [Old checker control](before-pose-control.json) · [New paired measurements](paired.json)

## Native actions and physical transfer

| Replay and raw receipt | Stage order | First native success steps | Met requirements |
| --- | --- | --- | --- |
| [wide / representative](wide-representative.json) | PickBolt, SeatNut, TurnNut | 133, 129, 161 | 3/3 |
| [wide / recorded-boundary](wide-recorded-boundary.json) | SeatNut | 555 | 1/1 |
| [rectangular / representative](rectangular-representative.json) | PickBolt, SeatNut, TurnNut | 133, 129, 161 | 3/3 |
| [rectangular / recorded-boundary](rectangular-recorded-boundary.json) | SeatNut | 555 | 1/1 |

Each restore record supplies the saved and reloaded task tensor so the known fresh-clock fields can be distinguished from physical and debounce-state changes. [Full-state restore](restore.json) · [Summary and additional reproduction commands](summary.json)

## Reproduction and later operator coverage

```bash
python -m tools.variation.position_profiles nut_bolt wide overview --seed 17 --headless
python -m tools.variation.position_profiles.verify_boundaries nut_bolt review-output
python -m tools.variation.position_profiles.measure_reference nut_bolt review-output/native-reference.json
python -m tools.variation.position_profiles.plot_boundaries review-output
python -m tools.variation.position_profiles.verify nut_bolt --paired --output review-output/paired.json
python -m tools.variation.position_profiles.replay nut_bolt rectangular
```

Use the matching indexed SAPIEN build for the two-scene runs. Each recorded local command lists its exit code and wall time. The plot command in the initial CPU run produced a preliminary composite. The final figure receipt identifies the renderer of the published PDF and individual PNGs.

Try direct pickup at the recorded SeatNut boundary before drawing the nut closer. Record which grip was used and whether the nut needed repositioning. Inspect release at the axis, regrasp during turning and the receiving-domain edge. Software matched the operator and mirror starts in 6/6 stage/profile pairs. There are 7 named hardware worklist rows and 12 applicable profile cases. Human trials completed on this revision: 0. Dennis or the designated reviewer retains engineering sign-off. [Operator points](../operator_points.csv) · [Software-only launch receipts](operator-dry-runs.json) · [Object selection and operator method](../../../../../tools/variation/position_profiles/README.md)

The earlier machine report, native showcase, platform-specific action archives and original votes retain their previous scope. [Archived machine report](../machine.json) · [Earlier native evidence](../../../evidence/nut_bolt_workspace/boundary-review/REPLAY.md) · [Original boundary and updated asset index](../../../evidence/nut_bolt_workspace/boundary-review/review-manifest.json)
