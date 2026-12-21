# Nut and Bolt · 最终位置范围

已完成人工审核。

本轮核对固定单环境的原生种子、关节与物体碰撞轮廓，38 份 CPU 状态与独立重采结果一致。原生与矩形 Long 都拒绝启用外观。关闭外观的八个入口均正常，三个短任务的原生和矩形入口启用后均新增一条记录。矩形 Long 双向局部复位 2/2。未选行 23 项读数与 8 对相机原帧完全一致。 [交叉核对与实测](final/current/audit/README.md#本轮交叉核对) · [前后反例](final/current/audit/association_controls.json)

[三维姿态及支撑](final/current/audit/README.md#三维姿态及支撑) · [CPU 支撑读数](final/current/audit/support.json) · [新旧反例](final/current/audit/spatial_controls.json)

[逐物体图与验证方法](final/current/audit/README.md) · [复算结果](final/current/audit/summary.json) · [偏航及关节读数](final/current/audit/angles.json)

[当前验证及高清实景](final/current/README.md) · [双端逐点读数](final/current/audit/points.csv) · [复位回执](final/current/pairs.json) · [展示页](index.html)

[桌面坐标图与操作步骤](final/README.md) · [运行参数](../../../../tools/variation/position_profiles/nut_review_bounds.json) · [操作点表](operator_points.csv)

| 物体 | X（mm） | Y（mm） | 尺寸（mm） |
|---|---:|---:|---:|
| 螺栓 | [-372, -5] | [161, 685] | 367 × 524 |
| 螺母 | [-394, -40] | [-735, -146] | 354 × 589 |

螺栓和螺母的相对偏航范围均为 −30° 至 +30°。XY 为物体根的世界坐标。初始扫掠包络与放置圆的净距均至少为 20 mm。

## 启动与重置

在项目环境和原任务资产就绪后，从仓库根目录运行。任务可选 `PickBolt`、`SeatNut`、`TurnNut` 和 `Long`。下例先从当前范围随机采样，再指定两个物体的中点布局。XY 输入单位为米，角度输入单位为度。

```python
import gymnasium as gym
from tools.variation.position_profiles import register

uid = register("nut_bolt", "rectangular", "Long")
env = gym.make(uid, num_envs=1, sim_backend="physx_cpu", render_backend="none",
               obs_mode="state", control_mode="pd_joint_pos", reconfiguration_freq=0)
try:
    obs, info = env.reset(seed=717)
    centre = dict(bolt_xy_m=[-0.1885, 0.423], bolt_yaw_deg=0.,
                  nut_xy_m=[-0.217, -0.4405], nut_yaw_deg=0.)
    obs, info = env.reset(seed=717, options={"profile_layout": {"0": centre}})
    print(info["profile_layout"]["0"]["poses_xyz_wxyz"])
    # 将遥操端的关节位置命令传给 env.step(action)。
finally:
    env.close()
```

原生任务沿用各自的 Gym ID 和默认布局。`PickBolt` 从躺栓和自由螺母开始。`SeatNut` 使用锁定轴和自由螺母，`TurnNut` 从已啮合状态开始。后两者可指定 `axis_xy_m`、`axis_yaw_deg` 和 `donor_index`。锁定时六个栓头顶点均须位于原生放置圆内。连续 Long 使用现场锁定轴，交接期间不重置。

## 本地检查

```sh
python -B -m unittest discover -s tests -p test_nut_review.py
python -B -m tools.variation.position_profiles.nut_review --output review/entries.json
python -B -m tools.variation.position_profiles.nut_review_figures
```

最后一条命令需要 NumPy、SciPy 和 Shapely，生成[最终范围图](final/rectangles.svg)及[包络、支撑和视野检查](final/geometry.json)。[当前展示页](index.html)和[原候选复位记录](manual/entry.json)保留原始输入。[恢复说明](manual/RESUME.md)列出适用版本。

## MANUS

在已安装遥操控制端的主机上使用下列入口。其他短任务按操作点表替换任务及点位。Long 的双臂控制使用上面的 Gym 入口。

```sh
python -m tools.variation.position_profiles.operator nut_bolt rectangular PickBolt --case N1 --teleop-root /path/to/teleop
python -m tools.variation.position_profiles.operator nut_bolt rectangular SeatNut --case N2 --teleop-root /path/to/teleop
```
