# 螺栓螺母最终位置范围

[当前验证及高清实景](current/README.md) · [双端逐点读数](current/points.csv) · [复位回执](current/pairs.json) · [展示页](../index.html)

CPU 与 CUDA 各 36/36，短任务局部复位 6/6。重放 34 个实测角略超 ±30° 的交接样本及两个显式端点，36/36 姿态和布局一致。原生退出计数按真实控制步更新，阈值仍为 5。载入时新回合时钟归零。 [交接姿态重放示例与计数差异](current/README.md)。

[运行参数](../../../../../tools/variation/position_profiles/nut_review_bounds.json) · [操作点表](../operator_points.csv) · [桌面坐标图](rectangles.svg)

| 物体 | X（mm） | Y（mm） | 尺寸（mm） |
|---|---:|---:|---:|
| 螺栓 | [-372, -5] | [161, 685] | 367 × 524 |
| 螺母 | [-394, -40] | [-735, -146] | 354 × 589 |

螺栓和螺母的相对偏航范围均为 −30° 至 +30°。坐标为物体根的世界 XY，接口使用米。两个最远角沿 X、Y 各内收 65 mm。躺栓仅保留放置圆左侧的范围。

N2 的右手试次位于 (−40, −735) mm，偏航约 −30°。操作者反馈很好，螺母入轴、松手，原生成功条件成立。过程中出现 3 次手臂跟随受阻提示，镜像记录到 1 次右手柄位姿跳变并恢复。本轮未开启录制。N2、N3 及 opposite 已切换到最终矩形。本地 63 项 Nut & Bolt 测试和 4 项通用测试通过。螺栓 Y = 161 mm 边及其余螺母边界尚未逐点人工遥操。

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

左手 N1 检查远角拾栓和立放，右手 N2、N3 检查抓取及入轴。N1 在 ±30° 的可达性已获操作者确认。N2 在约 −30° 的试次中完成入轴和松手。螺栓 Y = 161 mm 边及其余螺母边界未逐点遥操。全范围动作成功率及连续交接仍待验证。

## 历史验证记录（仅供回溯）

下文及[逐点读回](points.csv)、[版本](run.json)、[原件](readbacks.zip)对应[调整前的候选范围](../../../../../tools/variation/position_profiles/nut_preview.json)。[旧螺栓图](bolt.png)和[旧螺母图](nut.png)仅供回溯。

旧测试把分支自身 HEAD 当作 main。新测试固定真实 base，单列原有的按控制步计数改动。实测原生 SeatNut 与 Long 在 reset 时第 18 列从 main 的 1 变为 0，SeatNut 保持一步后从 2 变为 1。其余对照字段一致。阈值仍为 5。原边界录像输入超出当时的候选矩形，保留在原生入口复核。矩形入口改用合法中心点和保持动作。

存储、载入、同帧重读、下一步实测分别为 1/1/1/2、4/4/4/5、5/5/5/6。原生与矩形计数 6/6，旧格式 4/4，物理恢复 6/6。新回合重置时钟，严格全状态相等为 0/6，差异只出现在记录中的时钟列。详见原件 counter.json，含逐步成功标志。

### 原候选范围的提交者复验

| 项目 | 实测和限制 | 原件 |
|---|---|---|
| 默认初始化 | 同一资产、seed 717，无位置选项。原生各任务复位，短任务再保持一步。与 main 的逐字段差异 3 处，详见 run.json | main.json、native.json |
| 固定请求 | PhysX CPU 与 CUDA 均为单场景。每端 28 条合法请求通过，向边外 1 mm 的 8 条均拒绝。十进制世界坐标与实测根 XY 最大分量差 1.19e-08 m，偏航最大误差 1.7e-05° | cpu.json、cuda.json |
| 静置 | 每端 8 个短任务输入保持初始手姿五个控制步。最大根位移 4.050 mm，见 bolt / N1。量测包含重力落座，移动后的物体以现场为准 | after_five_holds |
| 双向局部 reset | 两个 CUDA 场景，先单步区分控制目标，快照之间只重置一行。短任务 6 个方向均通过。含两行前后位姿、未选状态摘要、RGB、位置记录和随机序列。Long 另按单场景核对 | pairs.json |
| 静态接近 | 8/8 个短任务参考点在 10 mm 内。仅食指位置，未限制末端方向和避障。超阈值行见 run.json | approach.json |
| 注册与重播 | 分支测试 35 项、组合测试 89 项通过。固定／随机复现 22 项，部分请求与拒绝后回滚 6 项。分支与组合 CPU 逐点原件 SHA-256 一致 | tests.json、replay.json、sampling.json |

Long 的四角和边中点逐物体改变 XY，其余根固定在中心。相对偏航为零。另测操作表指定的偏航和组合。位置误差限 0.01 mm，方向误差限 0.002°。两种后端均使用相同请求和 seed。双环境隔离使用独立输入。原生点、候选中心和困难点的用途不同。

接近检查使用任务的原始关节位置和限位，固定手指，用 7 个臂关节求解食指参考点。目标为操作点沿世界 Z 上移指定距离，逐行记录目标、偏移、解和实测指尖。求解后在场景内核对运动学并恢复。未执行求解姿态之间的轨迹。静置与复位数据不能用作操作成功率。

## 复现和范围限制

[受测提交](https://github.com/DennisXu626/DexArena-Variation/commit/aa40aeb9e357ee2a1e7edeb3f02edfb1b42b7e2a)，目标 [main](https://github.com/DennisXu626/DexArena-Variation/commit/00cc8e0469207afa03e49981fa65aa5cb2d144fe)。四支本地组合树 `6b63e475a41b1cb3bf19fd4381351df0184f81cd`。该轮测试后只更新了归档和说明。运行文件 Git 标识、参数、环境、SDK 摘要、输入及原件摘要见 [run.json](run.json) 和 [资产清单](asset-index.zip)。原生资产没有独立包版本号。Windows 本机串行使用 RTX 4070 Laptop，不涉及服务器调度。CPU 与 CUDA 使用各自记录的 SAPIEN 环境。

```bash
python -m unittest discover -s tests -p test_position_review_contract.py
python -m tools.variation.position_profiles.verify nut_bolt --output replay.json
python -m tools.variation.position_profiles.verify_sampling nut_bolt sampling.json
python -m tools.variation.position_profiles.review_points nut_bolt --output cpu.json
python -m tools.variation.position_profiles.review_approach nut_bolt --output approach.json
```

Windows CUDA 使用仓库的 `tools/variation/sapien_sdk/native_lock/tools/run_task_check.py`，指定已安装的私有 SDK、PhysX 目录、artifact 和独立输出目录，以 `tools/variation/position_profiles/check_cuda.py` 为 checker，分别传入 `points nut_bolt` 和 `pairs nut_bolt`。在具备匹配 CUDA 环境的主机可用 `review_points nut_bolt --backend physx_cuda --output cuda.json` 和 `verify nut_bolt --paired --output pairs.json` 两个模块入口。原生对照脚本收录在原件包中，在原生与受测仓库分别运行 `python -m native_check nut_bolt output.json`，将解压脚本目录与仓库根加入 Python 路径。

[历史范围和恢复说明](../manual/RESUME.md)按各自受测版本保存。历史双模式脚本只用于复核旧提交。当前对外入口为 `rectangular`。硬件、完整短任务成功率和四个困难双臂回合均待后续验证。

计数复现使用 `python -m tools.variation.position_profiles.verify_nut_restore counter.json`。保护逻辑单测需要 Git 本地能读取指定 main 对象。
