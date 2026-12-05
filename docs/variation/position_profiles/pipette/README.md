# Pipette transfer position profiles

Northwest seed 1917 completed both stages with 602/602 and 738/738 guided frames. A measured out-of-guide frame now gives CLI exit 1 while retaining the true native aspiration result. [Current results, cases and limits](verification/README.md) · [Independent boundaries](verification/figures.md)

Both hands see five physical objects. The right hand takes the pipette from the stand, aspirates at the sample cup and returns it. The left hand then takes the parked pipette, dispenses into the racked tube and returns it. The tube inherits the rack offset. Liquid transfer is represented by the native plunger and six evaluator channels.

| Station | Rectangular centre domain in world mm | Orientation |
| --- | --- | --- |
| Pipette stand and parked pipette | X −341 to −149, Y −313 to −189 | Continuous stand heading 60 to 120 degrees in the native stage convention. |
| Sample cup | X −361 to −67, Y −31 to 50 | Native cup orientation. |
| Rack and test tube | X −350 to −29, Y 189 to 503 | Native rack orientation and assembled tube offset. |

`wide` also samples the intersection of the original six-dimensional long-task and both short-task route cells. These `joint_cell` proposals have original headings 78, 90 and 102 degrees and continuous offsets inside a single joint cell. `rectangular` always selects the shared station rectangles. A proposal must satisfy the physical stand-to-cup distance and a 20 mm inter-station clearance using the rotated stand, cup and rack outlines. The signed yaw in `layout` is the task's stand heading. The actual body quaternions are in `poses_xyz_wxyz`.

There are 7,272 common cells. Their projected extents in world mm before pair-clearance checks are X [−235, −105], Y [−215, −105] for the stand, X [−295, −85], Y [−65, 75] for the cup, and X [−295, −85], Y [165, 335] for the rack. Keep the six coordinates within the same recorded cell.

For consecutive manipulation, reset both stages to the same fixed world coordinates. After right-hand success, `aspirate.unwrapped.transfer_to(dispense)` transfers the actual object poses, velocities, pipette joint and six evaluator channels. The left arm keeps its native reset state. Inspect the donor's parked pose and release, tip entry, second press, tube retention and final return in the left stage. The original northwest test used stand (−341, −189), cup (−350, 50), rack (−350, 503) mm and 105 degrees. See the platform-specific receipts for that point and the separate bundled Linux action pair.

The 24 collision pieces of the tube rack span 137 mm including its feet. The guide measurement tracks the tilted tube's outer wall at both grid heights on every executed control frame. In each profile's representative replay, the tube remained within both guide openings for 505/505 right-hand frames and 506/506 left-hand frames. The native first successes were steps 501 and 506.

At the northwest point the original Windows commands at seed 1917 did not complete on the measured Linux entries. The bundled `northwest` replay uses 1917 for both native resets, including the operator sheet's original start. It sends five initial right-hand joint targets before the archived aspiration path and four initial left-hand targets before the revised dispense path. The receiver takes the actual parked pipette and evaluator state. The return path aligns the pipette axis with the stand. In both profiles aspiration first succeeded at step 444 and dispensing at step 729. The tube's outer wall stayed inside both guide openings for 602/602 and 738/738 frames respectively.

The `northwest-23-101` case repeats the same station layout with right seed 23 and left seed 101. The two stages first succeeded at steps 439 and 725. The tube remained in both openings for 597/597 and 734/734 frames.

```bash
python -m tools.variation.position_profiles pipette wide AspirateLiquid --case shared-cell --headless
python -m tools.variation.position_profiles pipette rectangular DispenseLiquid --case northwest --headless
python -m tools.variation.position_profiles.replay pipette rectangular
python -m tools.variation.position_profiles.replay pipette rectangular --case northwest
python -m tools.variation.position_profiles.replay pipette wide --case northwest-23-101
```

[Original northwest receipts and frozen Windows commands](../../evidence/pipette_workspace/boundary-review/followup/README.md) · [Usage and operator commands](../../../../tools/variation/position_profiles/README.md) · [Machine results](machine.json) · [Human review points](operator_points.csv)

![Three workstation centre domains](ranges.png)

![Rendered five-object tables](overview.png)
