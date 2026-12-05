# Cabinet & Pouring position variations

These two opt-in profiles cover the same four short tasks. Each also has a desktop overview that shows the closed cabinet, a capped shelf bottle, two tabletop bottles, a loose cap, a bowl, and the right arm together.

| | Wide | Rectangular |
| --- | --- | --- |
| Purpose | Exercise a larger, operator-reviewed manipulation workspace, including difficult cabinet placements and shelf reaches. Suitable for reachability review and broader training coverage. | Define repeatable coordinates for interpolation and extrapolation experiments. Train on a chosen interior interval, hold out another interval, and replay a point at a known seed. |
| Cabinet root | Samples the accepted tilted rectangle and adjacent triangle. Proposals are uniform in area before clearance screening. | Samples independent coordinates along the long and short edges of the accepted 72.78 cm by 19.00 cm tilted rectangle. The root domain covers 79.3% of the wide polygon's area. |
| Bottle on the second shelf | Samples the supported shelf and screens the right-hand extraction path for the current cabinet pose. | Finds a local rectangle of passing grid points for the current cabinet and arm pose, then screens the actual continuous point inside it. Shelf coordinates describe depth and lateral displacement. |
| Tabletop targets | Circular center regions. The tabletop bottle is drawn from the 16 cm support disc after subtracting the bottle's support radius. The loose-cap center radius is 10 cm and the bowl-center radius is 8 cm. | Inscribed world-aligned center squares. Side lengths are 18.90 cm for the bottle, 14.14 cm for the loose cap and 11.30 cm for the bowl. |

Both profiles use a signed world cabinet yaw from -15 to +15 degrees, limited at the handle boundary. The table set-down success region in pick is shared with the bottle initialization in cap and pour. The cap and bowl have separate regions. As in the individual tasks, cap placement still requires detachment, release and settling.

## Run a profile

Run from the DexArena-Variation root with the Cabinet & Pouring assets and the Sharpa simulation environment installed. These profiles are validated with one PhysX CPU environment. On the dependency branch, the open task uses the pre-grasp clearance model introduced in [PR #47](https://github.com/DennisXu626/DexArena-Variation/pull/47).

```bash
python -m tools.variation.cabinet_pouring wide overview --seed 17
python -m tools.variation.cabinet_pouring rectangular overview --seed 17
```

Run one command at a time. Press Space to resample the scene. In scenes with a cabinet, drag the Door slider or hold O / C to open or close it. Replace `overview` with a short stage or use `--headless` to print a layout without a viewer.

| Stage | Task |
| --- | --- |
| `open` | Open the closed cabinet with the left hand. |
| `pick` | Use the right hand to remove the capped bottle from the open cabinet and place it on the table. |
| `cap` | Unscrew the fixed tabletop bottle and place the released cap in its target. |
| `pour` | Pour the open bottle's contents into the bowl. |

## Sample and replay

```python
from contextlib import closing
import gymnasium as gym
from tools.variation.cabinet_pouring import register

with closing(gym.make(register("wide", "pick"), random_seed=123,
                      sim_backend="physx_cpu", reconfiguration_freq=0)) as env:
    env.reset(seed=17)
    print(env.unwrapped.cabinet_trial)

with closing(gym.make(register("rectangular", "pour"),
                      sim_backend="physx_cpu", reconfiguration_freq=0)) as env:
    _, info = env.reset(seed=17, options={"rectangle": {
        "bottle_uv": [0.5, 0.5], "bowl_uv": [1.0, 0.0],
    }})
    print(info["rectangle_layout"])
```

The wide cabinet and shelf sampler has a session seed (`random_seed`) as well as the environment reset seed. Set both to replay a cabinet pose. For a rectangular experiment, store the request, the reset seed and the returned layout. For example, train with cabinet `u` in [0, 0.8] and hold out (0.8, 1] along its long edge, while sampling `v` along the short edge. A shelf UV is relative to the rectangle for that particular pose. Some cabinet placements allow opening but have no screened shelf rectangle. Fixed requests then report the rejection, and random sampling can draw a different cabinet. Count rejections in coverage statistics. Details of the fixed-coordinate interface are in the [rectangle reference](../cabinet_rectangles/README.md).

Importing this package does not register a profile. Explicit registration adds a separate environment ID for the chosen task and profile. The default task IDs continue to select their existing initializations.
