# 移液 · 待遥操审核的最终候选矩形

[场景、粗筛和包络](../../../evidence/pipette_workspace/boundary-review/index.html) · [运行参数](../../../../../tasks/pipette_transfer/rectangular_bounds.json) · [操作与反馈表](../operator_points.csv) · [逐点实测](points.csv) · [版本](run.json) · [原始读回](readbacks.zip)

2026-12-13。世界 XY 单位为 mm，接口使用 m，偏航用度。适用 `AspirateLiquid`、`DispenseLiquid` 及 Long 的复位。范围冻结供人工试用。操作者负责确认可达性、抓持、碰撞和连续交接。维护者保留原自动筛选记录，人工反馈独立保存。

| 物体及单独范围图 | X | Y |
|---|---:|---:|
| [stand](stand.png) | [-340, -81] | [8, 165] |
| [cup](cup.png) | [-361, -124] | [-622, -165] |
| [rack](rack.png) | [-325, -151] | [360, 650] |

P1 检查右手取枪、导向和归架。P2 检查入杯。P3、P4 分别检查 +30° 孔 0 和 −15° 孔 8。管口随架角旋转，九孔均可指定。右手归枪、停稳、释放后再由左手取枪。

保留枪架避开左手初姿后的粗筛边界。枪架 60°–120°，试管架 −30°–30°。枪尖偏移和倾斜仍须满足两层导向及支撑。P3 与 P4 的试管实测 XY 分别约为 (−337.811,602.189) 和 (−108.134,384.749) mm。外孔遇阻时固定架位，先换中心孔 4，再单独调整角度。独立排液起点不能证明归枪成功。

## 操作步骤

从仓库根目录运行。首行复现候选对照，第二行复现困难点，第三行打开双臂预览。省略位置变化时使用原生 Gym ID。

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

表中所有人工结果从 pending 开始。记录第一个受阻动作、接近侧、实际抓法、接触／滑落、交接、成功标志及视频帧号。遇阻先回到同阶段对照点，保持邻物不变。独立短任务复位和连续 Long 分开判断。

## 提交者复验

| 项目 | 实测和限制 | 原件 |
|---|---|---|
| 默认初始化 | 同一资产、seed 717，无位置选项。原生各任务复位，短任务再保持一步。与 main 的逐字段差异 0 处，详见 run.json | main.json、native.json |
| 固定请求 | PhysX CPU 与 CUDA 均为单场景。每端 36 条合法请求通过，向边外 1 mm 的 12 条均拒绝。十进制世界坐标与实测根 XY 最大分量差 2.67e-08 m，偏航最大误差 1.74e-05° | cpu.json、cuda.json |
| 静置 | 每端 8 个短任务输入保持初始手姿五个控制步。最大根位移 7.274 mm，见 pipette / outer。量测包含重力落座，移动后的物体以现场为准 | after_five_holds |
| 双向局部 reset | 两个 CUDA 场景，先单步区分控制目标，快照之间只重置一行。短任务 4 个方向均通过。含两行前后位姿、未选状态摘要、RGB、位置记录和随机序列。Long 另按单场景核对 | pairs.json |
| 静态接近 | 8/8 个短任务参考点在 10 mm 内。仅食指位置，未限制末端方向和避障。超阈值行见 run.json | approach.json |
| 注册与重播 | 分支测试 10 项、组合测试 89 项通过。固定／随机复现 19 项，部分请求与拒绝后回滚 3 项。分支与组合 CPU 逐点原件 SHA-256 一致 | tests.json、replay.json、sampling.json |

Long 的四角和边中点逐物体改变 XY，其余根固定在中心。枪架按 90°、中心孔 4，其余相对偏航为零。另测操作表指定的偏航和组合。位置误差限 0.01 mm，方向误差限 0.002°。两种后端均使用相同请求和 seed。双环境隔离使用独立输入。原生点、候选中心和困难点的用途不同。

接近检查使用任务的原始关节位置和限位，固定手指，用 7 个臂关节求解食指参考点。目标为操作点沿世界 Z 上移指定距离，逐行记录目标、偏移、解和实测指尖。求解后在场景内核对运动学并恢复。未执行求解姿态之间的轨迹。静置与复位数据不能用作操作成功率。

## 复现和范围限制

[受测提交](https://github.com/DennisXu626/DexArena-Variation/commit/288b2d3648c6b1134ebc738cc9d04623191baaed)，目标 [main](https://github.com/DennisXu626/DexArena-Variation/commit/00cc8e0469207afa03e49981fa65aa5cb2d144fe)。四支本地组合树 `6b63e475a41b1cb3bf19fd4381351df0184f81cd`。仅归档和说明随后更新。运行文件 Git 标识、参数、环境、SDK 摘要、输入及原件摘要见 [run.json](run.json) 和 [资产清单](asset-index.zip)。原生资产没有独立包版本号。Windows 本机串行使用 RTX 4070 Laptop，不涉及服务器调度。CPU 与 CUDA 使用各自记录的 SAPIEN 环境。

```bash
python -m unittest discover -s tests -p test_position_review_contract.py
python -m tools.variation.position_profiles.verify pipette --output replay.json
python -m tools.variation.position_profiles.verify_sampling pipette sampling.json
python -m tools.variation.position_profiles.review_points pipette --output cpu.json
python -m tools.variation.position_profiles.review_approach pipette --output approach.json
```

Windows CUDA 使用仓库的 `tools/variation/sapien_sdk/run_task_check.py`，指定已安装的私有 SDK、PhysX 目录、artifact 和独立输出目录，以 `tools/variation/position_profiles/check_cuda.py` 为 checker，分别传入 `points pipette` 和 `pairs pipette`。在具备匹配 CUDA 环境的主机可用 `review_points pipette --backend physx_cuda --output cuda.json` 和 `verify pipette --paired --output pairs.json` 两个模块入口。原生对照脚本收录在原件包中，在原生与受测仓库分别运行 `python -m native_check pipette_transfer output.json`，将解压脚本目录与仓库根加入 Python 路径。

[历史范围和恢复说明](../RECOVERY.md)按各自受测版本保存。历史双模式脚本只用于复核旧提交。当前对外入口为 `rectangular`。硬件、完整短任务成功率和四个困难双臂回合均待后续验证。本次没有重新计票或变更范围。
