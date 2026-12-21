# 家具装配最终位置范围

已完成人工审核。

本轮核对固定单环境的原生种子、关节与物体碰撞轮廓，40 份 CPU 状态与独立重采结果一致。Long 沿用原生单环境限制。短任务仍按两个环境分别复位。 [交叉核对与实测](current/audit/README.md#本轮交叉核对) · [前后反例](current/audit/association_controls.json)

[三维姿态及支撑](current/audit/README.md#三维姿态及支撑) · [CPU 支撑读数](current/audit/support.json) · [新旧反例](current/audit/spatial_controls.json)

[逐物体图与验证方法](current/audit/README.md) · [复算结果](current/audit/summary.json) · [偏航及关节读数](current/audit/angles.json)

[当前验证及高清实景](current/README.md) · [双端逐点读数](current/audit/points.csv) · [复位回执](current/pairs.json) · [展示页](../rectangular/index.html)

CPU 与 CUDA 各 38/38，短任务局部复位 6/6。逐像素隔离验收仅覆盖 Windows v7，两轮各 6/6。v5 首次 5/6，重跑 6/6。仅重置 env0 时，未选 env1 木桌区域一像素蓝通道相差 1。未发现状态或驱动目标变化，渲染差异的根因未确定。

[运行参数](../../../../../tools/variation/position_profiles/furniture_rectangles.json) · [操作点表](../operator_points.csv) · [桌面坐标图](rectangles.svg)

| 物体 | X（mm） | Y（mm） | 尺寸（mm） |
|---|---:|---:|---:|
| 板架 | [-196, 95] | [265, 670] | 291 × 405 |
| 散轨 | [-274, 27] | [-701, -298] | 301 × 403 |

板架和散轨的相对偏航范围均为 −30° 至 +30°。坐标为物体根的世界 XY，接口使用米。近角保持不变。板架远角沿 X、Y 各内收 30 mm，散轨远角沿 X、Y 各内收 20 mm。

![板架、散轨最终矩形与扫掠包络](rectangles.svg)

从机械臂看向桌面，+X 向前，+Y 向左。实色为中心可选区，浅色为全偏航扫掠包络。虚线表示按[粗筛证书](../rectangular/reserved-zone-certificate.json)中远角抓取姿态估算的中心伸距上限。橙色点线标出铺板区外扩 20 mm 的边界。

## 操作步骤

从仓库根目录运行。首行复现固定对照，第二行复现困难点，第三行打开双臂预览。省略位置变化时使用原生 Gym ID。

```bash
python -m tools.variation.position_profiles furniture rectangular LayFlatPanel --case stage-panel --headless
python -m tools.variation.position_profiles furniture rectangular LayFlatPanel --case F1 --headless
python -m tools.variation.position_profiles furniture rectangular Long --case rack-far-lean
```

在控制端直接注册。用操作表选同一行，保留 seed 与完整请求。短任务也可通过 `tools.variation.position_profiles.operator` 加 `--teleop-root` 指向已有 MANUS 操作端。Long 通过双臂控制器在同一环境连续调用 `env.step(action)`，中途不重置。

```python
from contextlib import closing
import csv
import json
import gymnasium as gym
from tools.variation.position_profiles import register
from tools.variation.position_profiles.review import evidence_directory

family, stage, case = "furniture", "LayFlatPanel", "F1"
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

调整前的候选范围与结果参见[历史版本](https://github.com/DennisXu626/DexArena-Variation/blob/3844709a7cdb2c0d8a0521ae12fe102d65f5cf26/docs/variation/position_profiles/furniture/final/README.md)。当前使用上述配置及[本次复核](current/audit/README.md)。
板架槽内偏移和倾角受槽壁约束。插轨使用独立平板起点，真实交接使用原生成功后的 `transfer_to` 或连续 Long 回合。
