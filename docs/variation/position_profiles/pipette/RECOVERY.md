# Pipette Transfer · resume from the stage release

> This archive describes the earlier stage. The [final ranges and review](final/README.md) retain the original rectangles and distinguish the manual trials from the offline left-arm estimate. The original CPU and CUDA checks are archived there.

## Preserved state

The approved [coarse certificate](screen/global-coarse/edge-coverage/reset-safe/certificate.json) supersedes an older stand range that intersected the left initial hand. The [reset checks](screen/global-coarse/edge-coverage/reset-safe/proof/review.json), 1 mm and 5 mm [cell masks](screen/global-coarse/edge-coverage/reset-safe/cells.npz) and [native obstruction witnesses](screen/global-coarse/edge-coverage/reset-safe/proof/replayed-obstructions.json.gz) identify the correction. Static reach, native support, the camera and hand clearance permit the retained bounds. Individual motion failures provide no evidence for removing an entire side. The [approval record](../../../../tasks/pipette_transfer/rectangular_changes.json) therefore remains at zero. Do not count the coarse reset correction as a fine inset.

The family owner retains the full local qualification branch at `e11019ca` before this stage package, including `screen/global-coarse/edge-coverage/reset-safe/active`, pilot comparisons and the prior controller revisions. The original ledger and pending measurements remain separate from these reset observations. Keep reviewed evidence at its tested identity. Retrieve the owner's frozen originals and job ledger before resuming physical work. Do not reconstruct missing motion records from the two screenshots.

## Recheck the package

Use the original task environment described in the [operator guide](README.md). Write fresh evidence outside the signed folder. The capture uses a separate shared camera and the native CPU simulation, one environment, no simulation steps.

```sh
python -m tools.variation.pipette_stage_snapshot --out pipette-recheck
python -m tools.variation.pipette_stage_snapshot --out pipette-recheck --frame
python -m unittest discover -s tests -p "test_pipette_stage.py"
python -m unittest discover -s tests -p "test_pipette_rectangular.py"
```

[Original readbacks](../../evidence/pipette_workspace/boundary-review/stage/resets.json) and [frame records](../../evidence/pipette_workspace/boundary-review/stage/frames.json) identify the tested source, SDK, simulation backend, camera, seeds and requests. The default unseeded draw may differ. Compare the explicit readings and seeded sequence. The static page can be rebuilt with `python -m tools.variation.pipette_stage_page` using NumPy, SciPy, Shapely and Matplotlib.

## Outstanding motion qualification

The family owner should reconcile completed and pending jobs before restarting. Match each original by full layout, start, seed, backend, controller and actual predecessor. A native event can occur with a suspended tool or an off-centre press. Inspect substeps, real support and actual handoff state independently. An unstarted dependent stage remains unresolved. Check the original lower-guide, crossbar, post and outer-hole difficulties first. Retain the tube allowance only while seated and without penetration.

The preserved protocol uses 208 short inputs and 104 groups per backend. Only the active rack scan pairs holes and headings (4/0°, 0/+30°, 2/−30°, 6/+15°, 8/−15°). This does not restrict normal operation. Both backends need all three locations of every group with valid transfers before motion release. Four distinct difficult dual-arm Long layouts still need complete paired runs after the short controls are frozen. No fresh CUDA run, paired partial reset, integrated appearance validation or Long motion acceptance is claimed by this package.
