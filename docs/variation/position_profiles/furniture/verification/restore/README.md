# Furniture assembly verification on the repaired source

The CPU and indexed CUDA commands ran at `3db74feaafb2b65f4a50ae3e513f5c48adbc81b7`, tree `6699bd37e1fa1aa2074e992d8fe5d1dd995f6185`. The four-family integration tree was `0e7e9e2f6a675548d7d2d5dc3f96ba4fe3d80451` on main `00cc8e0469207afa03e49981fa65aa5cb2d144fe`. The merge inputs and per-campaign SDK identities are included in the receipts. [Summary and inputs](summary.json) · [Commands and exit codes](commands.json) · [Offline review](../../../../evidence/furniture_workspace/boundary-review/index.html)

## Object scope and stage decisions

The rack carries the upright panel. The loose wing rail and the table receiving region constrain the lay stage. Insertion uses the cross-slot rail. Fastening starts from the seated wing mechanism. The overview labels the separate assembly examples. At the rack/receiving-zone edge the lay stage refuses both profiles and the insert and fasten stages accept. The native flat-panel predicate and the downstream heading screen have separate outcomes. [Object ranges](../../README.md) · [Same request by stage](../README.md#joint-requests-by-stage) · [Interactive point lookup](../../../../evidence/furniture_workspace/boundary-review/index.html#points)

Two original donors reached native success at step 5. Serializing the verified checkpoint, loading into a fresh donor and taking one true successful step enabled transfer in both profiles. Both immediate attempts were refused. Raw state alone identifies the missing position record. Eight altered state, record, stream or profile cases were refused before a scene change. The native 10-degree lay result, loose-rail support, wing sweep and second-stage seat were rerun. [Checkpoint decisions](checkpoints.json) · [Earlier donor](before/checkpoints.json) · [Rail support](../final/support.json) · [Wing motion](../final/wing.json) · [Second transfer](../final/second-transfer.json)

## Regressions and controls

| Surface | Measurement | Receipt |
| --- | --- | --- |
| Row ordering | On the previous PR, ascending passed 4/4 and descending passed 0/4. Maximum selected pose-component error included a 115.0 mm position swap. The fixed three-environment matrix passed 60/60 for both orders, with actor poses, returned observations and held row checked per case. | [Before](before/rows.json) · [After](rows.json) |
| Flat vectors | Complete state, physical-only state and extra-width refusal have separate controls. Supported historical widths are compared with the same structured native write. 18/18 current controls passed. 6/18 passed on the intermediate physical-only decoder. | [Before](before/flat.json) · [After](flat.json) |
| Checkpoint inputs | NumPy UV requests round-trip through tensor-only loading. Verified loads republish their original position record and native workspace receipt. Raw writes discard stale provenance on the affected row. 6/6 stage/profile cases passed. | [Before](before/numpy-and-mirrors.json) · [After](inputs.json) |
| Reset to native hold | 66/66 snapshots and 6,426/6,426 individual channel digests equal the prior PR combination and the current integrated tree. Runs include native short stages, two profiled entries per stage and both overviews at seeds 0, 5 and 17. | [By case and source](parity.json) · [Per-channel hashes](fingerprints.json) |
| Boundary and action work | 415 requests gave 407 accepted, 8 typed refusals and 0 mismatches. 8 named action segments met their terminal criteria, with 4 physical handoffs. The re-run included 12 selected/held CUDA directions. | [Requests, readbacks and margins](../final/points.csv) · [Directions](../final/paired.json) · [Action manifest](../../actions.json) |
| Visual evidence | 28 individual chart PNGs and 9 task frames reproduced with identical file bytes. Chromium exercised the page at desktop and phone sizes, decoded each chart and action frame, and followed the sample ledger and local links. | [Reproduction hashes](media-reproduction.json) · [Browser receipts](visual/browser.json) |

The restore uses the caller's row order for state and optional observations, including nested dictionaries. It verifies checkpoint identity and row bindings before writing, then requires a fresh native-success step for a connected donor.

18/18 native snapshots matched the main checkout including task state. [Native main readouts](main-native.json) · [Per-case comparison](parity.json)

## Source and test review

The source inventory covers 403 changed paths through the tested revision. It records Python definitions and line spans, structured text, decoded images, arrays, archive CRCs and PDF page trees. The source walk followed registration, sampling, request conversion, indexed reset, actor and task-state writes, success evaluation, physical receiver checks, replay exits and presentation data. The family and combined checkouts each ran the 57 named family tests. The integrated registry covered 30 profile IDs, 11 native registrations and 12 mixed-family refusals. [Code paths and acceptance criteria](source-review.md) · [Source inventory](source.json) · [Registry](registry.json) · [Program sources](../../../../../../tools/variation/position_profiles) · [Earlier task-specific review](../final/README.md)

This revision reran the source-point ledger, geometric separation checks, action tapes, accepted and refused transfers where applicable, single-scene overview entries and indexed scene isolation. The summary lists hashes of the newly measured files that match the archived receipts. New measurements and earlier controls retain their respective revisions. [Compared file bytes](summary.json) · [Assets used for this run](assets.json) · [Method and standards](../../../REVIEW_METHOD.md)

## Reproduction

Run from the repository root with the family robot and task assets. The rendering commands and indexed resets use the SDK recorded under their respective campaigns. The repository-only delivery verifier uses Python and Pillow. Each three-scene case selects scenes 0 and 2 and takes a snapshot of scene 1 before restoring. The handoff controls run on one PhysX CPU scene per stage.

```bash
python -m tools.variation.position_profiles furniture wide overview --headless --seed 17
python -m tools.variation.position_profiles.verify_boundaries furniture ./point-review
python -m tools.variation.position_profiles.verify_restore_rows furniture ./three-scenes.json
python -m tools.variation.position_profiles.verify_checkpoint_inputs furniture ./checkpoint-inputs.json
python -m tools.variation.position_profiles.verify_flat_state furniture ./flat-state.json
python -m tools.variation.position_profiles.compare_steps furniture ./fingerprints.json
python -m tools.variation.position_profiles.replay furniture rectangular --case representative
python docs/variation/position_profiles/verify_delivery.py furniture
```

For the pre-fix order control run the current `verify_restore_rows.py` against the previous PR source with `--baseline --first-stage`. For the serialization controls run the current `verify_checkpoint_inputs.py` against its first checkpoint implementation. For flat-state controls run the current `verify_flat_state.py` against the intermediate decoder. Set `PYTHONPATH` to the checkout under test when invoking an external probe. The main-only probe uses the tested checkout's measurement helper as a secondary import path and checks the originating task modules. [Probe and source](reproduce/native_steps.py) · [Control revisions](before/README.md)

The closing simulation pass at `a54b71b272c5` repeated the point ledger and geometry, the three-environment CUDA matrix and the family-specific regression. The four resulting files matched the archived bytes. [Repeat commands, source, SDK hashes and output comparisons](release-recheck.json)

The offline checker matches raw actor XYZ and orientation to the point table, checks the complete set of support margins and pair clearances, and follows the current desktop and phone links. Run `python docs/variation/position_profiles/verify_delivery_controls.py furniture` for the original samples and altered copies. [Control results](delivery-controls.json) · [Checker](../../../verify_delivery.py)

The packaged review was verified on Windows NTFS and on Linux with both Git line-ending settings. [Checkout versions, commands and receipts](platforms/README.md)

The operator sheet reserves 6 named rows and 12 applicable profile cases. Human trials on this revision total 0. Dennis or the designated reviewer owns the acceptance decision. [Operator worklist](../../operator_points.csv)
