# Nut and bolt position profiles

Current state and handoff verification ran at `cc89ca43a0bc`. 60/60 three-scene restores passed and 66/66 reset/hold snapshots matched the previous reviewed behaviour. [Current engineering review](verification/restore/README.md)

The receiver checks the bolt's measured lock, the loose nut's bottom ring and motion, or the engaged nut's position on the axis. A settled boundary preset includes its small measured XY drift. Physical restore matched in 9/9 cases. Strict whole-state equality was 0/9 after rebasing the fresh episode clock. Same-frame rereads and the next physical step have their own counter measurements. [Boundary and action evidence](verification/final/README.md) · [Interactive review](../../evidence/nut_bolt_workspace/boundary-review/index.html) · [Method](../REVIEW_METHOD.md)

The left hand picks up and releases the bolt upright. The right hand seats the loose nut on the locked axis and then turns the engaged nut. The overview shows a loose bolt, a loose nut and a separate upright assembly at the receiving position.

| Object or frame | Rectangular centre domain in world mm | Wide domain |
| --- | --- | --- |
| Lying bolt | X −362 to −184, Y −566 to 1014, yaw −30 to 30 degrees | Same supported and boundary-reviewed lying-bolt rectangle. |
| Free nut | X −85 to 161, Y −425 to −119, initial pick yaw −30 to 30 degrees | Same loose-nut rectangle. SeatNut obtains the recorded nut orientation and velocities from its donor. |
| Locked bolt and assembly axis | X −171 to −69, Y −54 to 56 | Centre (−120, 0), radius 76 after subtracting the hex head's support radius. An out-of-disc corner of the bounding box is rejected. |

PickBolt uses its native painted placement region and native lock predicate. SeatNut and TurnNut sample the receiving axis in the profile domain. The live handoff checks the measured lock against that domain. `donor_index` fixes the receiving-state template. The actual seated root yaw, free nut height, quaternion and velocities or threaded joint angle are recorded. `component=recorded` and `preset=boundary` restore a published independent short-task preset, including the sub-millimetre displacement of a settled free nut from its spawn rectangle.

`pick.unwrapped.transfer_to(seat)` and `seat.unwrapped.transfer_to(turn)` carry the measured lock, object poses and velocities, and the engaged joint into the native receiving arm's start. Stage-local phase and success clocks start in the receiver. For a GPU pair, use the Nut-specific SAPIEN build with indexed writeback, lock synchronization and batched visibility.

The independent SeatNut boundary preset restores the original free nut near (160.94, −425.32) mm and the locked bolt near (−135.09, −12.39) mm. The Windows evidence includes 685 state frames and identifies its commands by path and SHA-256. None of the 33 published NPZ files and NPZ entries inside the PR's ZIP archives matched that command hash.

The bundled Linux `recorded-boundary` case starts at this same public preset and seed 717. The right fingers draw the loose nut closer before pickup. The hand then lifts the nut, brings it to the locked axis and releases it. On the original task and on both profiles, the pre-engagement lift reached 119.50 mm, bolt displacement was 0 mm, the geometric check first passed at step 553 and native success at step 555 of 560. The independent boundary has its own commands alongside the representative three-stage sequence. During human review, record whether repositioning is necessary and whether a normal grasp permits a stable release.

```bash
python -m tools.variation.position_profiles nut_bolt rectangular SeatNut --case recorded-boundary --headless
python -m tools.variation.position_profiles nut_bolt wide TurnNut --case axis-rim --headless
python -m tools.variation.position_profiles.replay nut_bolt rectangular
python -m tools.variation.position_profiles.replay nut_bolt rectangular --case recorded-boundary
```

[Original public receiving states and Windows controls](../../evidence/nut_bolt_workspace/boundary-review/followup/README.md) · [Usage and operator commands](../../../../tools/variation/position_profiles/README.md) · [Initial profile campaign](machine.json) · [Human review points](operator_points.csv)

![Free objects and receiving-axis domains](ranges.png)

![Rendered loose and assembled objects](overview.png)
