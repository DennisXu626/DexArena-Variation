# Pipette Transfer position-profile verification

The right hand aspirates and parks the pipette. The left hand takes the parked pipette, dispenses and returns it. The stand, cup and rack have independent centres. The tube follows the rack and the initial pipette follows the stand.

The measured runtime was [`a675bb7efbb4`](https://github.com/DennisXu626/DexArena-Variation/commit/a675bb7efbb492143723cbd0a313f38ea91fc299). Its tree was `aca91197d8bd25021b54f5d011f015dc9eaf7d02` with main `00cc8e0469207afa03e49981fa65aa5cb2d144fe` integrated. [`8219e9611f15`](https://github.com/DennisXu626/DexArena-Variation/commit/8219e9611f1540a21242e0fb52c172ef169ae515) adds the native reference sampler and final PNG renderer. The [point-ledger revision](https://github.com/DennisXu626/DexArena-Variation/commit/692538a5ee1fbd819488495784d06c1d263b1d4e) records the constructor and thresholds on every row. It was rerun with the same Gym requests. [Final point run](point-command.json) The final publication head is pinned in the PR body. [CPU commands and SDK](cpu-commands.json) · [CUDA commands and SDK](gpu-commands.json) · [Final figure commands](figure-commands.json) · [Robot and task assets](assets.json)

## Reset range and independent boundaries

The original request grid returned **192 accepted, 0 expected refusals and 0 mismatches out of 192**. The expanded grid returned **332 accepted, 2 expected refusals and 0 mismatches out of 334**. A request can appear again under a separately labelled control. Each accepted row gives the true Gym ID, seed, row, reset arguments, world poses, measured XY and yaw, maximum errors and closest projected pair. Refused rows preserve the request and the actual reason. [Point ledger](points.csv) · [Named joint requests](../joint_requests.json) · [Constructor and group geometry](geometry.json)

| Request group | Expected acceptance observed | Expected refusal observed | Mismatch |
| --- | ---: | ---: | ---: |
| Random reset and same-seed replay | 12 | 0 | 0 |
| Original combined XY/yaw boundary | 108 | 0 | 0 |
| Interpolation sample | 36 | 0 | 0 |
| Outer split sample | 36 | 0 | 0 |
| Independent XY, other inputs fixed | 108 | 0 | 0 |
| Independent yaw at fixed XY | 12 | 0 | 0 |
| Named operator start, machine reset | 10 | 0 | 0 |
| Joint or cross-stage request | 10 | 2 | 0 |

The individual figures hold the other variables fixed and show the real table, a local view at equal scale, nominal group outlines, the prior public reference and numbered samples. XY readback tolerance is 0.03 mm. Angular readback tolerance is 0.002°. The gap is the smallest signed separating-axis projection or table margin for the displayed group outlines, in metres. The nominal collision projections move with the measured roots. The Office projection includes the mesh-derived lid sweep. It measures a two-dimensional envelope. [Independent PNGs](figures.md) · [Printable figures](boundaries.pdf) · [Prior workspace resets](native-reference.json) · [Joint and individual reset cases](points.csv)

### Joint requests by stage

| Fixture | Receiving stage or independent entry | Mode | Outcome |
| --- | --- | --- | --- |
| nominal stations | AspirateLiquid | wide | expected acceptance |
| insufficient cup to foot clearance | AspirateLiquid | wide | expected rejection |
| opposite workstation corners | AspirateLiquid | wide | expected acceptance |
| northwest workstations | AspirateLiquid | wide | expected acceptance |
| opposite workstation corners | AspirateLiquid | rectangular | expected acceptance |
| northwest workstations | AspirateLiquid | rectangular | expected acceptance |
| nominal stations | DispenseLiquid | wide | expected acceptance |
| insufficient cup to foot clearance | DispenseLiquid | wide | expected rejection |
| opposite workstation corners | DispenseLiquid | wide | expected acceptance |
| northwest workstations | DispenseLiquid | wide | expected acceptance |
| opposite workstation corners | DispenseLiquid | rectangular | expected acceptance |
| northwest workstations | DispenseLiquid | rectangular | expected acceptance |

## Targeted controls

The replay requires native terminal success, an executed full action tape and tube retention at both guide heights for each bundled pipette stage. The receipt reports native success, the independent guide result, frame counts and the first violating step. A failed prerequisite blocks the connected stage. In the single-frame control the instrument moves the tube 80 mm while measuring frame 100 and restores it before the next command. Both versions see one out-of-guide frame and true terminal aspiration. The previous CLI ran the chain and exited 0. The revised CLI reports 601/602 guided aspiration frames, blocks dispensing and exits 1. [Previous CLI](before-tube-exit.json) · [Revised CLI](tube-exit.json)

At the fixed northwest seed 1917 the two modes reached native aspiration and dispensing success at steps 444 and 729. The wall stayed inside both guide openings for 602/602 and 738/738 control frames respectively. The earlier same-action aspiration cross-seed experiment was 5/8. [Wide](wide-northwest.json) · [Rectangular](rectangular-northwest.json) · [Historical seed controls](../machine.json)

The 11-waypoint two-tip screen used real rectangular resets for the right and left hands at native-reference, northwest, opposite corners and inward positions. It passed on 8/8 routes. The largest measured residual was 6.60 mm against 15 mm. The original workspace reset accepted 4/8 of these requests. Earlier first-hold state bytes repeated in 8/12 profile cases. The native contact controls and their Linux backend are retained in the historical report. [Route receipts](routes.json) · [First-hold controls](../machine.json)

## Sampling and isolation

Partially fixed requests formerly repeated the same poses across three unseeded resets. The revised tests check retained fields, free variation, stream advancement, full-state replay and rejected-request rollback in 8/8 case groups. The extra groups exercise the applicable discrete cell, donor or heading selectors. The CLI receipts include three successive partially pinned resets and three full-point replays. [Before](before-sampling.json) · [After](sampling.json) · [Named fixed resets](fixed.json)

Two-scene PhysX CUDA reset checks passed in 8/8 directions. They record the moved task actor, requested world XY, full reset reference, quaternion or yaw error, readback and both held-row hash maps. The largest selected XY error was 0.228 µm. Injecting a 10 mm error in the selected readback was rejected in 8/8 controls. The previous digest-only check admitted the wrong-pose control. Each direction also exercised three partially pinned draws with the other row's stream held. [Old checker control](before-pose-control.json) · [New paired measurements](paired.json)

## Native actions and physical transfer

| Replay and raw receipt | Stage order | First native success steps | Met requirements |
| --- | --- | --- | --- |
| [wide / representative](wide-representative.json) | AspirateLiquid, DispenseLiquid | 501, 506 | 2/2 |
| [wide / northwest-23-101](wide-northwest-23-101.json) | AspirateLiquid, DispenseLiquid | 439, 725 | 2/2 |
| [wide / northwest](wide-northwest.json) | AspirateLiquid, DispenseLiquid | 444, 729 | 2/2 |
| [rectangular / representative](rectangular-representative.json) | AspirateLiquid, DispenseLiquid | 501, 506 | 2/2 |
| [rectangular / northwest-23-101](rectangular-northwest-23-101.json) | AspirateLiquid, DispenseLiquid | 439, 725 | 2/2 |
| [rectangular / northwest](rectangular-northwest.json) | AspirateLiquid, DispenseLiquid | 444, 729 | 2/2 |

The tube guide is sampled at the reset or handoff start and after each executed control step. Guide failures preserve the native result and first failure index. The injected frame in the negative control is a measurement fixture. [Full-state restore](restore.json) · [Summary and additional reproduction commands](summary.json)

## Reproduction and later operator coverage

```bash
python -m tools.variation.position_profiles pipette wide overview --seed 17 --headless
python -m tools.variation.position_profiles.verify_boundaries pipette review-output
python -m tools.variation.position_profiles.measure_reference pipette review-output/native-reference.json
python -m tools.variation.position_profiles.plot_boundaries review-output
python -m tools.variation.position_profiles.verify pipette --paired --output review-output/paired.json
python -m tools.variation.position_profiles.replay pipette rectangular
```

Use the matching indexed SAPIEN build for the two-scene runs. Each recorded local command lists its exit code and wall time. The plot command in the initial CPU run produced a preliminary composite. The final figure receipt identifies the renderer of the published PDF and individual PNGs.

At the native reference and northwest point, perform the right-hand aspiration, release and park, then the left-hand pickup, dispense and return. Observe the tube at both guide planes. Record the first difficult approach, tip entry or return. Software matched the operator and mirror starts in 4/4 stage/profile pairs. There are 6 named hardware worklist rows and 10 applicable profile cases. Human trials completed on this revision: 0. Dennis or the designated reviewer retains engineering sign-off. [Operator points](../operator_points.csv) · [Software-only launch receipts](operator-dry-runs.json) · [Object selection and operator method](../../../../../tools/variation/position_profiles/README.md)

The earlier machine report, native showcase, platform-specific action archives and original votes retain their previous scope. [Archived machine report](../machine.json) · [Earlier native evidence](../../../evidence/pipette_workspace/boundary-review/REPLAY.md) · [Original boundary and updated asset index](../../../evidence/pipette_workspace/boundary-review/review-manifest.json)
