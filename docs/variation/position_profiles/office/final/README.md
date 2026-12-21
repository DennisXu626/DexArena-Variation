# 办公桌最终位置范围

已完成人工审核。

本轮核对固定单环境的原生种子、关节与物体碰撞轮廓，51 份 CPU 状态与独立重采结果一致。Long 沿用原生单环境限制。短任务仍按两个环境分别复位。 [交叉核对与实测](current/audit/README.md#本轮交叉核对) · [前后反例](current/audit/association_controls.json)

[三维姿态及支撑](current/audit/README.md#三维姿态及支撑) · [CPU 支撑读数](current/audit/support.json) · [新旧反例](current/audit/spatial_controls.json)

[逐物体图与验证方法](current/audit/README.md) · [复算结果](current/audit/summary.json) · [偏航及关节读数](current/audit/angles.json)

[当前验证及高清实景](current/README.md) · [双端逐点读数](current/audit/points.csv) · [复位回执](current/pairs.json) · [展示页](../../../evidence/office_workspace/boundary-review/index.html)

CPU 与 CUDA 各 49/49，短任务局部复位 6/6。TypeKeys 原生、矩形入口各 2/2。未选行 16 对画面逐像素一致，状态和回调期间控制目标最大差为 0。标记位置最大误差小于 0.000096 mm。 [标记专项原帧](current/markers.zip)。

[运行参数](../../../../../tools/variation/position_profiles/office_rectangles.json) · [操作点表](../operator_points.csv) · [桌面坐标图](rectangles.svg)

| 设备 | X（mm） | Y（mm） | 尺寸（mm） |
|---|---:|---:|---:|
| 键盘 | [-242, -102] | [499, 639] | 140 × 140 |
| 笔记本 | [-201, 79] | [-223, -22] | 280 × 201 |
| 鼠标 | [-338, -80] | [-795, -601] | 258 × 194 |

三件设备的相对偏航范围均为 −30° 至 +30°。 坐标为设备根的世界 XY，接口使用米。鼠标世界偏航另含 180° 基准。

![三设备最终矩形与扫掠包络](rectangles.svg)

## 操作步骤

从仓库根目录运行。首行复现中点布局，第二行复现困难点，第三行打开双臂预览。省略位置变化时使用原生 Gym ID。

```bash
python -m tools.variation.position_profiles office rectangular ClickMouse --case center --headless
python -m tools.variation.position_profiles office rectangular ClickMouse --case O3 --headless
python -m tools.variation.position_profiles office rectangular Long --case edge
```

在控制端直接注册。用操作表选同一行，保留 seed 与完整请求。短任务也可通过 `tools.variation.position_profiles.operator` 加 `--teleop-root` 指向已有 MANUS 操作端。Long 通过双臂控制器在同一环境连续调用 `env.step(action)`，中途不重置。

```python
from contextlib import closing
import csv
import json
import gymnasium as gym
from tools.variation.position_profiles import register
from tools.variation.position_profiles.review import evidence_directory

family, stage, case = "office", "ClickMouse", "O3"
with (evidence_directory(family) / "operator_points.csv").open(encoding="utf-8", newline="") as src:
    row = next(r for r in csv.DictReader(src) if (r["stage"], r["case"]) == (stage, case))
uid = register(family, "rectangular", stage)
with closing(gym.make(uid, num_envs=1, sim_backend="physx_cpu", render_backend="none",
                      obs_mode="state", control_mode="pd_joint_pos", reconfiguration_freq=0)) as env:
    request = json.loads(row["point_json"])
    obs, info = env.reset(seed=int(row["seed"]), options={"profile_layout": {"0": request}})
    print(info["profile_layout"]["0"])
```

## 原始归档

调整前的候选范围与结果参见[历史版本](https://github.com/DennisXu626/DexArena-Variation/blob/3a793b5409f133dad325135c56a0060b4ee0bb32/docs/variation/position_profiles/office/final/README.md)。当前使用上述配置及[本次复核](current/audit/README.md)。
