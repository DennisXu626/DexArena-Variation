# Office Desk · 最终位置范围

已完成人工审核。

本轮核对固定单环境的原生种子、关节与物体碰撞轮廓，51 份 CPU 状态与独立重采结果一致。Long 沿用原生单环境限制。短任务仍按两个环境分别复位。 [交叉核对与实测](final/current/audit/README.md#本轮交叉核对) · [前后反例](final/current/audit/association_controls.json)

[三维姿态及支撑](final/current/audit/README.md#三维姿态及支撑) · [CPU 支撑读数](final/current/audit/support.json) · [新旧反例](final/current/audit/spatial_controls.json)

[逐物体图与验证方法](final/current/audit/README.md) · [复算结果](final/current/audit/summary.json) · [偏航及关节读数](final/current/audit/angles.json)

[当前验证及高清实景](final/current/README.md) · [双端逐点读数](final/current/audit/points.csv) · [复位回执](final/current/pairs.json) · [展示页](../../evidence/office_workspace/boundary-review/index.html)

[桌面坐标图与操作步骤](final/README.md) · [运行参数](../../../../tools/variation/position_profiles/office_rectangles.json) · [操作点表](operator_points.csv)

| 设备 | X（mm） | Y（mm） | 尺寸（mm） |
|---|---:|---:|---:|
| 键盘 | [-242, -102] | [499, 639] | 140 × 140 |
| 笔记本 | [-201, 79] | [-223, -22] | 280 × 201 |
| 鼠标 | [-338, -80] | [-795, -601] | 258 × 194 |

三件设备的相对偏航范围均为 −30° 至 +30°。 XY 为设备根的世界坐标，鼠标世界偏航另含 180° 基准。

## 启动与重置

在项目环境和原任务资产就绪后，从仓库根目录运行。任务可选 `OpenLaptop`、`TypeKeys`、`ClickMouse` 和 `Long`。下例先从当前范围随机采样，再指定三件设备的中点布局。XY 输入单位为米，角度输入单位为度。

```python
import gymnasium as gym
from tools.variation.position_profiles import register

uid = register("office", "rectangular", "Long")
env = gym.make(uid, num_envs=1, sim_backend="physx_cpu", render_backend="sapien_cpu",
               obs_mode="state", control_mode="pd_joint_pos", reconfiguration_freq=0,
               display_views=True)
try:
    obs, info = env.reset(seed=31217)
    centre = dict(laptop_xy_m=[-0.061, -0.1225], laptop_yaw_deg=0.,
                  keyboard_xy_m=[-0.172, 0.569], keyboard_yaw_deg=0.,
                  mouse_xy_m=[-0.209, -0.698], mouse_yaw_deg=0.)
    obs, info = env.reset(seed=31217, options={"profile_layout": {"0": centre}})
    print(info["profile_layout"]["0"]["poses_xyz_wxyz"])
    # 将遥操端的关节位置命令传给 env.step(action)。
finally:
    env.close()
```

原生任务沿用各自的 Gym ID。向原生环境传入 `position_workspace=True` 启用此位置模式，显式重置改用 `workspace_placement` 与 `*_yaw_offset_deg`。未启用时保留原任务默认布局。注册入口和原生入口分别读回物理根的 XYZ 与 WXYZ。随机采样使用各自的随机序列，显式布局可跨入口复现。旧范围见[三张原帧对应的请求与读回](../../evidence/office_workspace/boundary-review/preview/resets.json)。

## 本地检查

```sh
python -B -m tools.variation.position_profiles.office_preview_review
python -B -m unittest discover -s tests -p test_office_position_workspace.py
python -B -m unittest discover -s tests -p test_office_preview.py
```

需要重新采集入口时，使用新的输出目录。每条命令仅重置环境。

```sh
python -B -m tools.variation.position_profiles.office_entrypoints --backend physx_cpu --route native --output out/native
python -B -m tools.variation.position_profiles.office_entrypoints --backend physx_cpu --route registered --output out/registered
python -B -m tools.variation.position_profiles.office_preview_stills --output out/stills
```

[原候选范围的八份 CPU 原件](../../evidence/office_workspace/boundary-review/preview/entry-cpu.zip)覆盖随机、同种子复现、显式角点与内部位置、越界位置、超限角度和重叠请求。相机图取自注册 Long 环境的共享 `position_still`，原任务传感器保持不变。此次没有 CUDA、双环境局部重置、外观联合或完整动作的新结论。

## MANUS

[Operator cases](operator_points.csv) use the centre and edge frame inputs. Use CoACD for the mouse. With an external teleoperation installation run the following command from this checkout. Change the stage to TypeKeys or ClickMouse for the other short tasks. Use the Gym example above for Long.

```sh
python -m tools.variation.position_profiles.operator office rectangular OpenLaptop --case center --teleop-root /path/to/teleop
```
