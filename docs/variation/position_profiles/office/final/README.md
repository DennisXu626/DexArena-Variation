# 办公桌最终位置范围

[当前验证及高清实景](current/README.md) · [双端逐点读数](current/points.csv) · [复位回执](current/pairs.json) · [展示页](../../../evidence/office_workspace/boundary-review/index.html)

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

## 历史验证记录（仅供回溯）

下文及[逐点读回](points.csv)、[版本](run.json)、[原件](readbacks.zip)对应[调整前的候选范围](../../../../../tools/variation/position_profiles/office_preview.json)。

[上轮 R2 反例](https://github.com/DennisXu626/DexArena-Variation/pull/43#pullrequestreview-6085314815)的标记曾在未选行沿两轴各移动约 20 mm。[按行修复](https://github.com/DennisXu626/DexArena-Variation/commit/50e5b81f17a2a1f03107a21c1a7c11bd01f92e8e)后，在原候选范围复验。TypeKeys 使用型号 13106、噪声 0、seed 717、两行 near/original，随后只换 env1 至 far 与外壳 variant_1、键帽 variant_2，局部重置省略 seed，再只换 env0。新 near/far 的世界 XY 为 (−242,594.5) 和 (−43,594.5) mm。原生 nominal 对照保留历史语义，矩形入口反向使用当前中心。

原审查器对三个短任务共 6 个方向通过。另一个标记检查器对原生和矩形入口各 2 个方向通过。10 条记录含重复对照，未选行 36 对原帧逐像素一致，evaluate/get_obs 回调中的活动控制目标差值为 0。选中外观以实景及材质绑定核对。见 [方向和姿态](r2/held.json)、[原始 JSON 与回调](r2/records.zip)、[帧名映射](r2/files.json) 及 [去重原帧](r2/frames)。每个映射值均为原 PNG 文件摘要。独立审阅结论由维护方记录。

### 原候选范围的提交者复验

| 项目 | 实测和限制 | 原件 |
|---|---|---|
| 默认初始化 | 同一资产、seed 717，无位置选项。原生各任务复位，短任务再保持一步。与 main 的逐字段差异 0 处，详见 run.json | main.json、native.json |
| 固定请求 | PhysX CPU 与 CUDA 均为单场景。每端 37 条合法请求通过，向边外 1 mm 的 12 条均拒绝。十进制世界坐标与实测根 XY 最大分量差 2.86e-08 m，偏航最大误差 6.27e-06° | cpu.json、cuda.json |
| 静置 | 每端 9 个短任务输入保持初始手姿五个控制步。最大根位移 0.000 mm，见 mouse / edge。量测包含重力落座，移动后的物体以现场为准 | after_five_holds |
| 双向局部 reset | 两个 CUDA 场景，先单步区分控制目标，快照之间只重置一行。短任务 6 个方向均通过。含两行前后位姿、未选状态摘要、RGB、位置记录和随机序列。Long 另按单场景核对 | pairs.json |
| 静态接近 | 7/9 个短任务参考点在 10 mm 内。仅食指位置，未限制末端方向和避障。超阈值行见 run.json | approach.json |
| 注册与重播 | 分支测试 33 项、组合测试 89 项通过。固定／随机复现 23 项，部分请求与拒绝后回滚 4 项。分支与组合 CPU 逐点原件 SHA-256 一致 | tests.json、replay.json、sampling.json |

Long 的四角和边中点逐物体改变 XY，其余根固定在中心。相对偏航为零。另测操作表指定的偏航和组合。位置误差限 0.01 mm，方向误差限 0.002°。两种后端均使用相同请求和 seed。双环境隔离使用独立输入。原生点、候选中心和困难点的用途不同。

接近检查使用任务的原始关节位置和限位，固定手指，用 7 个臂关节求解食指参考点。目标为操作点沿世界 Z 上移指定距离，逐行记录目标、偏移、解和实测指尖。求解后在场景内核对运动学并恢复。未执行求解姿态之间的轨迹。静置与复位数据不能用作操作成功率。

## 复现和范围限制

[受测提交](https://github.com/DennisXu626/DexArena-Variation/commit/d1122f45ba00438ae9da8cf5a3b353ca2e956149)，目标 [main](https://github.com/DennisXu626/DexArena-Variation/commit/00cc8e0469207afa03e49981fa65aa5cb2d144fe)。四支本地组合树 `6b63e475a41b1cb3bf19fd4381351df0184f81cd`。仅归档和说明随后更新。运行文件 Git 标识、参数、环境、SDK 摘要、输入及原件摘要见 [run.json](run.json) 和 [资产清单](asset-index.zip)。原生资产没有独立包版本号。Windows 本机串行使用 RTX 4070 Laptop，不涉及服务器调度。CPU 与 CUDA 使用各自记录的 SAPIEN 环境。

```bash
python -m unittest discover -s tests -p test_position_review_contract.py
python -m tools.variation.position_profiles.verify office --output replay.json
python -m tools.variation.position_profiles.verify_sampling office sampling.json
python -m tools.variation.position_profiles.review_points office --output cpu.json
python -m tools.variation.position_profiles.review_approach office --output approach.json
```

Windows CUDA 使用仓库的 `tools/variation/sapien_sdk/run_task_check.py`，指定已安装的私有 SDK、PhysX 目录、artifact 和独立输出目录，以 `tools/variation/position_profiles/check_cuda.py` 为 checker，分别传入 `points office` 和 `pairs office`。在具备匹配 CUDA 环境的主机可用 `review_points office --backend physx_cuda --output cuda.json` 和 `verify office --paired --output pairs.json` 两个模块入口。原生对照脚本收录在原件包中，在原生与受测仓库分别运行 `python -m native_check office_desk output.json`，将解压脚本目录与仓库根加入 Python 路径。

[历史范围和恢复说明](../PREVIEW-RECOVERY.md)按各自受测版本保存。历史双模式脚本只用于复核旧提交。当前对外入口为 `rectangular`。硬件、完整短任务成功率和四个困难双臂回合均待后续验证。

标记回归给 CUDA 检查器分别传入 `original office` 与 `rectangular office`。三任务历史检查器在原件包中以 `office_check.py` 保存，复现时放到 `tools/variation/check_office_r2.py`，同一启动器传入 `--task TypeKeys`、`--task ClickMouse` 或 `--task OpenLaptop`。
