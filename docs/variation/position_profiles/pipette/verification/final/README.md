# Pipette transfer engineering review

The measurements below belong to the boundary and action archive. The latest rerun and restore regressions identify their own source. [Current engineering review](../restore/README.md)

The final grid measured 336 accepted, 6 expected refusals and 0 mismatches in 342 requests. Human trials are pending. [Interactive offline review and sample lookup](../../../../evidence/pipette_workspace/boundary-review/index.html) · [Machine summary](summary.json)

## Stage evidence

In both profiles a 50 mm exit at the terminal aspiration step leaves native success true and blocks the direct handoff. A one-frame exit followed by return passes the current-pose handoff and fails whole-action guidance. The CLI's negative control blocks dispensing. In a fresh northwest scene, seed 1917 first succeeded at steps 444 and 729. In one reused scene the same aspiration tape succeeded twice in three attempts on each of native, wide and rectangular, with matching per-repeat reset channels and outcomes. The older cross-seed observation was 5/8. [Before](before-transfer.json) · [Direct API fixtures](guides.json) · [CLI exit](tube-exit.json) · [Reuse versus native](repeated-action.json) · [Route screen](routes.json) The reference barrel radius is 11 mm. The true collision boxes reach 11.5 mm. The guide clips the live wall boxes and spherical bottom cap to both 6 mm slabs, measuring signed XY clearance at their actual apertures. Uptake of small solver contact uses a 20 µm positional tolerance, matching the handoff readback resolution. At upright offsets of 2.35 and 2.75 mm the measured clearance was +0.150 and −0.250 mm respectively. Both nominal midplane checks passed. The revised direct API accepted the former and refused the latter in both profiles. On the wide and rectangular northwest dispensing tape, 23/739 frames including reset had nonnegative clearance and 739/739 met the contact tolerance. The worst overlap was 7.32 µm rounded up. [Signed margins, strict counts and measured contrast](collision-guides.json)

| Review surface | Evidence and scope |
| --- | --- |
| Registration and native tasks | One process loaded 30 distinct short/overview IDs and preserved the class bound to each of 11 native IDs. Twelve wrong-family transfers preserved their receiver. [Registry](combined/registry.json) |
| Sampling and frames | Full, partial and free requests, unseeded stream advancement and replay of reported coordinates were run through Gym. The per-point checker resolves the raw request with a separate reference implementation and reads live actors. [Stream checks](sampling.json) · [Named starts](fixed.json) |
| Geometry and fault tolerance | Each accepted row checks table support, pair clearance and per-role XY/yaw. Nine checker controls cover a known reference, normal/rejected requests, three real sampler-to-actor errors, two footprint faults and a malformed request. [Faults with inputs and exit codes](faults.json) |
| Partial reset and visibility | 8/8 two-environment directions passed. The selected active object was compared with an explicit request and a full reset. Held state, control and image channels remained stable. The displaced-pose controls failed as required. [Paired CUDA measurements](paired.json) |
| Cross-branch behaviour | The integrated tree reran the full point grid, checker controls and both representative actions. Five output files matched the family tree byte for byte. [Per-file hashes and four component SHAs](combined/compare.json) · [Commands](combined/combined-commands.json) |
| Source and artifacts | 244 changed paths versus the pinned base. The inventory records text line counts and Python definition spans, parsed JSON/CSV, decoded frames and archive content. 23 existing family unit tests passed. [File inventory](source-review.json) · [Test outputs](cpu-commands.json) |

## Point results

| Request class | Accepted | Expected refusal | Mismatch |
| --- | --- | --- | --- |
| seed_replay | 12 | 0 | 0 |
| boundary | 108 | 0 | 0 |
| interpolation | 36 | 0 | 0 |
| extrapolation | 36 | 0 | 0 |
| xy_only | 108 | 0 | 0 |
| yaw_only | 12 | 0 | 0 |
| operator | 10 | 0 | 0 |
| joint | 14 | 6 | 0 |

| Rejection code | Observed count |
| --- | --- |
| clearance:cup/rack | 6 |

The cup-to-rack envelope fixtures at 19.9 and 20.1 mm were run in both stages and both profiles. Four requests at 19.9 mm were refused with `clearance:cup/rack`. Four at 20.1 mm were accepted and measured 21.111 mm between the live projected collision outlines. [Eight point records](points.csv)

The smallest measured table margin was 5.226 mm (cup/table). The smallest available pair projection was 21.111 mm (cup/rack). Both measurements and their sample IDs are in the summary. For a single assembly on the table the pair set can be empty. Signed values use the live collision projections and the Office lid sweep where applicable. [Per-request CSV](points.csv) · [Geometry](geometry.json) · [Independent XY/yaw sheets (PDF)](boundaries.pdf) · [Joint requests](../../joint_requests.json)

The CSV preserves the request, seed, Gym ID and row. Independent expectations use the requested metres or the published UV-to-world rule. Missing fields come from the reported discrete choice, default or sampled coordinate. An unpinned random choice is conditional on that draw. Signed per-role X/Y/yaw errors are compared with 0.03 mm and 0.002°. A planned refusal must match its code and leave the physical state, profile record and stream unchanged.

## Native actions and physical transfer

| Profile | Case and raw receipt | Stages | First native success steps | Terminal requirements |
| --- | --- | --- | --- | --- |
| wide | [representative](wide-representative.json) | AspirateLiquid → DispenseLiquid | 501, 506 | 2/2 |
| wide | [northwest-23-101](wide-northwest-23-101.json) | AspirateLiquid → DispenseLiquid | 439, 725 | 2/2 |
| wide | [northwest](wide-northwest.json) | AspirateLiquid → DispenseLiquid | 444, 729 | 2/2 |
| rectangular | [representative](rectangular-representative.json) | AspirateLiquid → DispenseLiquid | 501, 506 | 2/2 |
| rectangular | [northwest-23-101](rectangular-northwest-23-101.json) | AspirateLiquid → DispenseLiquid | 439, 725 | 2/2 |
| rectangular | [northwest](rectangular-northwest.json) | AspirateLiquid → DispenseLiquid | 444, 729 | 2/2 |

## Sources and reproduction

- Base `00cc8e0469207afa03e49981fa65aa5cb2d144fe`. Previous review `eda64baf0f853ce3958ed87a8d0b7d0f7d5a2b59`. Measured code `f0bf13796f9bc4b5dd35dbd9509380ce65e68f16`, tree `f7949dae6b41d99f33d903941bfddc86b8ff6b94`. The current PR body pins the final documentation head. [CPU commands, duration and SDK](cpu-commands.json) · [CUDA commands and SDK](gpu-commands.json) · [Robot and task assets](../assets.json) · [Action manifest](../../actions.json)
- The combined source tree is `0c489f4304bef45545d8f90a2f6590fe45b44c39`. To reproduce it, check out the base, merge the four code revisions in the order #42–#45, and compare the tree ID. Run the commands in the combined receipt from that checkout. The registry command is `PYTHONPATH=. python docs/variation/position_profiles/pipette/verification/final/reproduce/integration.py registry.json`. [Merge inputs and output digests](combined/compare.json)
- The inventory command is `python docs/variation/position_profiles/pipette/verification/final/reproduce/audit_sources.py 00cc8e0469207afa03e49981fa65aa5cb2d144fe f0bf13796f9bc4b5dd35dbd9509380ce65e68f16 source-review.json`. It reads each Git blob at that revision. PNGs and JPGs are decoded, NPY/NPZ arrays are opened with pickle disabled, ZIP entries undergo CRC validation and PDFs use pdfinfo. [Per-file scope and definitions](source-review.json)
- Run `python docs/variation/position_profiles/build_review.py pipette` from the repository root to rebuild the offline page. Charts, actual actor readings and controls come from the checked-in receipts. The page embeds the chart previews, tabletop image and searchable rows. Open the full checkout for raw-file links. To run the browser checks use Node, Chrome and `node docs/variation/position_profiles/check_review.cjs docs/variation/evidence/pipette_workspace/boundary-review/index.html ./browser-review`. [Review method](../../../REVIEW_METHOD.md) · [Earlier verification](../previous-review.md) · [Operator cases and remaining human scope](../../operator_points.csv)

```bash
python -m tools.variation.position_profiles.verify_boundaries pipette ./point-review
python -m tools.variation.position_profiles.verify_faults pipette ./point-faults.json
python -m tools.variation.position_profiles.verify pipette --paired --output ./paired.json
python -m tools.variation.position_profiles.replay pipette rectangular --case representative
```

[Desktop capture](visual/desktop.png) · [Phone capture](visual/phone.png) · [Browser checks](visual/browser.json)

## Source walk-through

The complete family-named repository unit suite ran in isolated test processes. It includes the targeted tests in the command ledger. All 25 tests in 2 files passed on the family revision and all 25 passed on the integrated revision, with zero skips in each run. The first sparse checkout lacked tracked fixture files; the rerun used the same Git tree with those files present. [Family commands and test identities](family-unit-tests.json) · [Integrated run](integrated-unit-tests.json) · [Initial checkout diagnostics](initial-unit-checkout.json)

| Source entry | Contract examined | Evidence |
| --- | --- | --- |
| [__init__.register](../../../../../../tools/variation/position_profiles/__init__.py#L15) | Bind the opt-in Gym ID to the original short-task class. Re-registering an ID preserves its binding. The combined test opens four families in the same process. | [Native IDs and cross-family calls](combined/registry.json) |
| [runtime.reset](../../../../../../tools/variation/position_profiles/runtime.py#L23) | Validate selected rows before applying the layout, track each row's independent draw count, and record the native reset seed. A fixed request and a partial request have different stream semantics. | [Fixed, partial and free calls](sampling.json) · [CUDA row pairs](paired.json) |
| [pipette.layout](../../../../../../tools/variation/position_profiles/pipette.py#L44) · [reference_pipette.expected](../../../../../../tools/variation/position_profiles/reference_pipette.py#L22) | The runtime selects admissible poses. The reference recomputes world centres and headings from the caller's inputs and published bounds. Each hand-calculated anchor uses a different convention across the four families. | [Reference anchor and perturbations](faults.json) · [Accepted and refused requests](points.csv) |
| [verify_boundaries.readback](../../../../../../tools/variation/position_profiles/verify_boundaries.py#L100) | Use live actor and link poses, per-axis errors, collision projections, table limits and pair gaps. A named refusal must match its reason code and preserve the existing scene. | [Point ledger](points.csv) · [Geometry](geometry.json) |
| [handoff.transfer](../../../../../../tools/variation/position_profiles/handoff.py#L10) · [pipette.transfer_channels](../../../../../../tools/variation/position_profiles/pipette.py#L83) | Start from a successful source step and a fresh single CPU receiver. Check the measured donor before applying channels. Verify transferred values and the receiving arm. A refused control reports the pre-call receiver comparison. | [Direct transfer controls](guides.json) |
| [pipette_guide.measure](../../../../../../tools/variation/position_profiles/pipette_guide.py#L49) | Intersect the collision walls with both rack slabs in rack coordinates. Report nonnegative clearance separately from the 20 µm contact allowance. A direct handoff evaluates the terminal pose. Replay tracks the entire action. | [Signed clearances](collision-guides.json) · [Whole-action rejection](tube-exit.json) |
| [replay.replay](../../../../../../tools/variation/position_profiles/replay.py#L18) | Verify the frozen array hash, step through the registered task, and carry the measured state between connected stages. Compare the entire representative action receipt a second time with a rendering camera attached. | [Action manifest](../../actions.json) · [Frames, timestamps and tape hash](action-frames/frames.json) |

[Full source and historical artifact inventory](source-review.json). Generated evidence files were parsed and indexed by content type. The behavioural conclusions in this table use the linked real calls and controls.

## Reproduce the visual evidence

The rectangular representative run produced 6 original RGB frames across 2 stages. The renderer used the same seed, tape, physics backend and handoffs as the headless run. Their complete replay receipts compared equal. The frame index records the camera, native step, file hash and raw RGB hash. [Frame index](action-frames/frames.json) · [Headless reference](rectangular-representative.json) · [Desktop review](visual/desktop.png)

```bash
PYTHONPATH=. python docs/variation/position_profiles/pipette/verification/final/reproduce/capture_actions.py pipette rectangular docs/variation/position_profiles/pipette/verification/final/rectangular-representative.json ./action-frames
python docs/variation/position_profiles/verify_delivery.py pipette
```

For a fresh output directory, generate the point ledger and native reference before plotting.

```bash
python -m tools.variation.position_profiles.verify_boundaries pipette ./boundaries
cp docs/variation/position_profiles/pipette/verification/final/native-reference.json ./boundaries/native-reference.json
python -m tools.variation.position_profiles.plot_boundaries ./boundaries
```

A fresh directory reproduced 18/18 ledger, geometry and PNG file hashes. The PDF contains 16 charts. [Reproduction hashes](figure-reproduction.json)
