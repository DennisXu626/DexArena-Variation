# Office desk verification on the repaired source

The CPU and indexed CUDA commands ran at `f74607eff449af0b24632a83f731bef762250301`, tree `588026a8dfca22168ce134e9e66120c39f3736ac`. The four-family integration tree was `0e7e9e2f6a675548d7d2d5dc3f96ba4fe3d80451` on main `00cc8e0469207afa03e49981fa65aa5cb2d144fe`. The merge inputs and per-campaign SDK identities are included in the receipts. [Summary and inputs](summary.json) · [Commands and exit codes](commands.json) · [Offline review](../../../../evidence/office_workspace/boundary-review/index.html)

## Object scope and stage decisions

The active laptop, keyboard or mouse varies alongside the two co-present devices. The swept lid and the native reversed mouse frame enter the measurement. The outer X strip applies to opening the laptop at the two measured headings with fixed neighbours. The keyboard marker is measured against the target keycap. Each task starts independently. [Object ranges](../../README.md) · [Same request by stage](../README.md#joint-requests-by-stage) · [Interactive point lookup](../../../../evidence/office_workspace/boundary-review/index.html#points)

At the outer X limit of 180 mm, seed 17, +30 degrees completed at v = 0, 0.25 and 0.5. At -30 degrees only v = 0.5 completed. Four terminal-hold removals each identified the corresponding protected point. Six frozen actions in the grid ended without success. Both CUDA row directions were also rerun on native, wide and rectangular TypeKeys, including marker, keycap, control targets inside the callback and same-frame image references. [All ten points and four removals](../final/outer-grid.json) · [Native R2](../final/r2/original.json) · [Wide R2](../final/r2/wide.json) · [Rectangular R2](../final/r2/rectangular.json)

## Regressions and controls

| Surface | Measurement | Receipt |
| --- | --- | --- |
| Row ordering | On the previous PR, ascending passed 4/4 and descending passed 0/4. Maximum selected pose-component error included a 115.0 mm position swap. The fixed three-environment matrix passed 60/60 for both orders, with actor poses, returned observations and held row checked per case. | [Before](before/rows.json) · [After](rows.json) |
| Flat vectors | Complete state, physical-only state and extra-width refusal have separate controls. Supported historical widths are compared with the same structured native write. 18/18 current controls passed. 6/18 passed on the intermediate physical-only decoder. | [Before](before/flat.json) · [After](flat.json) |
| Checkpoint inputs | NumPy UV requests round-trip through tensor-only loading. Verified loads republish their original position record and native workspace receipt. Raw writes discard stale provenance on the affected row. 6/6 stage/profile cases passed. | [Before](before/numpy-and-mirrors.json) · [After](inputs.json) |
| Reset to native hold | 66/66 snapshots and 7,515/7,515 individual channel digests equal the prior PR combination and the current integrated tree. Runs include native short stages, two profiled entries per stage and both overviews at seeds 0, 5 and 17. | [By case and source](parity.json) · [Per-channel hashes](fingerprints.json) |
| Boundary and action work | 536 requests gave 529 accepted, 7 typed refusals and 0 mismatches. 8 named action segments met their terminal criteria, with 0 physical handoffs. The re-run included 12 selected/held CUDA directions. | [Requests, readbacks and margins](../final/points.csv) · [Directions](../final/paired.json) · [Action manifest](../../actions.json) |
| Visual evidence | 36 individual chart PNGs and 9 task frames reproduced with identical file bytes. Chromium exercised the page at desktop and phone sizes, decoded each chart and action frame, and followed the sample ledger and local links. | [Reproduction hashes](media-reproduction.json) · [Browser receipts](visual/browser.json) |

The restore uses the caller's row order for state and optional observations, including nested dictionaries. It verifies checkpoint identity and row bindings before writing, then requires a fresh native-success step for a connected donor. Before the decoder fix, recomputing the OpenLaptop, TypeKeys and ClickMouse observations from a flat restore left their saved spawn X off by 57.5, 45.0 and 56.5 mm respectively. [Earlier three-stage measurements](before/uncached-observations.json)

18/18 native snapshots matched the main checkout including task state. [Native main readouts](main-native.json) · [Per-case comparison](parity.json)

## Source and test review

The source inventory covers 698 changed paths through the tested revision. It records Python definitions and line spans, structured text, decoded images, arrays, archive CRCs and PDF page trees. The source walk followed registration, sampling, request conversion, indexed reset, actor and task-state writes, success evaluation, physical receiver checks, replay exits and presentation data. The family and combined checkouts each ran the 28 named family tests. The integrated registry covered 30 profile IDs, 11 native registrations and 12 mixed-family refusals. [Code paths and acceptance criteria](source-review.md) · [Source inventory](source.json) · [Registry](registry.json) · [Program sources](../../../../../../tools/variation/position_profiles) · [Earlier task-specific review](../final/README.md)

This revision reran the source-point ledger, geometric separation checks, action tapes, accepted and refused transfers where applicable, single-scene overview entries and indexed scene isolation. The summary lists hashes of the newly measured files that match the archived receipts. New measurements and earlier controls retain their respective revisions. [Compared file bytes](summary.json) · [Assets used for this run](assets.json) · [Method and standards](../../../REVIEW_METHOD.md)

## Reproduction

Run from the repository root with the family robot and task assets. The rendering commands and indexed resets use the SDK recorded under their respective campaigns. The repository-only delivery verifier uses Python and Pillow. Each three-scene case selects scenes 0 and 2 and takes a snapshot of scene 1 before restoring. The handoff controls run on one PhysX CPU scene per stage.

```bash
python -m tools.variation.position_profiles office wide overview --headless --seed 17
python -m tools.variation.position_profiles.verify_boundaries office ./point-review
python -m tools.variation.position_profiles.verify_restore_rows office ./three-scenes.json
python -m tools.variation.position_profiles.verify_checkpoint_inputs office ./checkpoint-inputs.json
python -m tools.variation.position_profiles.verify_flat_state office ./flat-state.json
python -m tools.variation.position_profiles.compare_steps office ./fingerprints.json
python -m tools.variation.position_profiles.replay office rectangular --case representative
python docs/variation/position_profiles/verify_delivery.py office
```

For the pre-fix order control run the current `verify_restore_rows.py` against the previous PR source with `--baseline --first-stage`. For the serialization controls run the current `verify_checkpoint_inputs.py` against its first checkpoint implementation. For flat-state controls run the current `verify_flat_state.py` against the intermediate decoder. Set `PYTHONPATH` to the checkout under test when invoking an external probe. The main-only probe uses the tested checkout's measurement helper as a secondary import path and checks the originating task modules. [Probe and source](reproduce/native_steps.py) · [Control revisions](before/README.md)

The closing simulation pass at `3c47215b2a56` repeated the point ledger and geometry, the three-environment CUDA matrix and the family-specific regression. The four resulting files matched the archived bytes. [Repeat commands, source, SDK hashes and output comparisons](release-recheck.json)

The offline checker matches raw actor XYZ and orientation to the point table, checks the complete set of support margins and pair clearances, and follows the current desktop and phone links. Run `python docs/variation/position_profiles/verify_delivery_controls.py office` for the original samples and altered copies. [Control results](delivery-controls.json) · [Checker](../../../verify_delivery.py)

The packaged review was verified on Windows NTFS and on Linux with both Git line-ending settings. [Checkout versions, commands and receipts](platforms/README.md)

The operator sheet reserves 12 named rows and 22 applicable profile cases. Human trials on this revision total 0. Dennis or the designated reviewer owns the acceptance decision. [Operator worklist](../../operator_points.csv)
