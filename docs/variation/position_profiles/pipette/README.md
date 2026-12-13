# Pipette Transfer · provisional placement ranges

**[Final rectangles and measured checks](final/README.md)** · [Operator sheet](operator_points.csv) · [Readbacks](final/points.csv)

Start with `AspirateLiquid / anchor` and repeat with `P1`. Review the combined layout with `Long / outer`. Human trials are pending.

[Stage maps and original 1024 px frames](../../evidence/pipette_workspace/boundary-review/index.html) · [Bounds and anchor](../../../../tasks/pipette_transfer/rectangular_bounds.json) · [Recovery and outstanding checks](RECOVERY.md)

The opt-in `rectangular` profile places a stand with its supported pipette, a sample cup and a rack with one tube. It leaves the native task IDs, evaluation, physics and appearance controls in place. The stage uses the corrected coarse bounds with zero approved fine insets. These are candidate ranges for human trials. Motion qualification remains incomplete.

## Open a scene

Run from the repository root with the native Sharpa assets and environment. The desktop viewer shows the starting layout. Space selects another draw when sampling. Add `--headless` for the physical readback.

```sh
python -m tools.variation.position_profiles pipette rectangular Long --case anchor
python -m tools.variation.position_profiles pipette rectangular Long --case outer
python -m tools.variation.position_profiles pipette rectangular Long --seed 717 --headless --count 2
```

Use the same registration in the operator client. The three stage names are `AspirateLiquid` (right), `DispenseLiquid` (left) and `Long` (both). The example below uses the [outer-hole request](operator_points.csv). No controller trajectory runs on reset.

```python
from contextlib import closing
import gymnasium as gym
from tools.variation.position_profiles import register

uid = register("pipette", "rectangular", "Long")
point = dict(stand_xy_m=[-.27, .12], cup_xy_m=[-.18, -.35], rack_xy_m=[-.22, .54],
             stand_yaw_deg=105., rack_yaw_deg=-15., tube_hole=8,
             pipette_tip_offset_xy_m=[.002, -.001], pipette_tilt_xy_deg=[-.5, .3])
with closing(gym.make(uid, num_envs=1, sim_backend="physx_cpu", render_backend="none",
                      reconfiguration_freq=0, obs_mode="state", control_mode="pd_joint_pos")) as env:
    _, info = env.reset(seed=717, options={"profile_layout": {"0": point}})
    print(info["profile_layout"]["0"])
```

Omit the request for random placement, or supply part of the layout to sample the remaining station coordinates and headings. Use world XY in metres or each station's local `*_uv` in [0, 1]. Supply one coordinate representation per station. Stand yaw is 60° to 120° and rack yaw is −30° to +30°. Hole numbers increase along local X within each row and along local Y between rows, at 35 mm pitch. All holes 0 through 8 are available. Hole 4 is central. A specified pipette offset and tilt must satisfy the native tip rest and both guide faces.

## Operator checks

Watch the lower guide, rear posts and crossbar during extraction and return. After the first stage, verify that the tool is supported, stationary and released before the left hand approaches. A separate dispensing reset has its own starting condition. It cannot establish real handoff success. Check the actual rotated tube mouth before pressing, especially near the far rack edge.

Maintain 20 mm between unrelated solids. A seated tube may approach its own rack feet and posts only while both guide layers retain it. There must be no penetration. Normal clearance applies after it leaves the hole.

[Native reset readings](../../evidence/pipette_workspace/boundary-review/stage/resets.json) cover three stages and both named setups. [Frame identities and calibration](../../evidence/pipette_workspace/boundary-review/stage/frames.json) refer to the separate presentation camera at step zero. Neither file records motion success.
