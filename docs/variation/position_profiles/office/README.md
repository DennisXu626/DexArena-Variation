# Office desk position profiles

Current state and handoff verification ran at `f74607eff449`. 60/60 three-scene restores passed and 66/66 reset/hold snapshots matched the previous reviewed behaviour. [Current engineering review](verification/restore/README.md)

Each heading uses its own frozen 300-step tape at X = 180 mm, seed 17. Removing the last 12 commands challenges each previously successful point independently. Four of ten outer-edge tapes reached terminal native success. Six sampled placements remain open action cases. These ten trials measure these commands at one seed. [Boundary and action evidence](verification/final/README.md) · [Interactive review](../../evidence/office_workspace/boundary-review/index.html) · [Method](../REVIEW_METHOD.md)

The laptop, keyboard and mouse are present together. OpenLaptop uses the right hand, TypeKeys uses the left and ClickMouse uses the right. Each stage starts independently with its own native task and device state.

| Device | Rectangular centre domain in world mm | Wide domain |
| --- | --- | --- |
| Laptop | X −85 to 145, Y −246 to −135 | The same core plus an opening-only strip at X 145 to 180, with regular neighbours and an evidenced heading of −30 or +30 degrees. |
| Keyboard | X −240 to −60, Y 355 to 777 | Same supported rectangle. The other devices can vary simultaneously in the core. |
| Mouse | X −335 to −109, Y −792 to −575 | Same supported rectangle. Mouse yaw is relative to its native reversed orientation. |

The core samples each device independently with continuous relative yaw from −30 to +30 degrees, then screens the rotated footprints, the laptop lid sweep and table support. For the outer strip use `component=outer`, `laptop_uv` and `laptop_yaw_deg`. The archived votes support the two nonzero extreme headings with regular neighbours. The fixed zero heading in this strip is rejected. TypeKeys holds its marker over the target key while the keyboard translates or turns. The paired GPU check compares the held row's marker, device states, joint targets and RGB cameras.

At X = 180 mm the original regular-neighbour edge groups recorded 5/5 positive votes at each of −30 and +30 degrees, and 0/5 at zero degrees. A retargeted Linux opening trace completed 0/20 outer-edge attempts across five Y positions and two headings. Following the hinge arc with the fingertip at Y = −190.5 mm and seed 17 gave a full native opening and hold in both headings. The bundled `outer-plus` and `outer-minus` traces first succeeded at steps 296 and 297. These two fixed points are also named in the hardware worklist.

```bash
python -m tools.variation.position_profiles office rectangular TypeKeys --case keyboard-corner --headless
python -m tools.variation.position_profiles office wide OpenLaptop --case outer-plus --headless
python -m tools.variation.position_profiles.replay office wide
python -m tools.variation.position_profiles.replay office wide --case outer-plus
python -m tools.variation.position_profiles.replay office wide --case outer-minus
```

[Original per-edge votes and independent stages](../../evidence/office_workspace/boundary-review/README.md) · [Usage and operator commands](../../../../tools/variation/position_profiles/README.md) · [Initial profile campaign](machine.json) · [Human review points](operator_points.csv)

![Device centres and projected wide samples](ranges.png)

![Rendered three-device tables](overview.png)
