# Office Desk · 遥操作阶段

**[最终候选矩形与实测](final/README.md)** · [操作表](operator_points.csv) · [逐点读回](final/points.csv)

键盘、笔记本、鼠标按机器人视角从左至右排列。右手开盖、左手打字、右手点击。O3 与 edge 的左键接近点均差 19.48 mm，先单试鼠标再联合。O1 查远端开盖支撑，O2 查完整 P-A-I-R-ENTER 序列。记录双臂是否相碰。

[范围与实景](../../evidence/office_workspace/boundary-review/index.html) · [重置读回](../../evidence/office_workspace/boundary-review/preview/review.json) · [阶段恢复说明](PREVIEW-RECOVERY.md)

四个任务均可使用 `rectangular`。从机械臂视角看，左手操作左侧键盘，右手操作中间的笔记本和右侧鼠标。三件设备在同一桌面独立采样。每件设备以自身根为基准，XY 是世界坐标，偏航绕 +Z 相对原模型连续取 −30° 至 +30°。鼠标的世界偏航另含原始 180°。本次仅提供遥操阶段估计，尚未完成任务成功率和双臂交接验收。

| 设备 | 世界 X（mm） | 世界 Y（mm） | 尚需重点验证 |
|---|---|---|---|
| 键盘 | −242 至 −43 | 499 至 690 | 左远角 A 键的指腹对准 |
| 笔记本 | −201 至 129 | −223 至 −22 | 远端开盖后的持续支撑 |
| 鼠标 | −338 至 −30 | −845 至 −601 | 斜置时持续按住左键并避开后壳 |

[运行参数](../../../../tools/variation/position_profiles/office_rectangles.json)限制在[已批准调整](../../../../tools/variation/position_profiles/office_approved.json)以内，独立估计不增加批准次数。三件设备的[粗筛三维表面间距下界](../../evidence/office_workspace/boundary-review/preview/coarse-maximum.json)均大于 20 mm，已包含开盖扫掠。阶段范围为该粗筛范围的子集。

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
    centre = dict(laptop_xy_m=[-0.036, -0.1225], laptop_yaw_deg=0.,
                  keyboard_xy_m=[-0.1425, 0.5945], keyboard_yaw_deg=0.,
                  mouse_xy_m=[-0.184, -0.723], mouse_yaw_deg=0.)
    obs, info = env.reset(seed=31217, options={"profile_layout": {"0": centre}})
    print(info["profile_layout"]["0"]["poses_xyz_wxyz"])
    # 将遥操端的关节位置命令传给 env.step(action)。
finally:
    env.close()
```

原生任务沿用各自的 Gym ID。向原生环境传入 `position_workspace=True` 启用此位置模式，显式重置改用 `workspace_placement` 与 `*_yaw_offset_deg`。未启用时保留原任务默认布局。注册入口和原生入口分别读回物理根的 XYZ 与 WXYZ。随机采样使用各自的随机序列，显式布局可跨入口复现。可直接查看[三张原帧对应的请求与读回](../../evidence/office_workspace/boundary-review/preview/resets.json)。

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

[八份 CPU 原件](../../evidence/office_workspace/boundary-review/preview/entry-cpu.zip)覆盖随机、同种子复现、显式角点与内部位置、越界位置、超限角度和重叠请求。相机图取自注册 Long 环境的共享 `position_still`，原任务传感器保持不变。此次没有 CUDA、双环境局部重置、外观联合或完整动作的新结论。

## MANUS

[Operator cases](operator_points.csv) use the centre and edge frame inputs. Use CoACD for the mouse. With an external teleoperation installation run the following command from this checkout. Change the stage to TypeKeys or ClickMouse for the other short tasks. Use the Gym example above for Long.

```sh
python -m tools.variation.position_profiles.operator office rectangular OpenLaptop --case center --teleop-root /path/to/teleop
```
