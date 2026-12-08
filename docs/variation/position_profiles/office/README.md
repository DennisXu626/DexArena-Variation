# Office desk position variation

A single reset places the laptop, keyboard and mouse in world XY. Each device accepts independent centre coordinates in metres and yaw in degrees, from −30° through +30°. Mouse yaw is relative to the reversed native pose. The geometry check accounts for the lid sweep, visible controls, reach and the other devices.

| Device | Final X (mm) | Final Y (mm) | Regular short episodes |
|---|---:|---:|---:|
| Laptop | −120 to −55 | 310 to 390 | 65/65 |
| Keyboard | −240 to −190 | −270 to −120 | 80/80 |
| Mouse | −80 to 120 | −290 to −120 | 175/175 |

The close-neighbour runs reached native success in 45/45 episodes. Four continuous episodes open the lid with the right hand, type P-A-I-R-Enter with the left and click the left mouse button with the right. Each episode starts with both arms in the native Long scene. Open the review page in a browser to play the four full recordings. [Review page with both maps and four films](../../evidence/office_workspace/boundary-review/index.html) · [Evidence and reproduction](screen/README.md)

```bash
python -m tools.variation.position_profiles office wide overview --seed 17 --count 3 --headless
python -m tools.variation.position_profiles office rectangular Long --case minimum-gap --headless
python -m tools.variation.position_profiles.office_long_replay --case minimum-gap --output replay --video
```

The sampler checks the complete joint layout for both profiles. Rectangular limits apply to device centres. Each device's XY and yaw may also be specified together through the public `profile_layout` reset option. [Final bounds](../../../../tools/variation/position_profiles/office_rectangles.json) · [Operator cases](operator_points.csv)
