# Office Desk position-profile verification

OpenLaptop, TypeKeys and ClickMouse share the laptop, keyboard and mouse. Each stage moves its active device independently of its neighbours. The lid, keys, guidance marker and buttons travel with their owning devices.

The measured runtime was [`0170231ade82`](https://github.com/DennisXu626/DexArena-Variation/commit/0170231ade827b5b984be525f4041ac1a18e89c5). Its tree was `909670b2a345747cab185dabbd7edde53d5d457b` with main `00cc8e0469207afa03e49981fa65aa5cb2d144fe` integrated. [`43734d71bf8b`](https://github.com/DennisXu626/DexArena-Variation/commit/43734d71bf8b0703420b5756aa5760900780fa2a) adds the native reference sampler and final PNG renderer. The [point-ledger revision](https://github.com/DennisXu626/DexArena-Variation/commit/b9eda4aca759e43cbca92ffb80ea5463bb89618b) records the constructor and thresholds on every row. It was rerun with the same Gym requests. [Final point run](point-command.json) The final publication head is pinned in the PR body. [CPU commands and SDK](cpu-commands.json) · [CUDA commands and SDK](gpu-commands.json) · [Final figure commands](figure-commands.json) · [Robot and task assets](assets.json)

## Reset range and independent boundaries

The original request grid returned **288 accepted, 0 expected refusals and 0 mismatches out of 288**. The expanded grid returned **529 accepted, 7 expected refusals and 0 mismatches out of 536**. A request can appear again under a separately labelled control. Each accepted row gives the true Gym ID, seed, row, reset arguments, world poses, measured XY and yaw, maximum errors and closest projected pair. Refused rows preserve the request and the actual reason. [Point ledger](points.csv) · [Named joint requests](../joint_requests.json) · [Constructor and group geometry](geometry.json)

| Request group | Expected acceptance observed | Expected refusal observed | Mismatch |
| --- | ---: | ---: | ---: |
| Random reset and same-seed replay | 18 | 0 | 0 |
| Original combined XY/yaw boundary | 162 | 0 | 0 |
| Interpolation sample | 54 | 0 | 0 |
| Outer split sample | 54 | 0 | 0 |
| Independent XY, other inputs fixed | 162 | 0 | 0 |
| Independent yaw at fixed XY | 54 | 0 | 0 |
| Named operator start, machine reset | 22 | 0 | 0 |
| Joint or cross-stage request | 3 | 7 | 0 |

The individual figures hold the other variables fixed and show the real table, a local view at equal scale, nominal group outlines, the prior public reference and numbered samples. XY readback tolerance is 0.03 mm. Angular readback tolerance is 0.002°. The gap is the smallest signed separating-axis projection or table margin for the displayed group outlines, in metres. The nominal collision projections move with the measured roots. The Office projection includes the mesh-derived lid sweep. It measures a two-dimensional envelope. [Independent PNGs](figures.md) · [Printable figures](boundaries.pdf) · [Prior workspace resets](native-reference.json) · [Joint and individual reset cases](points.csv)

### Joint requests by stage

| Fixture | Receiving stage or independent entry | Mode | Outcome |
| --- | --- | --- | --- |
| regular neighbours positive | OpenLaptop | wide | expected acceptance |
| regular neighbours negative | OpenLaptop | wide | expected acceptance |
| zero at 180 mm | OpenLaptop | wide | expected rejection |
| changed outer neighbour | OpenLaptop | wide | expected rejection |
| core at zero yaw | OpenLaptop | rectangular | expected acceptance |
| outer beyond rectangle | OpenLaptop | rectangular | expected rejection |
| laptop outer strip on this stage | TypeKeys | wide | expected rejection |
| laptop outer strip on this stage | TypeKeys | rectangular | expected rejection |
| laptop outer strip on this stage | ClickMouse | wide | expected rejection |
| laptop outer strip on this stage | ClickMouse | rectangular | expected rejection |

## Targeted controls

The paired check now moves the laptop for OpenLaptop, the keyboard for TypeKeys and the mouse for ClickMouse. The close-neighbour fixtures at active keyboard or mouse yaw −15° and +15° reproduce passive laptop openings of 85.2° and 99.7°. With the matched zero-angle fixture the lid opens to 90°. The 12/12 comparisons include the device roots and native hinge, and the four signed fixtures are named in the operator sheet. [Previous hinge readings](before-neighbours.json) · [New hinge readings](neighbours.json)

The R2 run used keyboard 13106, seed 717, zero robot noise, two CUDA scenes and guidance. Starting from near/original in both rows, it moved row 1 to far with device variant_1 and independent keycaps variant_2. It then moved row 0 with the same schemes. The native reverse uses the original keyboard centre (−289, 0) mm. The profile reverse uses the legal workspace centre (−150, 566) mm. The forward direction uses the same near and far coordinates. Each record includes target-link and marker poses, forced live controller targets at callback entry and exit, actual material verification and four original camera frames per row. The previously reported held-marker displacement was 20 mm on each XY axis and 72 changed human-camera pixels. The earlier Server 3 frames and source identities remain available for comparison. [Native](r2/original.json) · [Wide](r2/wide.json) · [Rectangular](r2/rectangular.json) · [Archived held-frame comparison](prior-r2-frames.json)

At X = 180 mm the two frozen actions were repeated at Y = −246, −218.25, −190.5, −162.75 and −135 mm, seed 17. At +30° the first three positions completed the opening hold (3/5). At −30° only −190.5 mm completed it (1/5). The original boundary votes were 5/5 at each signed heading under their own protocol. Keep the six unsuccessful frozen-action rows for operator review. [All ten action traces](outer-grid.json)

## Sampling and isolation

Partially fixed requests formerly repeated the same poses across three unseeded resets. The revised tests check retained fields, free variation, stream advancement, full-state replay and rejected-request rollback in 7/7 case groups. The extra groups exercise the applicable discrete cell, donor or heading selectors. The CLI receipts include three successive partially pinned resets and three full-point replays. [Before](before-sampling.json) · [After](sampling.json) · [Named fixed resets](fixed.json)

Two-scene PhysX CUDA reset checks passed in 12/12 directions. They record the moved task actor, requested world XY, full reset reference, quaternion or yaw error, readback and both held-row hash maps. The largest selected XY error was 0.140 µm. Injecting a 10 mm error in the selected readback was rejected in 12/12 controls. The previous digest-only check admitted the wrong-pose control. Each direction also exercised three partially pinned draws with the other row's stream held. [Old checker control](before-pose-control.json) · [New paired measurements](paired.json)

## Native actions and physical transfer

| Replay and raw receipt | Stage order | First native success steps | Met requirements |
| --- | --- | --- | --- |
| [wide / representative](wide-representative.json) | OpenLaptop, TypeKeys, ClickMouse | 102, 439, 47 | 3/3 |
| [wide / outer-plus](wide-outer-plus.json) | OpenLaptop | 296 | 1/1 |
| [wide / outer-minus](wide-outer-minus.json) | OpenLaptop | 297 | 1/1 |
| [rectangular / representative](rectangular-representative.json) | OpenLaptop, TypeKeys, ClickMouse | 102, 439, 47 | 3/3 |

The R2 records contain original-size base, external, wrist and human PNGs. Frame names are SHA-256 hashes of the decoded RGB bytes. The legacy manifest also indexes the encoded PNGs. The source hash recorded by archived job 163134 differs from the archived checker copy. The revised runs use the checked-in profile R2 script. [Source comparison](prior-r2-source-identity.json) [Full-state restore](restore.json) · [Summary and additional reproduction commands](summary.json)

## Reproduction and later operator coverage

```bash
python -m tools.variation.position_profiles office wide overview --seed 17 --headless
python -m tools.variation.position_profiles.verify_boundaries office review-output
python -m tools.variation.position_profiles.measure_reference office review-output/native-reference.json
python -m tools.variation.position_profiles.plot_boundaries review-output
python -m tools.variation.position_profiles.verify office --paired --output review-output/paired.json
python -m tools.variation.position_profiles.replay office rectangular
```

Use the matching indexed SAPIEN build for the two-scene runs. Each recorded local command lists its exit code and wall time. The plot command in the initial CPU run produced a preliminary composite. The final figure receipt identifies the renderer of the published PDF and individual PNGs.

Compare keyboard visibility and whether the marker reaches each key after moving the keyboard. At the four close-neighbour fixtures record lid occlusion and approach side. On the outer strip start at the witnessed midpoint, then cover the six unresolved frozen-action positions and both headings. Software matched the operator and mirror starts in 6/6 stage/profile pairs. There are 12 named hardware worklist rows and 22 applicable profile cases. Human trials completed on this revision: 0. Dennis or the designated reviewer retains engineering sign-off. [Operator points](../operator_points.csv) · [Software-only launch receipts](operator-dry-runs.json) · [Object selection and operator method](../../../../../tools/variation/position_profiles/README.md)

The earlier machine report, native showcase, platform-specific action archives and original votes retain their previous scope. [Archived machine report](../machine.json) · [Earlier native evidence](../../../evidence/office_workspace/boundary-review/REPLAY.md) · [Original boundary and updated asset index](../../../evidence/office_workspace/boundary-review/review-manifest.json)
