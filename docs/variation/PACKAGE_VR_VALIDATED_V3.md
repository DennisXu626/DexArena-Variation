# Package Opening: VR-supported pose ranges and inscribed rectangles

> **XY-only historical range and operator record.** The published XY rectangles use zero native yaw randomization; separate N0 single-point yaw quick checks remain documented below. The new position-plus-yaw candidate, its standalone angle figure, and an old/new comparison are in [PACKAGE_ANGLE_RANGE_V1.md](PACKAGE_ANGLE_RANGE_V1.md). This page and its existing figures remain the XY version.

The enlarged plate rectangle proposed in PR58 contains layouts where the operator could lift the apple but could not complete placement. This update retains the operator-supported envelope, extracts its maximum-area axis-aligned rectangle, and preserves successful, failed, drop-only and unreported cases for future teleoperation work.

This is an evidence and parameter handoff. Task initialization defaults, teleop entrypoints, physics, assets, controllers, success predicates and the training sampler are unchanged.

## Range handoff

All values in this table are **cm**. Box and plate use absolute world XY; apple uses box-root local XY. The JSON files use **m**. Native heights are retained.

| Object | Largest retained envelope from this campaign | Maximum-area axis-aligned rectangle | Rectangle area |
|---|---|---|---:|
| Box | X `[-27,-7]`, Y `[-32,-11]` | Same bounds | 420 cm2 |
| Plate | `(-29,23) -> (3,23) -> (-5,39) -> (-29,45)` | X `[-29,-5]`, Y `[23,39]` | 384 cm2 |
| Apple local | X `[-3.5,4.5]`, Y `[-4.5,4.5]` | Same bounds | 72 cm2 |

The plate polygon has area 520 cm2. Its rectangle is a maximum **within this supplied polygon**, with zero additional inward margin. It is not an outer bounding box. The two newly formed rectangle corners, `(-29,39)` and `(-5,23)`, were not separate VR cases; the rectangle is a geometric extraction from the finite-test-supported envelope.

The baseline remains box `(-17.5,-14)`, plate `(-17.5,32)`, apple local `(0,0)`. These values already include the mobile-layout offset; do not apply the historical `(8,8)` cm layout again.

![Chinese range comparison](evidence/package_vr_validated_v3/01_RANGES_ZH.png)

Machine-readable parameters: [REGIONS.json](evidence/package_vr_validated_v3/REGIONS.json).

## Original position variation and proposal history

The following is read from the tested PR58 source at `ec92651b623e6f0e5efac560fdb025f6fe7cd1f1`. It is configuration evidence, not an empirical sampling histogram.

| Object | Original native distribution for the tested mobile robot layout |
|---|---|
| Box | N0 plus uniform XY half-range `(3,3)` cm: X `[-20.5,-14.5]`, Y `[-17,-11]` |
| Plate | N0 plus uniform XY half-range `(2,2)` cm: X `[-19.5,-15.5]`, Y `[30,34]` |
| Apple local | Fixed `(0,0)`; the apple follows box translation, without independent local XY variation |

Native yaw randomization is zero. The earlier v1 finite-simulation polygons and the larger v2 exploration rectangles are archived separately from this operator campaign; they are not relabeled as new VR results.

![Chinese proposal history](evidence/package_vr_validated_v3/03_LEGACY_COMPARISON_ZH.png)

Source values and archived shapes: [LEGACY_BASELINES.json](evidence/package_vr_validated_v3/LEGACY_BASELINES.json).

## Point history and outcome definitions

The canonical history has **50 task-and-point entries**, with **36 explicit operator outcomes**:

| Classification | Count | Meaning |
|---|---:|---|
| `operator_strict_pass` | 31 | Requested task completion was reported without an elevated-drop caveat |
| `operator_failed` | 4 | The operator did not complete the requested task at the fixed layout |
| `operator_drop_only` | 1 | Completion required elevated release; controlled placement was not achieved |
| `not_reported` | 14 | No explicit valid task outcome was supplied |

These are unique point classifications, not attempt counts or a success rate. Outcomes are operator reports, not independently audited native-success recordings. An unreported case is not automatically a failure or an untested case. `stage + point_id` is the key: an OpenPackage success does not establish an ExtractApple or Long success at the same point ID.

The orange drop-only point remains recorded as reported task completion, while being excluded from the controlled-placement envelope. No environment predicate or release-height threshold was changed to implement that distinction.

![Chinese single-variable point history](evidence/package_vr_validated_v3/02_TEST_HISTORY_ZH.png)

The plotted labels are `plot_id` indices. Use the full `stage` and `point_id` columns in [VR_TEST_HISTORY.csv](evidence/package_vr_validated_v3/VR_TEST_HISTORY.csv) when reproducing a case. The CSV contains explicit XY, box yaw, apple-relative yaw, loaded-object flags, seed, report provenance, quality notes and audit status.

| History stage | Tested source environment | Scene and robot |
|---|---|---|
| `open` | `PackageOpeningOpenPackage-Sharpa-v1` | Closed box only; dual Sharpa arms |
| `extract` | `PackageOpeningExtractApple-Sharpa-v1` | Open box, apple and plate; right Sharpa arm |
| `long` | `PackageOpeningLong-Sharpa-v1` | Closed box, apple and plate; dual Sharpa arms |

The calibrated robot UIDs are recorded in `REGIONS.json`. This campaign used MANUS finger input and Quest-controller wrist tracking. Machine-specific launchers, wrist calibration and SDK installations are not part of the release bundle.

### Failed and marginal cases retained for future work

| Stage and point | Plate XY (cm) | Historical report |
|---|---|---|
| ExtractApple `plate_corner_3` | `(3,45)` | Apple could be lifted; distant placement could not be completed |
| ExtractApple `J2` | `(3,45)` | Non-completion mainly attributed to distant plate; box `(-7,-32)` |
| ExtractApple `J3` | `(3,45)` | Non-completion mainly attributed to distant plate; box `(-27,-32)`, apple local `(-3.5,-4.5)` |
| ExtractApple `plate_right_y39` | `(3,39)` | Placement still could not be completed; operator confirmed normal view and wrist tracking |
| ExtractApple `plate_reach_x3_y31` | `(3,31)` | Completed only via elevated release; controlled placement was not achieved |

The perceived remaining distance of roughly one plate radius at `(3,39)` is a subjective operator estimate, not a measured TCP shortfall or a hard kinematic boundary.

A startup VR view issue at `plate_top_xneg1` is recorded in its note and does not count as a physical feasibility failure. No later valid task outcome for that point was supplied.

## Closing checks reported successful

The operator subsequently reported **6/6 closing cases** successful:

| Stage | Point | Box XY | Plate XY | Apple local XY |
|---|---|---|---|---|
| ExtractApple | `close_plate_edge_1` | `(-17.5,-14)` | `(-1,31)` | `(0,0)` |
| ExtractApple | `close_plate_edge_2` | `(-17.5,-14)` | `(-17,42)` | `(0,0)` |
| Long | `N0` | `(-17.5,-14)` | `(-17.5,32)` | `(0,0)` |
| Long | `J1` | `(-17.5,-11)` | `(-17.5,23)` | `(0,0)` |
| Long | `close_long_reach` | `(-7,-32)` | `(-5,39)` | `(4.5,-4.5)` |
| Long | `close_long_transfer` | `(-7,-32)` | `(-29,45)` | `(4.5,-4.5)` |

The two new extraction cases are midpoints of the retained polygon's two cut edges. Long begins from the native closed-box state and continuously includes opening, retreat, extraction and placement; it does not restore a post-opening state. The old failed J2/J3 reports are preserved under their original IDs and stages.

![Chinese joint-layout history](evidence/package_vr_validated_v3/04_JOINT_HISTORY_ZH.png)

## N0 yaw quick checks

The operator also reported **4/4 yaw quick cases** successful:

| Point | Stage | Box world yaw | Apple yaw relative to box |
|---|---|---:|---:|
| `yaw_box_pos30` | OpenPackage | +30 deg | 0 deg requested; apple not loaded |
| `yaw_box_neg30` | OpenPackage | -30 deg | 0 deg requested; apple not loaded |
| `yaw_apple_pos30` | ExtractApple | 0 deg | +30 deg |
| `yaw_apple_neg30` | ExtractApple | 0 deg | -30 deg |

Positions remain N0 and heights remain native. Positive yaw is counterclockwise around +Z when viewed from above. Apple-relative yaw changes the apple's own orientation, not its centre position; apple world yaw is box yaw plus apple-relative yaw. Plate yaw remains zero.

![Chinese yaw quick checks](evidence/package_vr_validated_v3/05_YAW_QUICK_ZH.png)

These endpoint checks do not establish arbitrary XY/yaw combinations or Long with yaw variation. The tested source intentionally keeps native fixed-root box yaw randomization at zero because of its documented restore-precision constraint. This evidence update does not change that default or certify recording restoration at nonzero box yaw.

## Geometry certificate and evidence checks

The maximum plate rectangle was checked with the existing independent convex log-area optimizer and an exact rational KKT certificate. In cm, the polygon is described by:

```text
x >= -29
y >= 23
2*x + y <= 29
x + 4*y <= 151
```

The optimum is X `[-29,-5]`, Y `[23,39]`. The box and apple envelopes are already rectangles. See [MAX_RECTANGLE_CERTIFICATE.json](evidence/package_vr_validated_v3/MAX_RECTANGLE_CERTIFICATE.json).

Re-run the report checks without a VR runtime or simulator:

```bash
python tools/variation/report_package_vr_validation.py --verify-only --output /tmp/package-vr-v3-check
```

The check prints denominators: 50/50 history entries, 3/3 rectangle optimizations, 36/36 saved initial-pose readbacks, 6/6 closing report references, 4/4 yaw report references, and 5/5 failed or drop-only cases outside the retained plate polygon. These measure evidence consistency, initial poses and geometry. They are not new task-success trials or recording-fidelity measurements.

To regenerate the Chinese figures, a Chinese-capable system font is required:

```bash
python tools/variation/report_package_vr_validation.py --output /tmp/package-vr-v3-figures
```

The five-page [Chinese review PDF](evidence/package_vr_validated_v3/PACKAGE_VR_REVIEW_ZH.pdf) combines the range, historical-point, proposal-history, joint-layout and yaw figures.

## Remaining scope boundaries

- The envelope is the largest retained region from this finite campaign, not a measured global physical maximum or a continuous proof.
- Selected Long combinations were checked; the independent Cartesian product of box, plate, apple and yaw ranges was not exhaustively validated.
- Plate Y below 23 cm remains separate exploration because the original box-lid sweep clearance depends on box position.
- Attempt-level statistics, independent native-success audits, replay success and recording fidelity are not supplied by these operator reports.
- This PR exports range parameters and historical evidence without activating a training sampler.
