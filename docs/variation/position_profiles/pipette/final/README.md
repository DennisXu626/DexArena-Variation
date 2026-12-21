# 移液最终位置范围

已完成人工审核。

本轮核对固定单环境的原生种子、关节与物体碰撞轮廓，46 份 CPU 状态与独立重采结果一致。倾斜枪尖按半径 3.5 mm 的端面最低点核对。12 个采样布局全部通过，抬升和下沉反例共 24 个，全部拒绝。矩形 Long 双向局部复位 2/2。未选行 23 项读数与 6 对相机原帧完全一致。 [交叉核对与实测](current/audit/README.md#本轮交叉核对) · [前后反例](current/audit/association_controls.json)

[三维姿态及支撑](current/audit/README.md#三维姿态及支撑) · [CPU 支撑读数](current/audit/support.json) · [新旧反例](current/audit/spatial_controls.json)

[逐物体图与验证方法](current/audit/README.md) · [复算结果](current/audit/summary.json) · [偏航及关节读数](current/audit/angles.json)

[当前验证及高清实景](current/README.md) · [双端逐点读数](current/audit/points.csv) · [复位回执](current/pairs.json) · [展示页](../../../evidence/pipette_workspace/boundary-review/index.html)

CPU 与 CUDA 各 48/48，短任务局部复位 4/4。逐孔取一个角度，九孔位置均正确，四个非法孔值均拒绝。P2 和枪架左手远角三个角度通过复位及五步保持检查。排液保持时枪体最大位移 7.274 mm，接枪前应重新读取实测姿态。

[运行参数](../../../../../tasks/pipette_transfer/rectangular_bounds.json) · [操作点表](../operator_points.csv) · [桌面坐标图](rectangles.svg)

| 物体 | X（mm） | Y（mm） | 尺寸（mm） |
|---|---:|---:|---:|
| 试管架 | [-325, -151] | [360, 650] | 174 × 290 |
| 枪架 | [-340, -81] | [8, 165] | 259 × 157 |
| 样品杯 | [-361, -124] | [-622, -165] | 237 × 457 |

枪架世界偏航为 60° 至 120°，试管架偏航为 −30° 至 +30°，样品杯偏航固定。坐标为物体根的世界 XY，接口使用米。试管架可选 0–8 号孔，管口位置随架体旋转。

![试管架、枪架和样品杯的最终矩形与扫掠包络](rectangles.svg)

从操作者视角俯视，+X 向前，+Y 向左。实色矩形为根位置范围，外轮廓为碰撞体扫掠包络，虚线为 900 mm 伸距粗筛上限。枪架同时受两臂限制。

## 操作步骤

从仓库根目录运行。首行复现固定对照位，第二行复现困难点，第三行打开双臂预览。省略位置变化时使用原生 Gym ID。

```bash
python -m tools.variation.position_profiles pipette rectangular AspirateLiquid --case anchor --headless
python -m tools.variation.position_profiles pipette rectangular AspirateLiquid --case P1 --headless
python -m tools.variation.position_profiles pipette rectangular Long --case outer
```

在控制端直接注册。用操作表选同一行，保留 seed 与完整请求。短任务也可通过 `tools.variation.position_profiles.operator` 加 `--teleop-root` 指向已有 MANUS 操作端。Long 通过双臂控制器在同一环境连续调用 `env.step(action)`，中途不重置。

```python
from contextlib import closing
import csv
import json
import gymnasium as gym
from tools.variation.position_profiles import register
from tools.variation.position_profiles.review import evidence_directory

family, stage, case = "pipette", "AspirateLiquid", "P1"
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

调整前的候选范围与结果参见[历史版本](https://github.com/DennisXu626/DexArena-Variation/blob/a312d56238f405c8c754bbbb6f2877ab2dab1398/docs/variation/position_profiles/pipette/final/README.md)。当前使用上述配置及[本次复核](current/audit/README.md)。
