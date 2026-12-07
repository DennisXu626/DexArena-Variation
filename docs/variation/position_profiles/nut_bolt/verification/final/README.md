# Nut & bolt engineering review

The measurements below belong to the boundary and action archive. The latest rerun and restore regressions identify their own source. [Current engineering review](../restore/README.md)

The final grid measured 272 accepted, 22 expected refusals and 0 mismatches in 294 requests. Human trials are pending. [Interactive offline review and sample lookup](../../../../evidence/nut_bolt_workspace/boundary-review/index.html) · [Machine summary](summary.json)

## Stage evidence

The source lock and measured bolt pose must agree. At pickup-to-seating both profiles accepted a settled nut and a recorded boundary with its original sub-millimetre drift. At the same XY they refused a floating, tilted or moving nut. The measured lower ring must lie within the native support plane window from −0.5 to +1.0 mm. Linear and angular speed must stay below the native 0.04 m/s and 0.4 rad/s thresholds. The 102 SeatNut donors had centre heights between 7.999970 and 8.000034 mm. The turn receiver requires the engaged nut on the measured axis. Physical restore matched 9/9. Strict full-state equality was 0/9 after rebasing the new episode clock. [Before](before-transfer.json) · [First handoff](support.json) · [Second handoff](second-transfer.json) · [Native placement](placement.json) · [Physical, legacy and counter restores](restore.json) · [Indexed restores](indexed-restore.json) [Source donor measurements](donor-support.json)

| Review surface | Evidence and scope |
| --- | --- |
| Registration and native tasks | One process loaded 30 distinct short/overview IDs and preserved the class bound to each of 11 native IDs. Twelve wrong-family transfers preserved their receiver. [Registry](combined/registry.json) |
| Sampling and frames | Full, partial and free requests, unseeded stream advancement and replay of reported coordinates were run through Gym. The per-point checker resolves the raw request with a separate reference implementation and reads live actors. [Stream checks](sampling.json) · [Named starts](fixed.json) |
| Geometry and fault tolerance | Each accepted row checks table support, pair clearance and per-role XY/yaw. Nine checker controls cover a known reference, normal/rejected requests, three real sampler-to-actor errors, two footprint faults and a malformed request. [Faults with inputs and exit codes](faults.json) |
| Partial reset and visibility | 12/12 two-environment directions passed. The selected active object was compared with an explicit request and a full reset. Held state, control and image channels remained stable. The displaced-pose controls failed as required. [Paired CUDA measurements](paired.json) |
| Cross-branch behaviour | The integrated tree reran the full point grid, checker controls and both representative actions. Five output files matched the family tree byte for byte. [Per-file hashes and four component SHAs](combined/compare.json) · [Commands](combined/combined-commands.json) |
| Source and artifacts | 401 changed paths versus the pinned base. The inventory records text line counts and Python definition spans, parsed JSON/CSV, decoded frames and archive content. 35 existing family unit tests passed. [File inventory](source-review.json) · [Test outputs](cpu-commands.json) |

## Point results

| Request class | Accepted | Expected refusal | Mismatch |
| --- | --- | --- | --- |
| seed_replay | 18 | 0 | 0 |
| boundary | 82 | 8 | 0 |
| interpolation | 30 | 0 | 0 |
| extrapolation | 28 | 2 | 0 |
| xy_only | 82 | 8 | 0 |
| yaw_only | 12 | 0 | 0 |
| operator | 12 | 0 | 0 |
| joint | 8 | 4 | 0 |

| Rejection code | Observed count |
| --- | --- |
| axis_disc | 22 |

The smallest measured table margin was 15.859 mm (bolt/table). The smallest available pair projection was 73.314 mm (axis/nut). Both measurements and their sample IDs are in the summary. For a single assembly on the table the pair set can be empty. Signed values use the live collision projections and the Office lid sweep where applicable. [Per-request CSV](points.csv) · [Geometry](geometry.json) · [Independent XY/yaw sheets (PDF)](boundaries.pdf) · [Joint requests](../../joint_requests.json)

The CSV preserves the request, seed, Gym ID and row. Independent expectations use the requested metres or the published UV-to-world rule. Missing fields come from the reported discrete choice, default or sampled coordinate. An unpinned random choice is conditional on that draw. Signed per-role X/Y/yaw errors are compared with 0.03 mm and 0.002°. A planned refusal must match its code and leave the physical state, profile record and stream unchanged.

## Native actions and physical transfer

| Profile | Case and raw receipt | Stages | First native success steps | Terminal requirements |
| --- | --- | --- | --- | --- |
| wide | [representative](wide-representative.json) | PickBolt → SeatNut → TurnNut | 133, 129, 161 | 3/3 |
| wide | [recorded-boundary](wide-recorded-boundary.json) | SeatNut | 555 | 1/1 |
| rectangular | [representative](rectangular-representative.json) | PickBolt → SeatNut → TurnNut | 133, 129, 161 | 3/3 |
| rectangular | [recorded-boundary](rectangular-recorded-boundary.json) | SeatNut | 555 | 1/1 |

## Sources and reproduction

- Base `00cc8e0469207afa03e49981fa65aa5cb2d144fe`. Previous review `a3577ab2a0aa6e2c5db9adade3e0818a7d063faf`. Measured code `69ec262c358ad23b2b7f6da6bdf46bc05661b608`, tree `7ebb54d78d9acac9bacfd42fbd302f41886fa706`. The current PR body pins the final documentation head. [CPU commands, duration and SDK](cpu-commands.json) · [CUDA commands and SDK](gpu-commands.json) · [Robot and task assets](../assets.json) · [Action manifest](../../actions.json)
- The combined source tree is `0c489f4304bef45545d8f90a2f6590fe45b44c39`. To reproduce it, check out the base, merge the four code revisions in the order #42–#45, and compare the tree ID. Run the commands in the combined receipt from that checkout. The registry command is `PYTHONPATH=. python docs/variation/position_profiles/nut_bolt/verification/final/reproduce/integration.py registry.json`. [Merge inputs and output digests](combined/compare.json)
- The inventory command is `python docs/variation/position_profiles/nut_bolt/verification/final/reproduce/audit_sources.py 00cc8e0469207afa03e49981fa65aa5cb2d144fe 69ec262c358ad23b2b7f6da6bdf46bc05661b608 source-review.json`. It reads each Git blob at that revision. PNGs and JPGs are decoded, NPY/NPZ arrays are opened with pickle disabled, ZIP entries undergo CRC validation and PDFs use pdfinfo. [Per-file scope and definitions](source-review.json)
- Run `python docs/variation/position_profiles/build_review.py nut_bolt` from the repository root to rebuild the offline page. Charts, actual actor readings and controls come from the checked-in receipts. The page embeds the chart previews, tabletop image and searchable rows. Open the full checkout for raw-file links. To run the browser checks use Node, Chrome and `node docs/variation/position_profiles/check_review.cjs docs/variation/evidence/nut_bolt_workspace/boundary-review/index.html ./browser-review`. [Review method](../../../REVIEW_METHOD.md) · [Earlier verification](../previous-review.md) · [Operator cases and remaining human scope](../../operator_points.csv)

```bash
python -m tools.variation.position_profiles.verify_boundaries nut_bolt ./point-review
python -m tools.variation.position_profiles.verify_faults nut_bolt ./point-faults.json
python -m tools.variation.position_profiles.verify nut_bolt --paired --output ./paired.json
python -m tools.variation.position_profiles.replay nut_bolt rectangular --case representative
```

[Desktop capture](visual/desktop.png) · [Phone capture](visual/phone.png) · [Browser checks](visual/browser.json)

## Source walk-through

The complete family-named repository unit suite ran in isolated test processes. It includes the targeted tests in the command ledger. All 57 tests in 4 files passed on the family revision and all 57 passed on the integrated revision, with zero skips in each run. The first sparse checkout lacked tracked fixture files; the rerun used the same Git tree with those files present. [Family commands and test identities](family-unit-tests.json) · [Integrated run](integrated-unit-tests.json) · [Initial checkout diagnostics](initial-unit-checkout.json)

| Source entry | Contract examined | Evidence |
| --- | --- | --- |
| [__init__.register](../../../../../../tools/variation/position_profiles/__init__.py#L15) | Bind the opt-in Gym ID to the original short-task class. Re-registering an ID preserves its binding. The combined test opens four families in the same process. | [Native IDs and cross-family calls](combined/registry.json) |
| [runtime.reset](../../../../../../tools/variation/position_profiles/runtime.py#L23) | Validate selected rows before applying the layout, track each row's independent draw count, and record the native reset seed. A fixed request and a partial request have different stream semantics. | [Fixed, partial and free calls](sampling.json) · [CUDA row pairs](paired.json) |
| [nut_bolt.layout](../../../../../../tools/variation/position_profiles/nut_bolt.py#L48) · [reference_nut_bolt.expected](../../../../../../tools/variation/position_profiles/reference_nut_bolt.py#L8) | The runtime selects admissible poses. The reference recomputes world centres and headings from the caller's inputs and published bounds. Each hand-calculated anchor uses a different convention across the four families. | [Reference anchor and perturbations](faults.json) · [Accepted and refused requests](points.csv) |
| [verify_boundaries.readback](../../../../../../tools/variation/position_profiles/verify_boundaries.py#L100) | Use live actor and link poses, per-axis errors, collision projections, table limits and pair gaps. A named refusal must match its reason code and preserve the existing scene. | [Point ledger](points.csv) · [Geometry](geometry.json) |
| [handoff.transfer](../../../../../../tools/variation/position_profiles/handoff.py#L10) · [nut_bolt.transfer_channels](../../../../../../tools/variation/position_profiles/nut_bolt.py#L114) | Start from a successful source step and a fresh single CPU receiver. Check the measured donor before applying channels. Verify transferred values and the receiving arm. A refused control reports the pre-call receiver comparison. | [Direct transfer controls](support.json) |
| [verify_seated_transfer.controls](../../../../../../tools/variation/position_profiles/verify_seated_transfer.py#L16) | Complete the first two real actions and lift the previously seated part by 50 mm. Run the same donor with the part seated and record the second receiver in both cases. | [Second handoff](second-transfer.json) |
| [verify_nut_restore.counters](../../../../../../tools/variation/position_profiles/verify_nut_restore.py#L35) · [verify_nut_restore.indexed_restores](../../../../../../tools/variation/position_profiles/verify_nut_restore.py#L80) | Compare the saved physical state and episode-relative counter separately. Read on the restored frame, repeat the read, then step. The indexed case also measures the held row. | [Restore and native comparison](restore.json) · [Both CUDA directions](indexed-restore.json) |
| [replay.replay](../../../../../../tools/variation/position_profiles/replay.py#L18) | Verify the frozen array hash, step through the registered task, and carry the measured state between connected stages. Compare the entire representative action receipt a second time with a rendering camera attached. | [Action manifest](../../actions.json) · [Frames, timestamps and tape hash](action-frames/frames.json) |

[Full source and historical artifact inventory](source-review.json). Generated evidence files were parsed and indexed by content type. The behavioural conclusions in this table use the linked real calls and controls.

## Reproduce the visual evidence

The rectangular representative run produced 9 original RGB frames across 3 stages. The renderer used the same seed, tape, physics backend and handoffs as the headless run. Their complete replay receipts compared equal. The frame index records the camera, native step, file hash and raw RGB hash. [Frame index](action-frames/frames.json) · [Headless reference](rectangular-representative.json) · [Desktop review](visual/desktop.png)

```bash
PYTHONPATH=. python docs/variation/position_profiles/nut_bolt/verification/final/reproduce/capture_actions.py nut_bolt rectangular docs/variation/position_profiles/nut_bolt/verification/final/rectangular-representative.json ./action-frames
python docs/variation/position_profiles/verify_delivery.py nut_bolt
```

For a fresh output directory, generate the point ledger and native reference before plotting.

```bash
python -m tools.variation.position_profiles.verify_boundaries nut_bolt ./boundaries
cp docs/variation/position_profiles/nut_bolt/verification/final/native-reference.json ./boundaries/native-reference.json
python -m tools.variation.position_profiles.plot_boundaries ./boundaries
```

A fresh directory reproduced 16/16 ledger, geometry and PNG file hashes. The PDF contains 14 charts. [Reproduction hashes](figure-reproduction.json)
