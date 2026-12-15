# Furniture assembly engineering review

The measurements below belong to the boundary and action archive. The latest rerun and restore regressions identify their own source. [Current engineering review](../restore/README.md)

The final grid measured 407 accepted, 8 expected refusals and 0 mismatches in 415 requests. Human trials are pending. [Interactive offline review and sample lookup](../../../../evidence/furniture_workspace/boundary-review/index.html) · [Machine summary](summary.json)

## Stage evidence

At the lay-to-insert interface both profiles accepted a supported edge and rejected the same rail protruding over the edge, off the table, floating, tilted, moving, at 90° or overlapping the panel. The web's four lower corners must be within 2 mm of table height and its full envelope must be supported. The native 0.030 m/s and 0.400 rad/s rest limits and the ±30° loose-rail heading also apply. At insert-to-fasten, lifting a previously seated rail by 50 mm after native success is refused. The receiving arm and screw mechanism keep their native starts. [Previous source](before-transfer.json) · [First handoff](support.json) · [Second handoff](second-transfer.json) · [Placement predicate](placement.json) · [Success clock at frame 137](handoff.json) At the same rail pose, changing only the wing joint from 0 to 90 degrees changed a +7.961 mm tabletop margin to a -12.035 mm overhang. Alongside the panel, +8.001 mm clearance became -11.999 mm. Both profiles accept the straight wing and refuse the protruding wing with the receiver preserved. [Web-only check](before-wing.json) · [Complete articulated check](wing.json)

| Review surface | Evidence and scope |
| --- | --- |
| Registration and native tasks | One process loaded 30 distinct short/overview IDs and preserved the class bound to each of 11 native IDs. Twelve wrong-family transfers preserved their receiver. [Registry](combined/registry.json) |
| Sampling and frames | Full, partial and free requests, unseeded stream advancement and replay of reported coordinates were run through Gym. The per-point checker resolves the raw request with a separate reference implementation and reads live actors. [Stream checks](sampling.json) · [Named starts](fixed.json) |
| Geometry and fault tolerance | Each accepted row checks table support, pair clearance and per-role XY/yaw. Nine checker controls cover a known reference, normal/rejected requests, three real sampler-to-actor errors, two footprint faults and a malformed request. [Faults with inputs and exit codes](faults.json) |
| Partial reset and visibility | 12/12 two-environment directions passed. The selected active object was compared with an explicit request and a full reset. Held state, control and image channels remained stable. The displaced-pose controls failed as required. [Paired CUDA measurements](paired.json) |
| Cross-branch behaviour | The integrated tree reran the full point grid, checker controls and both representative actions. Five output files matched the family tree byte for byte. [Per-file hashes and four component SHAs](combined/compare.json) · [Commands](combined/combined-commands.json) |
| Source and artifacts | 307 changed paths versus the pinned base. The inventory records text line counts and Python definition spans, parsed JSON/CSV, decoded frames and archive content. 16 existing family unit tests passed. [File inventory](source-review.json) · [Test outputs](cpu-commands.json) |

## Point results

| Request class | Accepted | Expected refusal | Mismatch |
| --- | --- | --- | --- |
| seed_replay | 18 | 0 | 0 |
| boundary | 124 | 2 | 0 |
| interpolation | 42 | 0 | 0 |
| extrapolation | 42 | 0 | 0 |
| xy_only | 126 | 0 | 0 |
| yaw_only | 38 | 4 | 0 |
| operator | 12 | 0 | 0 |
| joint | 5 | 2 | 0 |

| Rejection code | Observed count |
| --- | --- |
| clearance:rack/receiving zone | 4 |
| empty_domain:panel | 4 |

The smallest measured table margin was 9.500 mm (rail/table). The smallest available pair projection was 20.048 mm (rack/panel). Both measurements and their sample IDs are in the summary. For a single assembly on the table the pair set can be empty. Signed values use the live collision projections and the Office lid sweep where applicable. [Per-request CSV](points.csv) · [Geometry](geometry.json) · [Independent XY/yaw sheets (PDF)](boundaries.pdf) · [Joint requests](../../joint_requests.json)

The CSV preserves the request, seed, Gym ID and row. Independent expectations use the requested metres or the published UV-to-world rule. Missing fields come from the reported discrete choice, default or sampled coordinate. An unpinned random choice is conditional on that draw. Signed per-role X/Y/yaw errors are compared with 0.03 mm and 0.002°. A planned refusal must match its code and leave the physical state, profile record and stream unchanged.

## Native actions and physical transfer

| Profile | Case and raw receipt | Stages | First native success steps | Terminal requirements |
| --- | --- | --- | --- | --- |
| wide | [representative](wide-representative.json) | LayFlatPanel → InsertRail → FastenScrew | 138, 464, 196 | 3/3 |
| wide | [far](wide-far.json) | InsertRail | 465 | 1/1 |
| rectangular | [representative](rectangular-representative.json) | LayFlatPanel → InsertRail → FastenScrew | 138, 464, 196 | 3/3 |
| rectangular | [far](rectangular-far.json) | InsertRail | 465 | 1/1 |

## Sources and reproduction

- Base `00cc8e0469207afa03e49981fa65aa5cb2d144fe`. Previous review `3b667346befc4d9ad51a1510543584a5d61160a0`. Measured code `5b0e2dd2c71c6215819f2229bb3938d91dcd7c23`, tree `6ca1f10a648aa92bfcc0d53880cc527929364dc4`. The current PR body pins the final documentation head. [CPU commands, duration and SDK](cpu-commands.json) · [CUDA commands and SDK](gpu-commands.json) · [Robot and task assets](../assets.json) · [Action manifest](../../actions.json)
- The combined source tree is `0c489f4304bef45545d8f90a2f6590fe45b44c39`. To reproduce it, check out the base, merge the four code revisions in the order #42–#45, and compare the tree ID. Run the commands in the combined receipt from that checkout. The registry command is `PYTHONPATH=. python docs/variation/position_profiles/furniture/verification/final/reproduce/integration.py registry.json`. [Merge inputs and output digests](combined/compare.json)
- The inventory command is `python docs/variation/position_profiles/furniture/verification/final/reproduce/audit_sources.py 00cc8e0469207afa03e49981fa65aa5cb2d144fe 5b0e2dd2c71c6215819f2229bb3938d91dcd7c23 source-review.json`. It reads each Git blob at that revision. PNGs and JPGs are decoded, NPY/NPZ arrays are opened with pickle disabled, ZIP entries undergo CRC validation and PDFs use pdfinfo. [Per-file scope and definitions](source-review.json)
- Run `python docs/variation/position_profiles/build_review.py furniture` from the repository root to rebuild the offline page. Charts, actual actor readings and controls come from the checked-in receipts. The page embeds the chart previews, tabletop image and searchable rows. Open the full checkout for raw-file links. To run the browser checks use Node, Chrome and `node docs/variation/position_profiles/check_review.cjs docs/variation/evidence/furniture_workspace/boundary-review/index.html ./browser-review`. [Review method](../../../REVIEW_METHOD.md) · [Earlier verification](../previous-review.md) · [Operator cases and remaining human scope](../../operator_points.csv)

```bash
python -m tools.variation.position_profiles.verify_boundaries furniture ./point-review
python -m tools.variation.position_profiles.verify_faults furniture ./point-faults.json
python -m tools.variation.position_profiles.verify furniture --paired --output ./paired.json
python -m tools.variation.position_profiles.replay furniture rectangular --case representative
```

[Desktop capture](visual/desktop.png) · [Phone capture](visual/phone.png) · [Browser checks](visual/browser.json)

## Source walk-through

The complete family-named repository unit suite ran in isolated test processes. It includes the targeted tests in the command ledger. All 57 tests in 5 files passed on the family revision and all 57 passed on the integrated revision, with zero skips in each run. The first sparse checkout lacked tracked fixture files; the rerun used the same Git tree with those files present. [Family commands and test identities](family-unit-tests.json) · [Integrated run](integrated-unit-tests.json) · [Initial checkout diagnostics](initial-unit-checkout.json)

| Source entry | Contract examined | Evidence |
| --- | --- | --- |
| [__init__.register](../../../../../../tools/variation/position_profiles/__init__.py#L15) | Bind the opt-in Gym ID to the original short-task class. Re-registering an ID preserves its binding. The combined test opens four families in the same process. | [Native IDs and cross-family calls](combined/registry.json) |
| [runtime.reset](../../../../../../tools/variation/position_profiles/runtime.py#L23) | Validate selected rows before applying the layout, track each row's independent draw count, and record the native reset seed. A fixed request and a partial request have different stream semantics. | [Fixed, partial and free calls](sampling.json) · [CUDA row pairs](paired.json) |
| [furniture.layout](../../../../../../tools/variation/position_profiles/furniture.py#L46) · [reference_furniture.expected](../../../../../../tools/variation/position_profiles/reference_furniture.py#L7) | The runtime selects admissible poses. The reference recomputes world centres and headings from the caller's inputs and published bounds. Each hand-calculated anchor uses a different convention across the four families. | [Reference anchor and perturbations](faults.json) · [Accepted and refused requests](points.csv) |
| [verify_boundaries.readback](../../../../../../tools/variation/position_profiles/verify_boundaries.py#L100) | Use live actor and link poses, per-axis errors, collision projections, table limits and pair gaps. A named refusal must match its reason code and preserve the existing scene. | [Point ledger](points.csv) · [Geometry](geometry.json) |
| [handoff.transfer](../../../../../../tools/variation/position_profiles/handoff.py#L10) · [furniture.transfer_channels](../../../../../../tools/variation/position_profiles/furniture.py#L187) | Start from a successful source step and a fresh single CPU receiver. Check the measured donor before applying channels. Verify transferred values and the receiving arm. A refused control reports the pre-call receiver comparison. | [Direct transfer controls](support.json) |
| [verify_seated_transfer.controls](../../../../../../tools/variation/position_profiles/verify_seated_transfer.py#L16) | Complete the first two real actions and lift the previously seated part by 50 mm. Run the same donor with the part seated and record the second receiver in both cases. | [Second handoff](second-transfer.json) |
| [replay.replay](../../../../../../tools/variation/position_profiles/replay.py#L18) | Verify the frozen array hash, step through the registered task, and carry the measured state between connected stages. Compare the entire representative action receipt a second time with a rendering camera attached. | [Action manifest](../../actions.json) · [Frames, timestamps and tape hash](action-frames/frames.json) |

[Full source and historical artifact inventory](source-review.json). Generated evidence files were parsed and indexed by content type. The behavioural conclusions in this table use the linked real calls and controls.

## Reproduce the visual evidence

The rectangular representative run produced 9 original RGB frames across 3 stages. The renderer used the same seed, tape, physics backend and handoffs as the headless run. Their complete replay receipts compared equal. The frame index records the camera, native step, file hash and raw RGB hash. [Frame index](action-frames/frames.json) · [Headless reference](rectangular-representative.json) · [Desktop review](visual/desktop.png)

```bash
PYTHONPATH=. python docs/variation/position_profiles/furniture/verification/final/reproduce/capture_actions.py furniture rectangular docs/variation/position_profiles/furniture/verification/final/rectangular-representative.json ./action-frames
python docs/variation/position_profiles/verify_delivery.py furniture
```

For a fresh output directory, generate the point ledger and native reference before plotting.

```bash
python -m tools.variation.position_profiles.verify_boundaries furniture ./boundaries
cp docs/variation/position_profiles/furniture/verification/final/native-reference.json ./boundaries/native-reference.json
python -m tools.variation.position_profiles.plot_boundaries ./boundaries
```

A fresh directory reproduced 30/30 ledger, geometry and PNG file hashes. The PDF contains 28 charts. [Reproduction hashes](figure-reproduction.json)
