# Meal Preparation position variation v3 after VR corner review

> **本页为原 XY 位置范围及初态回读记录。** 新增的 T1 式“位置＋角度”候选、单独角度范围图及新旧对比图见 [MEAL_ANGLE_RANGE_V1.md](MEAL_ANGLE_RANGE_V1.md)。本页旧图、N0 alternative 历史记录和角点均保留。

The operator reported completing the VR testing round and supplied the revised spoon, bread, box, and tomato bounds below. The v3 result incorporates that feedback and the measured initial-pose checks. Testing covers selected corners in their reference layouts. Interior points, edge midpoints, arbitrary combinations, and dataset recording fidelity have no new validation claim here.

![Meal Preparation v2 and v3 position ranges](evidence/meal_vr_rectangle_v3/REGIONS_COMPARISON.png)

## Current bounds

Coordinates are centimetres. Box, plate, bread, and spoon use world XY. Tomato XY is relative to the box root and moves with it. Bounds describe object root positions. The task geometry, physics, success conditions, and native randomization are unchanged.

| Object and condition | v2 X | v3 X | v2 Y | v3 Y |
| --- | --- | --- | --- | --- |
| Box, N0 | -25 to -8 | -28 to 0 | 7.5 to 22 | 10.5 to 23.5 |
| Plate, N0 | -24 to 2 | -24 to 2 | -70 to -52 | -70 to -52 |
| Bread, T1 | -35 to -14 | -35 to 6 | -17 to -6 | -17 to -6 |
| Bread, N0 alternative | -35 to -14 | -35 to 6 | -13.5 to -11 | -13.5 to -11 |
| Spoon, N0 | -22 to 0 | -22 to 8 | -32.5 to -24.5 | -32.5 to -24.5 |
| Tomato, box-local | -6 to 6 | -3 to 3 | -6 to 6 | -3 to 3 |

The N0 anchor is box (-21, 8), plate (-10, -55), bread (-25, -12), spoon (-8.8, -26), and tomato-local (0, 0). T1 moves the box to (-21, 16) and spoon to (-8.8, -30.5), keeping the other anchor coordinates. Each CSV row specifies its complete layout. Long and applicable Short trials use those coordinates while preserving each Short task's native preceding-stage state.

## Corner changes and provenance

- Spoon corners 2 and 3 use X=8. Corners 1 and 4 are unchanged. The isolated appended X=10 trial is retained as an extra point, with its original result field.
- Bread corners 2 and 3 use X=6 in both T1 and the N0 alternative. Applying this change to both layouts is the implementation interpretation of the operator's bread feedback. Their Y intervals remain separate.
- Box corners use the operator's four appended `box_corner_*_new` points as the X basis, -28 and 0. Corners 1 and 2 move from Y=7.5 to Y=10.5. Corners 3 and 4 move from Y=35 to Y=23.5, subtracting half the nominal 23 cm side, 11.5 cm. This preserves a rectangle. The measured exterior collision span is 24.15 cm, so its half-width is 12.075 cm. This version uses the nominal side-length interpretation of the requested subtraction.
- Tomato local X and Y each change from +/-6 to +/-3. The width halves on both axes and the area becomes one quarter. This interprets the operator's final local-Y wording as -3 to +3.
- Plate corners and the N0/T1 reference rows are unchanged.

[The v2 operator CSV](evidence/meal_vr_rectangle_v2/VR_CORNERS.csv) preserves the pre-change snapshot. [The v3 CSV](evidence/meal_vr_rectangle_v3/VR_CORNERS.csv) contains 32 rows, including the six appended trial rows. Four appended box rows carry the operator-entered `success` result. The 14 changed canonical corner rows retain `not_tested` because the adjusted coordinates do not have new row-level VR records. The operator's completed test report is the source of the range revision, and has no per-attempt video or trajectory attached to this PR.

## Measured validation

The saved CPU checks were run on 2026-12-21 in the isolated PR61 workspace, with seed 7, PhysX CPU, and the existing CSV trial launcher. The final CSV values match their saved request rows. Each job includes three initial-pose readbacks.

| Entry point | Matching jobs / requested jobs | Matching readbacks / recorded readbacks |
| --- | --- | --- |
| OpenLunchBox | 4 / 4 | 12 / 12 |
| PlaceBread | 8 / 8 | 24 / 24 |
| ScoopTomato | 10 / 10 | 30 / 30 |
| Long | 14 / 14 | 42 / 42 |
| Total | 36 / 36 | 108 / 108 |

[RESET_READBACKS.json](evidence/meal_vr_rectangle_v3/RESET_READBACKS.json) contains the request rows, source hashes, measured poses, and errors extracted from those runs. Verify the published evidence against the CSV and task sources with the following command.

```bash
python3 tools/variation/verify_meal_v3_evidence.py
```

The original simulation command was `python3 .local/verification/v3/check_changes.py` in the private VR workspace. It dispatched `bash scripts/meal_preparation_position_variation.sh check STAGE --point ID` for each changed row and applicable task. The workstation launcher and private runtime remain local to that workspace. The published verifier audits saved readbacks and performs no simulation or task-completion test.

The PR title's VR validation refers to the operator-reported corner-testing round. CPU pose checks establish that the requested coordinates reached the simulator. They do not establish robotic reachability, continuous-domain success, or successful recording.

## Resized fruit

The Long task loads RoboCasa `tomato_2`. Its final build includes `TOMATO_SIZE_FACTOR = 0.6`. The saved seed-7 measurement gave a collision AABB of approximately **4.18335 x 4.18316 x 3.73943 cm**, also observed in the sampled ScoopTomato reset. The source's nominal 68 mm description predates the final 0.6 size factor. `APPLE_RADIUS` is a task-threshold constant.

## Reproduce the comparison

```bash
python tools/variation/plot_meal_vr_rectangle_v3.py
```

The plot reads the two CSVs and writes PNG and SVG comparisons using Matplotlib. Gray dashed lines show the original v2 canonical bounds. Green diamonds show the four operator-appended box points. The X=10 spoon trial is a separate point. Historical v2 plots and their frozen geometry evidence remain under `meal_vr_rectangle_v2`.
