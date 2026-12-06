# Furniture assembly position profiles

Current state and handoff verification ran at `3db74feaafb2`. 60/60 three-scene restores passed and 66/66 reset/hold snapshots matched the previous reviewed behaviour. [Current engineering review](verification/restore/README.md)

Transfer checks the actual loose rail before insertion and the seated rail before fastening. The source can meet its native condition while the receiving pose is refused. The rail can transfer near the edge when its entire footprint fits. On the same supported web, turning the wing 90° produced 12.035 mm of overhang at the table and 11.999 mm of overlap beside the panel. The three-stage tape covers its named request. [Boundary and action evidence](verification/final/README.md) · [Interactive review](../../evidence/furniture_workspace/boundary-review/index.html) · [Method](../REVIEW_METHOD.md)

The left hand takes the panel from the rack and lays it flat. The right hand inserts the loose cross-slot rail, then turns the wing screw in the fastening stage. The overview places the rack and upright panel, a loose wing rail, a separate cross-slot rail and a seated panel with its wing rail on one table. The additional parts in the overview illustrate different stages.

| Object or frame | Rectangular centre domain in world mm | Wide addition or condition |
| --- | --- | --- |
| Rack and upright panel | X −195 to 35, Y 225 to 670, yaw −30 to 30 degrees | Original screened rack cells at their own headings. The panel moves with the rack. |
| Loose rail | X −270 to −25, Y −695 to −300, yaw −30 to 30 degrees | In the insert cells, `rail_local_uv` samples the rail offset in the panel frame with its cell heading. |
| Flat receiving panel | Centre (−130, −60), half extents (24.84, 17.55), yaw −7 to 7 degrees | At zero yaw the half extents are (35, 40). At other headings subtract the rotated 380 × 190 mm panel footprint from the 450 × 270 mm painted zone. Empty intersections reject. |
| Fastener | Inherits the rail frame | The insert model carries a cross-slot head. The fastening model carries a wing head with its native joint and resistance. |

`component=table` selects the shared table boxes. `wide` can also draw `component=native_cell` with a stage-specific `cell` index. The laying task uses the native flat, released and static panel result. Physical handoff checks the signed heading and centre against the receiver separately. Use `assembly_uv`, `assembly_yaw_deg`, `insert_rail_uv` and `insert_rail_yaw_deg` to fix the additional overview roles. Overlapping display rails are rejected.

The original wide cell catalogues contain 261 rack, 5,459 insert and 79 fasten cells. Their candidate projections in mm span X [−200, −56], Y [178, 274] for the rack and X [−84, 84], Y [−297, −129] for the loose rail in the panel frame. Each insert cell couples its rail to a specific panel position and heading. Check the resolved cell bounds and the resulting world poses in the reset receipt.

For physical transfer, call `lay.unwrapped.transfer_to(insert)` and `insert.unwrapped.transfer_to(fasten)` after native success on a single CPU scene, before stepping the receiver. The transfer carries the measured rack, panel and rail frames and the common free-rail root velocity on leaving the lay stage. The receiver starts with its own arm, screw mechanism and joint. `handoff.channels_max_abs_error` measures the applied channels. The `far` replay case starts directly at rail XY (−130, −354) mm, then plays a Linux-retargeted grasp and insertion. The original Windows and Linux control attempts remain in the boundary evidence and machine report.

On the measured Linux independent far replay, grasp, lift, seating and native success first occurred at steps 126, 180, 460 and 465. The original far commands grasped and lifted at the same steps on the original Linux entry but finished without seating. The Windows source reports success at step 511. For hardware review, watch the last axial push and release separately.

```bash
python -m tools.variation.position_profiles furniture wide overview
python -m tools.variation.position_profiles furniture rectangular InsertRail --case far --headless
python -m tools.variation.position_profiles.replay furniture rectangular --case far
```

[Previous PR boundary and action receipts](../../evidence/furniture_workspace/boundary-review/README.md) · [Usage and operator commands](../../../../tools/variation/position_profiles/README.md) · [Initial profile campaign](machine.json) · [Human review points](operator_points.csv)

![Centre domains and original PR catalogue](ranges.png)

![Rendered wide and rectangular tables](overview.png)
