# 螺栓螺母最终位置范围

已完成人工审核。

本轮核对固定单环境的原生种子、关节与物体碰撞轮廓，38 份 CPU 状态与独立重采结果一致。原生与矩形 Long 都拒绝启用外观。关闭外观的八个入口均正常，三个短任务的原生和矩形入口启用后均新增一条记录。矩形 Long 双向局部复位 2/2。未选行 23 项读数与 8 对相机原帧完全一致。 [交叉核对与实测](current/audit/README.md#本轮交叉核对) · [前后反例](current/audit/association_controls.json)

[三维姿态及支撑](current/audit/README.md#三维姿态及支撑) · [CPU 支撑读数](current/audit/support.json) · [新旧反例](current/audit/spatial_controls.json)

[逐物体图与验证方法](current/audit/README.md) · [复算结果](current/audit/summary.json) · [偏航及关节读数](current/audit/angles.json)

[当前验证及高清实景](current/README.md) · [双端逐点读数](current/audit/points.csv) · [复位回执](current/pairs.json) · [展示页](../index.html)

CPU 与 CUDA 各 36/36，短任务局部复位 6/6。重放 34 个实测角略超 ±30° 的交接样本及两个显式端点，36/36 姿态和布局一致。默认原生入口沿用 main 的计数时序。仅显式 shared_table 和 rectangular 按真实控制步计数，退出阈值仍为 5。载入时新回合时钟归零。 [交接重放与计数对照](current/README.md)。

[运行参数](../../../../../tools/variation/position_profiles/nut_review_bounds.json) · [操作点表](../operator_points.csv) · [桌面坐标图](rectangles.svg)

| 物体 | X（mm） | Y（mm） | 尺寸（mm） |
|---|---:|---:|---:|
| 螺栓 | [-372, -5] | [161, 685] | 367 × 524 |
| 螺母 | [-394, -40] | [-735, -146] | 354 × 589 |

螺栓和螺母的相对偏航范围均为 −30° 至 +30°。坐标为物体根的世界 XY，接口使用米。两个最远角沿 X、Y 各内收 65 mm。躺栓仅保留放置圆左侧的范围。

![螺栓、螺母最终矩形与扫掠包络](rectangles.svg)

从操作者视角俯视，+X 向前，+Y 向左。实色矩形为根位置范围，外轮廓为碰撞体扫掠包络，虚线为机械臂伸距粗筛上限。放置圆圆心为 (−120, 0) mm，半径为 100 mm。初始包络与放置圆的[最小净距](geometry.json)分别为螺栓 20.206 mm、螺母 20.816 mm。锁定时保留完整栓头约束。

## 操作步骤

从仓库根目录运行。首行复现中点布局，第二行复现困难点，第三行打开双臂预览。省略位置变化时使用原生 Gym ID。

```bash
python -m tools.variation.position_profiles nut_bolt rectangular PickBolt --case center --headless
python -m tools.variation.position_profiles nut_bolt rectangular PickBolt --case N1 --headless
python -m tools.variation.position_profiles nut_bolt rectangular Long --case opposite
```

在控制端直接注册。用操作表选同一行，保留 seed 与完整请求。短任务也可通过 `tools.variation.position_profiles.operator` 加 `--teleop-root` 指向已有 MANUS 操作端。Long 通过双臂控制器在同一环境连续调用 `env.step(action)`，中途不重置。

```python
from contextlib import closing
import csv
import json
import gymnasium as gym
from tools.variation.position_profiles import register
from tools.variation.position_profiles.review import evidence_directory

family, stage, case = "nut_bolt", "PickBolt", "N1"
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

调整前的候选范围与结果参见[历史版本](https://github.com/DennisXu626/DexArena-Variation/blob/3354d5921d34afb8ec5759a4bc38223246a7d330/docs/variation/position_profiles/nut_bolt/final/README.md)。当前使用上述配置及[本次复核](current/audit/README.md)。
