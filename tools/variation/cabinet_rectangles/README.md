# Cabinet & Pouring rectangle variation

This optional package provides four short tasks and a simultaneous-object preview. Use the two profile directories installed under `tools/variation/` in DexArena-Variation. See the [profile guide](../cabinet_pouring/README.md) for the wide workspace and the comparison. The verified baseline is `7bed7d20532cdd4606867b6cedcc1034124e0b42`, including the native open-cabinet start-clearance tables, the Sharpa agents, and the Cabinet & Pouring assets. The verified runtime is single-scene PhysX CPU on Linux.

## Desktop preview

From the DexArena-Variation root, run the following with the simulation environment active.

```bash
python -m tools.variation.cabinet_rectangles overview
```

Press Space for one new layout. Drag the door slider or hold O / C to open or close it. The preview begins with a closed cabinet and contains a capped shelf bottle, two tabletop bottles, a separate loose cap, a bowl, and the right arm. For the corresponding short task, replace `overview` with `open`, `pick`, `cap`, or `pour`. For a reproducible headless sample, use the command below.

```bash
python -m tools.variation.cabinet_rectangles pour --headless --seed 0 --rectangle '{"bottle_uv":[0.5,0.5],"bowl_uv":[1,0]}'
```

## Sampling

The cabinet root is `origin + u * long_edge + v * short_edge` in world XY. The origin is (13, 71.4) cm. The 72.78 cm long edge and the 19 cm short edge are perpendicular. Their signed world components are in `layout.json`. The accepted triangle is used only to reproduce the previously validated handle envelope for limiting yaw. Cabinet roots use the rectangle. The requested world yaw is between -15 and +15 degrees, with zero parallel to the table. Handle clearance can limit the applied angle. The open stage checks the original left-arm start clearance.

Bottle, loose-cap, and bowl centers use world-axis squares. The side lengths are 18.90, 14.14, and 11.30 cm. The bottle center square is shared across pick placement success, cap reset, pour reset, and both preview tabletop bottles. The cap center square determines cap placement success and the loose preview cap. The native contact, release, and consecutive-frame success checks still apply.

The pick stage screens the open door, cabinet, initial arm, and tabletop zones. Its shelf coordinates are depth from the second shelf's front edge and lateral displacement in the cabinet frame. For each candidate pose it tests the existing right-hand extraction path at 1 cm intervals over depths 3 to 20 cm and lateral positions -12 to 12 cm. It chooses the largest positive-area rectangle whose grid nodes pass. It also tests the actual continuous sample. The overview adds its closed-door start checks. A table square describes center membership, independently of how much of the object is drawn outside the marker.

## Fixed coordinates and experiment splits

```python
from contextlib import closing
import gymnasium as gym
from tools.variation.cabinet_rectangles import register

with closing(gym.make(register("pick"), sim_backend="physx_cpu", reconfiguration_freq=0)) as env:
    _, info = env.reset(seed=0)
    start = info["rectangle_layout"]
    request = {
        "cabinet_uv": start["cabinet_uv"],
        "yaw_deg": start["yaw_deg"],
        "shelf_uv": [0.5, 0.5],
    }
    _, info = env.reset(seed=0, options={"rectangle": request})
    print(info["rectangle_layout"])
```

| Stage | Optional request keys |
| --- | --- |
| open | cabinet_uv, yaw_deg |
| pick | cabinet_uv, yaw_deg, shelf_uv |
| cap | bottle_uv |
| pour | bottle_uv, bowl_uv |
| overview | cabinet_uv, yaw_deg, shelf_uv, bottle_uv, open_bottle_uv, cap_uv, bowl_uv |

Coordinates ending in `_uv` accept two finite numbers in [0, 1]. The shelf uses depth first and lateral position second. Table squares use world X first and Y second. Omitted coordinates are sampled. Fixed cabinet or shelf requests that fail the physical screen raise `UnavailableLayout`. A valid reset is required before taking another step. An explicitly requested yaw is limited at the handle boundary and both angles appear in the reset report. Two explicitly overlapping tabletop bottles in the preview raise an error.

For an interpolation or extrapolation experiment, draw explicit normalized coordinates inside the chosen split and retain the seed, request, and `info["rectangle_layout"]`. The report includes accepted UVs, applied poses, and the pose-specific shelf rectangle. Record rejected requests by split as well. Rejection changes the density of successful placements near cabinet boundaries. A fixed seed reproduces the chosen arm initialization as well as the layout.
