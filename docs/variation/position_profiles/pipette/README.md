# Pipette transfer position profiles

Current state and handoff verification ran at `7f42b000e122`. 48/48 three-scene restores passed and 48/48 reset/hold snapshots matched the previous reviewed behaviour. [Current engineering review](verification/restore/README.md)

A direct transfer clips the tube collision wall to both guide slabs on the current frame. An upright offset of 2.35 mm fits. At 2.75 mm the wall extends 0.25 mm into the guide. The frozen replay checks every control frame. Northwest dispensing at seed 1917 stayed within the 20 µm contact allowance for 739/739 frames including reset. Strict zero-overlap was 23/739, with a maximum overlap of 7.32 µm. Reusing one scene for three aspiration attempts gave success, failure, success in native and both profiles. Earlier cross-seed aspiration was 5/8. [Boundary and action evidence](verification/final/README.md) · [Interactive review](../../evidence/pipette_workspace/boundary-review/index.html) · [Method](../REVIEW_METHOD.md)

Both hands see five physical objects. The right hand takes the pipette from the stand, aspirates at the sample cup and returns it. The left hand then takes the parked pipette, dispenses into the racked tube and returns it. The tube inherits the rack offset. Liquid transfer is represented by the native plunger and six evaluator channels.

| Station | Rectangular centre domain in world mm | Orientation |
| --- | --- | --- |
| Pipette stand and parked pipette | X −341 to −149, Y −313 to −189 | Continuous stand heading 60 to 120 degrees in the native stage convention. |
| Sample cup | X −361 to −67, Y −31 to 50 | Native cup orientation. |
| Rack and test tube | X −350 to −29, Y 189 to 503 | Native rack orientation and assembled tube offset. |

`wide` also samples the intersection of the original six-dimensional long-task and both short-task route cells. These `joint_cell` proposals have original headings 78, 90 and 102 degrees and continuous offsets inside a single joint cell. `rectangular` always selects the shared station rectangles. A proposal must satisfy the physical stand-to-cup distance and a 20 mm inter-station clearance using the rotated stand, cup and rack outlines. The signed yaw in `layout` is the task's stand heading. The actual body quaternions are in `poses_xyz_wxyz`.

There are 7,272 common cells. Their projected extents in world mm before pair-clearance checks are X [−235, −105], Y [−215, −105] for the stand, X [−295, −85], Y [−65, 75] for the cup, and X [−295, −85], Y [165, 335] for the rack. Keep the six coordinates within the same recorded cell.

For consecutive manipulation, reset both stages to the same fixed world coordinates. After right-hand success, `aspirate.unwrapped.transfer_to(dispense)` transfers the actual object poses, velocities, pipette joint and six evaluator channels. The left arm keeps its native reset state. Inspect the donor's parked pose and release, tip entry, second press, tube retention and final return in the left stage. The original northwest test used stand (−341, −189), cup (−350, 50), rack (−350, 503) mm and 105 degrees. See the platform-specific receipts for that point and the separate bundled Linux action pair.

The tube rack's 24 collision pieces span 137 mm including its feet. The runtime computes signed XY clearance for the actual tube wall at each of the two 6 mm guide slabs. The nominal 11 mm barrel and the collision wall, which reaches 11.5 mm, have separate readouts. Each action also records whether the axis spans both slabs. [Geometry, contact tolerance and control poses](verification/final/collision-guides.json)

At the northwest point the original Windows commands at seed 1917 did not complete on the measured Linux entries. The bundled `northwest` replay uses 1917 for both native resets, including the operator sheet's original start. It sends five initial right-hand joint targets before the archived aspiration path and four initial left-hand targets before the revised dispense path. The receiver takes the actual parked pipette and evaluator state. The return path aligns the pipette axis with the stand. In both profiles aspiration first succeeded at step 444 and dispensing at step 729. Counting reset, both profiles met the 20 µm contact allowance on 603/603 aspiration frames and 739/739 dispense frames. Strictly nonnegative clearance occurred on 457/603 and 23/739 frames, respectively. The worst dispense overlap measured 7.312 µm. [Frame counts and minima](verification/final/collision-guides.json)

The `northwest-23-101` case repeats the same station layout with right seed 23 and left seed 101. The two stages first succeeded at steps 439 and 725. Counting reset, all 598 aspiration and 735 dispense frames met the contact allowance in each profile. The trace retains the strict clearance counts as well.

```bash
python -m tools.variation.position_profiles pipette wide AspirateLiquid --case shared-cell --headless
python -m tools.variation.position_profiles pipette rectangular DispenseLiquid --case northwest --headless
python -m tools.variation.position_profiles.replay pipette rectangular
python -m tools.variation.position_profiles.replay pipette rectangular --case northwest
python -m tools.variation.position_profiles.replay pipette wide --case northwest-23-101
```

[Original northwest receipts and frozen Windows commands](../../evidence/pipette_workspace/boundary-review/followup/README.md) · [Usage and operator commands](../../../../tools/variation/position_profiles/README.md) · [Initial profile campaign](machine.json) · [Human review points](operator_points.csv)

![Three workstation centre domains](ranges.png)

![Rendered five-object tables](overview.png)
