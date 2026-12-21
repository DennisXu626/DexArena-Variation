# Pipette Transfer · 最终位置范围

已完成人工审核。

本轮核对固定单环境的原生种子、关节与物体碰撞轮廓，46 份 CPU 状态与独立重采结果一致。倾斜枪尖按半径 3.5 mm 的端面最低点核对。12 个采样布局全部通过，抬升和下沉反例共 24 个，全部拒绝。矩形 Long 双向局部复位 2/2。未选行 23 项读数与 6 对相机原帧完全一致。 [交叉核对与实测](final/current/audit/README.md#本轮交叉核对) · [前后反例](final/current/audit/association_controls.json)

[三维姿态及支撑](final/current/audit/README.md#三维姿态及支撑) · [CPU 支撑读数](final/current/audit/support.json) · [新旧反例](final/current/audit/spatial_controls.json)

[逐物体图与验证方法](final/current/audit/README.md) · [复算结果](final/current/audit/summary.json) · [偏航及关节读数](final/current/audit/angles.json)

[当前验证及高清实景](final/current/README.md) · [双端逐点读数](final/current/audit/points.csv) · [复位回执](final/current/pairs.json) · [展示页](../../evidence/pipette_workspace/boundary-review/index.html)

[桌面坐标图与操作步骤](final/README.md) · [运行参数](../../../../tasks/pipette_transfer/rectangular_bounds.json) · [操作点表](operator_points.csv)

| 物体 | X（mm） | Y（mm） | 尺寸（mm） |
|---|---:|---:|---:|
| 试管架 | [-325, -151] | [360, 650] | 174 × 290 |
| 枪架 | [-340, -81] | [8, 165] | 259 × 157 |
| 样品杯 | [-361, -124] | [-622, -165] | 237 × 457 |

枪架世界偏航为 60° 至 120°，试管架偏航为 −30° 至 +30°，样品杯偏航固定。坐标为物体根的世界 XY。VR 遥操审核后保留三组原范围，枪架左手最远角仅做了离线接近检查。

## 启动与重置

在项目环境和原任务资产就绪后，从仓库根目录运行。任务可选 `AspirateLiquid`（右手）、`DispenseLiquid`（左手）和 `Long`（双手）。下例先随机采样，再指定三个物体的中点布局。XY 输入单位为米，角度输入单位为度。

```python
from contextlib import closing
import gymnasium as gym
from tools.variation.position_profiles import register

uid = register("pipette", "rectangular", "Long")
with closing(gym.make(uid, num_envs=1, sim_backend="physx_cpu", render_backend="none",
                      obs_mode="state", control_mode="pd_joint_pos", reconfiguration_freq=0)) as env:
    obs, info = env.reset(seed=717)
    centre = dict(stand_xy_m=[-0.2105, 0.0865], stand_yaw_deg=90.,
                  cup_xy_m=[-0.2425, -0.3935], rack_xy_m=[-0.238, 0.505],
                  rack_yaw_deg=0., tube_hole=4, pipette_tip_offset_xy_m=[0., 0.],
                  pipette_tilt_xy_deg=[0., 0.])
    obs, info = env.reset(seed=717, options={"profile_layout": {"0": centre}})
    print(info["profile_layout"]["0"]["poses_xyz_wxyz"])
```

原生任务沿用各自的 Gym ID。注册入口支持部分请求，未指定的位置与朝向按配置采样。每个物体可使用世界坐标 `*_xy_m` 或局部归一化坐标 `*_uv`，二者选一。操作表的 `anchor` 是固定对照位，与矩形中点布局不同。试管架的孔号为 0–8，按局部 X 方向递增，沿局部 Y 方向换行，间距 35 mm，中心孔为 4。枪尖偏移和倾斜仍须满足两层导向及支撑条件。

## 本地检查

```sh
python -B -m unittest discover -s tests -p test_pipette_stage.py
python -B -m unittest discover -s tests -p test_pipette_rectangular.py
python -B -m unittest discover -s tests -p test_position_review_contract.py
```

[场景、粗筛与主相机原帧](../../evidence/pipette_workspace/boundary-review/index.html) · [原始复位读回](../../evidence/pipette_workspace/boundary-review/stage/resets.json) · [相机标定](../../evidence/pipette_workspace/boundary-review/stage/frames.json) · [历史验证与恢复](RECOVERY.md)

## MANUS

使用已有的遥操环境，将 `--teleop-root` 指向安装目录。下例载入右手对照位，左手可将任务改为 `DispenseLiquid` 并选用对应的操作点。双臂预览使用[操作步骤](final/README.md)中的 `Long` 入口。

```sh
python -m tools.variation.position_profiles.operator pipette rectangular AspirateLiquid --case anchor --teleop-root /path/to/teleop
```
