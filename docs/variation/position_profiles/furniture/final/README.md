# 家具装配最终位置范围

[当前验证及高清实景](current/README.md) · [双端逐点读数](current/points.csv) · [复位回执](current/pairs.json) · [展示页](../rectangular/index.html)

CPU 与 CUDA 各 38/38，短任务局部复位 6/6。Windows v7 两次严格隔离检查均为 6/6。v5 首次 5/6，重跑 6/6。仅重置 env0 时，未选 env1 木桌区域一像素蓝通道相差 1。未发现状态或驱动目标变化，渲染差异的根因未确定。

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

## 先前人工审核及位置检查

| 点位（世界 XY，mm） | 操作者反馈与原生判定 |
|---|---|
| F1 板架 (95, 670)，±30° | 两端均确认可取板并放入。+30° 触发原生成功，−30° 该次记录中板材未完全落入目标区。 |
| F2 散轨 (27, −701)，±30° | 操作者确认两端可操作。+30° 记录到抓取，−30° 记录到提起，两次均未触发完整插轨成功。 |
| F3 板架 (95, 492.5)，−30° | 原生铺板成功。与静置对照相比，695 帧内散轨水平位移向量的最大差为 0.020 mm，未观察到额外带动。 |

操作表保留 F1 的 −30° 和 F2 的 +30°。复现另一端时，只需在请求中反转对应物体的偏航。表中的 `pending` 留给后续独立记录。板架槽内偏移和倾角仍受原生槽壁约束。插轨使用独立平板起点，真实交接需要在原生成功后调用 `transfer_to`，或在同一 Long 回合内连续操作。

先前 PhysX CPU 点位检查 38/38 通过，包含 30 个合法请求和 8 个越界拒绝。固定与随机重播 24/24，部分请求与拒绝回滚 4/4。静态食指接近检查 8/8 在 10 mm 内，F1 误差约 0.125 mm。与调整前版本相比，原生任务在 seed 717 下的四阶段复位及三项短任务保持一步的状态完全一致。Long 仅复位，未统计全范围动作成功率或验证连续交接。

## 历史验证记录（仅供回溯）

下文及[逐点读回](points.csv)、[版本](run.json)、[原件](readbacks.zip)和[四阶段复位](stage.json)对应调整前的候选范围。原[板架](rack.png)和[散轨](rail.png)单图、[主相机首帧](../rectangular/index.html#long)按原版本保留。

| 项目 | 实测和限制 | 原件 |
|---|---|---|
| 默认初始化 | 同一资产、seed 717，无位置选项。原生各任务复位，短任务再保持一步。与 main 的逐字段差异 0 处，详见 run.json | main.json、native.json |
| 固定请求 | PhysX CPU 与 CUDA 均为单场景。每端 30 条合法请求通过，向边外 1 mm 的 8 条均拒绝。十进制世界坐标与实测根 XY 最大分量差 2.67e-08 m，偏航最大误差 6.27e-06° | cpu.json、cuda.json |
| 静置 | 每端 8 个短任务输入保持初始手姿五个控制步。最大根位移 1.500 mm，见 panel / F1。量测包含重力落座，移动后的物体以现场为准 | after_five_holds |
| 双向局部 reset | 两个 CUDA 场景，先单步区分控制目标，快照之间只重置一行。短任务 6 个方向均通过。含两行前后位姿、未选状态摘要、RGB、位置记录和随机序列。Long 另按单场景核对 | pairs.json |
| 静态接近 | 7/8 个短任务参考点在 10 mm 内。仅食指位置，未限制末端方向和避障。超阈值行见 run.json | approach.json |
| 注册与重播 | 分支测试 23 项、组合测试 89 项通过。固定／随机复现 24 项，部分请求与拒绝后回滚 4 项。分支与组合 CPU 逐点原件 SHA-256 一致 | tests.json、replay.json、sampling.json |

Long 的四角和边中点逐物体改变 XY，其余根固定在中心。相对偏航为零。另测操作表指定的偏航和组合。位置误差限 0.01 mm，方向误差限 0.002°。两种后端均使用相同请求和 seed。双环境隔离使用独立输入。原生点、候选中心和困难点的用途不同。

接近检查使用任务的原始关节位置和限位，固定手指，用 7 个臂关节求解食指参考点。目标为操作点沿世界 Z 上移指定距离，逐行记录目标、偏移、解和实测指尖。求解后在场景内核对运动学并恢复。未执行求解姿态之间的轨迹。静置与复位数据不能用作操作成功率。

### 复现和范围限制

[受测提交](https://github.com/DennisXu626/DexArena-Variation/commit/53a176b75ea8440c85fe920a9aaade0219333661)，目标 [main](https://github.com/DennisXu626/DexArena-Variation/commit/00cc8e0469207afa03e49981fa65aa5cb2d144fe)。四支本地组合树 `6b63e475a41b1cb3bf19fd4381351df0184f81cd`。仅归档和说明随后更新。运行文件 Git 标识、参数、环境、SDK 摘要、输入及原件摘要见 [run.json](run.json) 和 [资产清单](asset-index.zip)。原生资产没有独立包版本号。Windows 本机串行使用 RTX 4070 Laptop，不涉及服务器调度。CPU 与 CUDA 使用各自记录的 SAPIEN 环境。

```bash
python -m unittest discover -s tests -p test_position_review_contract.py
python -m tools.variation.position_profiles.verify furniture --output replay.json
python -m tools.variation.position_profiles.verify_sampling furniture sampling.json
python -m tools.variation.position_profiles.review_points furniture --output cpu.json
python -m tools.variation.position_profiles.review_approach furniture --output approach.json
```

Windows CUDA 使用仓库的 `tools/variation/sapien_sdk/run_task_check.py`，指定已安装的私有 SDK、PhysX 目录、artifact 和独立输出目录，以 `tools/variation/position_profiles/check_cuda.py` 为 checker，分别传入 `points furniture` 和 `pairs furniture`。在具备匹配 CUDA 环境的主机可用 `review_points furniture --backend physx_cuda --output cuda.json` 和 `verify furniture --paired --output pairs.json` 两个模块入口。原生对照脚本收录在原件包中，在原生与受测仓库分别运行 `python -m native_check furniture_assembly output.json`，将解压脚本目录与仓库根加入 Python 路径。

[历史范围和恢复说明](../RESUME.md)按各自受测版本保存。历史双模式脚本只用于复核旧提交。当前对外入口为 `rectangular`。硬件、完整短任务成功率和四个困难双臂回合均待后续验证。
