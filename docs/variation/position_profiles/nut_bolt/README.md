# Nut & Bolt · operator review

**[Final rectangles and measured checks](final/README.md)** · [Operator sheet](operator_points.csv) · [Readbacks](final/points.csv)

Start with `PickBolt / center` and repeat with `N1`. Review the combined layout with `Long / opposite`. Human trials are pending.

[Scene and plots](index.html) · [Reset readbacks](manual/entry.json) · [Review limits](../../../../tools/variation/position_profiles/nut_review_bounds.json) · [Operator sheet](operator_points.csv) · [Coverage and recovery](manual/RESUME.md)

The registered rectangular profile is provisional. Existing native task IDs keep their own initialisation. The GUI shows layouts. Your usual controller supplies actions through the registered Gym environment. Use the task asset and SDK setup of the target checkout.

```sh
python -m tools.variation.position_profiles nut_bolt rectangular Long --case center
python -m tools.variation.position_profiles nut_bolt rectangular Long --headless --seed 717 --count 3
python -m tools.variation.position_profiles.nut_review --output review/entries.json
```

Use world XY in metres and yaw in degrees. Each free body permits −30° through +30°. The example keeps the original task controller. Attach your operator loop after reset and pass its actions to `env.step`. Close the environment after use.

```python
import gymnasium as gym
from tools.variation.position_profiles import register

uid = register("nut_bolt", "rectangular", "Long")
env = gym.make(uid, sim_backend="physx_cpu", control_mode="pd_joint_pos",
               obs_mode="state", num_envs=1, reconfiguration_freq=0)
point = dict(bolt_xy_m=[-0.372, 0.02136364], bolt_yaw_deg=30,
             nut_xy_m=[-0.08, -0.22], nut_yaw_deg=0)
obs, info = env.reset(seed=717, options={"profile_layout": {"0": point}})
print(info["profile_layout"]["0"])
```

Omit the point for sampling. Use `PickBolt` for pickup, `SeatNut` for an independent locked bolt and free nut, or `TurnNut` for the engaged mechanism. The latter two take `axis_xy_m`, `axis_yaw_deg` and optional `donor_index`. The receiving pose must fit the native placement circle. An actual long episode always takes the axis from its own locked bolt. Keep the same scene through the handoff.

The reset [photo](rectangular/paired/long/rim/trial/reset.png) and [video](rectangular/paired/long/rim/trial/trial.mp4) document an earlier CPU episode. Its request appears in the current reset checks under Long → camera. See the current report for reset and isolation checks. Motion review is pending.
