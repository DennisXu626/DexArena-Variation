# Meal Preparation XY candidate rectangles v2

This is the historical proposal dated 2026-12-11. The current operator-reviewed ranges and validation evidence are in [the v3 report](MEAL_POSITION_VR_RECTANGLE_V3.md). The v2 records below retain their original candidate status and geometry assumptions.

## Historical candidate bounds

Units are centimetres. These are object-root position domains. Box, plate, bread, and spoon use world XY. Tomato uses box-root-local XY and translates with the box at its fixed native yaw. JSON coordinates use metres. Native orientations and heights are retained.

| Object | Prior X / Y envelope | v2 X | v2 Y | Width x height | Area / prior polygon | Condition |
| --- | --- | --- | --- | --- | --- | --- |
| Box | -24 to -12 / 8 to 15.5 | -25 to -8 | 7.5 to 22 | 17 x 14.5 | 2.74 | N0 |
| Plate | -22.5 to -2.5 / -65 to -54 | -24 to 2 | -70 to -52 | 26 x 18 | 2.13 | N0 |
| Bread | -34 to -19 / -13 to -11 | -35 to -14 | -17 to -6 | 21 x 11 | 7.70 | T1 |
| Spoon | -18.8 to -3.8 / -32 to -25.5 | -22 to 0 | -32.5 to -24.5 | 22 x 8 | 2.01 | N0 |
| Tomato local | -5 to 5 / -2.5 to 5 | -6 to 6 | -6 to 6 | 12 x 12 | 1.92 | N0 |

Area ratios compare actual polygon areas. The candidate rectangles had no VR completion evidence when proposed. Prior success evidence does not transfer to the added corners or changed reference layouts.

![Historical v2 region comparison](evidence/meal_vr_rectangle_v2/REGIONS_COMPARISON.png)

## Reference layouts

N0 uses box (-21, 8), plate (-10, -55), bread (-25, -12), spoon (-8.8, -26), and tomato-local (0, 0). The larger bread rectangle uses T1, moving the box to (-21, 16) and spoon to (-8.8, -30.5). Other anchor positions remain the same. The N0 bread alternative uses X=-35 to -14 and Y=-13.5 to -11.

![Historical world overview](evidence/meal_vr_rectangle_v2/WORLD_OVERVIEW.png)

The bread layout accounts for initial object envelopes that could overlap when the wider bread Y interval is used with N0. Each rectangle has its own reference layout and cannot be combined arbitrarily with the others. The tomato domain moves with the box.

![Bread reference layouts](evidence/meal_vr_rectangle_v2/BREAD_LAYOUT_CONDITION.png)

These figures show initial axis-aligned body envelopes. Lid sweep, robot collision, reachability, grasp space, visibility, and dynamic stability require separate measurements.

## Historical evidence

The frozen prior records reference `00cc8e0469207afa03e49981fa65aa5cb2d144fe`, Sharpa, one environment, PhysX CPU, seed 7, and disabled initial-position noise. They report 201 Short replay checks across 123 points and 52 representative Long replay checks. Their denominators describe checks, which may reuse layouts. Successful stored-control replay provides finite-point evidence. It does not establish continuous-domain success or a common policy.

The earlier combined-layout study recorded 2 successful Long replays out of 9 layouts. The remaining 7 were unsolved in that study. The v2 proposal did not rerun those trajectories. Its geometry calculations use the saved cooked collision bounds in the source snapshot.

| Domain / condition | Minimum table margin (cm) | Minimum external 3D AABB separation (cm) |
| --- | --- | --- |
| Box / N0 | 2.50 | 1.80 |
| Plate / N0 | 3.03 | 2.30 |
| Bread / T1 | 2.45 | 2.49 |
| Spoon / N0 | 2.15 | 1.49 |
| Tomato local / N0 | 6.50 | 2.30 |

The historical tomato XY wall clearance was approximately 2.26 cm. The experimental layout hook limited local coordinates to +/-6.35 cm. This initial XY geometry check does not establish the native settled `ball_in_box` flag or closed-lid 3D clearance. The older five-angle lid diagnostic includes angles beyond the actual joint limits and cannot serve as continuous-sweep evidence. The initial closed-state calculation uses its first angle, about 0.06 radians.

## Historical checklist and current workflow

[VR_POINTS.csv](evidence/meal_vr_rectangle_v2/VR_POINTS.csv) preserves the original 51-layout proposal, including references, corners, edge midpoints, and centers. The current operator workflow uses corners only. Its editable records and additional user points are captured in [the v2 corner snapshot](evidence/meal_vr_rectangle_v2/VR_CORNERS.csv) and [the current v3 CSV](evidence/meal_vr_rectangle_v3/VR_CORNERS.csv).

Short tasks preserve their native preceding-stage states. ScoopTomato starts with bread on the plate. OpenLunchBox uses its simplified scene. Long requires the continuous sequence with no intermediate object reset. Each observation should identify point ID, layout condition, task, outcome, earliest failure stage, and any video or trajectory reference.

## Sources and reproduction

- [VR_RECTANGLES.json](evidence/meal_vr_rectangle_v2/VR_RECTANGLES.json) contains the historical metre-coordinate domains and geometry diagnostics.
- [SOURCE_SNAPSHOT.json](evidence/meal_vr_rectangle_v2/SOURCE_SNAPSHOT.json) preserves prior regions, points, initialization geometry, replay counts, and source hashes.
- Run `python tools/variation/design_meal_vr_rectangle_v2.py` for the historical geometry checks and comparison plots using NumPy and Matplotlib.
- Run `python tools/variation/plot_meal_vr_world_overview.py` for the historical world overview.

The v2 proposal changed documentation and review tools. It did not change task physics, initialization, success conditions, or RL sampling.
