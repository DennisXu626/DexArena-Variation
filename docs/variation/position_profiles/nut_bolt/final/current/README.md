# 螺栓与螺母 · 当前复核

已完成人工审核。

本轮核对固定单环境的原生种子、关节与物体碰撞轮廓，38 份 CPU 状态与独立重采结果一致。原生与矩形 Long 都拒绝启用外观。关闭外观的八个入口均正常，三个短任务的原生和矩形入口启用后均新增一条记录。矩形 Long 双向局部复位 2/2。未选行 23 项读数与 8 对相机原帧完全一致。 [交叉核对与实测](audit/README.md#本轮交叉核对) · [前后反例](audit/association_controls.json)

[三维姿态及支撑](audit/README.md#三维姿态及支撑) · [CPU 支撑读数](audit/support.json) · [新旧反例](audit/spatial_controls.json)

[逐物体图与验证方法](audit/README.md) · [复算结果](audit/summary.json) · [偏航及关节读数](audit/angles.json)

2026-12-22　[操作步骤](../README.md) · [世界坐标图](../rectangles.svg) · [当前点表](../../operator_points.csv) · [原采集点表](points.csv) · [版本与摘要](run.json) · [原始回执](readbacks.zip)

原始采集提交 [efe83382fa9a](https://github.com/DennisXu626/DexArena-Variation/commit/efe83382fa9ada789d0ce779c942319584f9f9a4)，对照 [main 15ab57fd821d](https://github.com/DennisXu626/DexArena-Variation/commit/15ab57fd821dbc448948de65617755fc7d3d3349)。 本次受测代码 [f3188e352918](https://github.com/DennisXu626/DexArena-Variation/commit/f3188e35291881ec51c6f7218b40ac74beb3d0a4)，复算双端三维位姿并重采 CPU 碰撞轮廓与关节，版本差异见[本次证据](audit/revision.json)。

| 物体 | 位置 XY | 偏航 |
|---|---|---|
| 螺栓 | [四角、边中点和中心](audit/bolt-xy.png) | [端点与基准](audit/bolt-yaw.png) |
| 螺母 | [四角、边中点和中心](audit/nut-xy.png) | [端点与基准](audit/nut-yaw.png) |

## 当前范围与主相机

[同轴粗筛图](../coarse.svg) · [当前矩形图](../rectangles.svg)　运行 `python -m tools.variation.position_profiles.nut_review_figures` 可重绘两图。绘图环境使用 Python 3.11.9。

| 物体 | X（mm） | Y（mm） | 偏航 |
|---|---:|---:|---|
| 螺栓 | [-372, -5] | [161, 685] | ±30° |
| 螺母 | [-394, -40] | [-735, -146] | ±30° |

原生放置圆圆心为 (−120, 0) mm，半径为 100 mm。锁定时完整栓头须在圆内。初始螺栓、螺母的扫掠包络到圆的净距分别为 20.206 和 20.816 mm。 接口 XY 单位为米。旧 N1 螺栓 (60, 750) mm 已调整为 (−5, 685) mm。旧视频中 Y=21.36 mm，超出当前范围。

![螺栓与螺母的当前 Long 初始画面](scene.png)

[场景请求、读回与内外参](scene.json)来自 Long 的 `opposite`，1024 × 1024，垂直视场角 90°。显示相机独立于原生传感器，画面在第 0 步采集。未执行连续动作。

## 回归读数

[新回归与源文件摘要](audit/revision.json)　独立测试 84/84，四家族代码组合 212/212。下表的双端数据来自原始回执重新计算。

| 检查 | 结果 | 对应原件 |
|---|---|---|
| 位置及角度 | CPU、CUDA 各 36/36，各 28 条合法输入及 8 条向外 1 mm 拒绝 | [逐点表](audit/points.csv)及包内 cpu.json、cuda.json |
| 实测位姿 | 最大 XY 分量误差 1.43051e-08 m，最大角误差 1.8026e-05° | [逐项复算](audit/summary.json) |
| 初始手姿保持五步 | 短任务最大根位移 CPU 4.070 mm、CUDA 3.362 mm，包含重力落座 | after_five_holds |
| Long 双环境局部复位 | 2/2，未选行状态和所有相机一致 | [双向读数](audit/long-pairs.json) · [原帧](audit/long-frames.zip) · [SDK 与摘要](audit/long-frames.json) |
| 短任务双环境局部复位 | 6/6，只重置 env0 和只重置 env1 分列 | [选中及未选行](pairs.json) · [原始 PNG](frames.zip) · [文件摘要](frames.json) |
| 固定与随机重放 | 22/22，抽样及拒绝回滚 6/6 | replay.json、sampling.json |
| 静态指尖接近 | 8/8 在 10 mm 内，最大误差 0.0018 mm | approach.json |
| 原生默认 | seed 717，四任务复位及三个短任务首步对照 main 逐字段一致 | [main](audit/base.json) · [本版](audit/native.json) |
| 家族与共用测试 | 84/84，含种子、关节与轮廓反例 | [本轮记录](audit/revision.json) |

重放 34 个实测角略超 ±30° 的交接样本及两个显式端点，36/36 姿态和布局一致。默认原生入口沿用 main 的计数时序。仅显式 shared_table 和 rectangular 按真实控制步计数，退出阈值仍为 5。载入时新回合时钟归零。

**交接角度与重放**　[逐样本对照](donors.json)保留每次输入、实测姿态和重放结果。显式命令限 ±30°。省略角度会继承原生交接四元数、倾角和速度。102 个样本中有 34 个落稳后的实测偏航略超该命令区间。样本 66 在 (−40, −735) mm 读回约 +30.032952°，将读回值写成命令会被拒绝。保留原请求和 donor_index，勿裁剪实测角。单环境 SeatNut 的复现方式如下。

```python
from tools.variation.position_profiles.nut_bolt import seat_nut_replay

point = dict(axis_uv=[0.5, 0.5], nut_xy_m=[-0.04, -0.735], donor_index=66)
_, info = env.reset(seed=717, options={"profile_layout": {"0": point}})
seed, options = seat_nut_replay(info["profile_layout"]["0"])
_, replay = env.reset(seed=seed, options=options)
```

默认原生入口沿用 main 的计数时序。仅显式 shared_table 和 rectangular 按真实控制步计数，退出阈值仍为 5。 [保存、恢复和同帧复读](audit/restore.json)的 original 对应显式 shared_table。计数与物理各 6/6，旧格式 4/4，含时钟全状态严格一致 0/6。详见[差异说明](audit/README.md)。

## 复现

从仓库根目录执行。Windows 本机 RTX 4070 Laptop，Python 3.10.22，CPU 为 SAPIEN 3.0.3，CUDA 采用 `3.0.3+dexarena.gpu1.wininterop7`。硬件信息、依赖、提交及归档成员摘要见 [run.json](run.json)。原生资产无独立发行号，资产清单和 SDK 二进制摘要分别见包内 assets.json 和 sdk/。单测日志隐去本地解释器路径。

```sh
python -m tools.variation.position_profiles.review_points nut_bolt --output cpu.json
python -m tools.variation.position_profiles.verify nut_bolt --output replay.json
python -m tools.variation.position_profiles.verify_sampling nut_bolt sampling.json
python -m tools.variation.position_profiles.review_approach nut_bolt --output approach.json
python -m tools.variation.position_profiles.review_frame nut_bolt opposite scene.png
python -m tools.variation.position_profiles.verify_nut_donors donors.json
python -m tools.variation.position_profiles.verify_nut_restore restore.json
python -m unittest discover -s tests -p 'test_nut*.py'
python -m unittest discover -s tests -p 'test_position_review*.py'
```

CUDA 启动器为 `tools/variation/sapien_sdk/native_lock/tools/run_task_check.py`。将下列占位目录指向已安装的对应私有 SDK。切换为 `points nut_bolt` 可复核点表，输出目录另选。载入对照包含原生边界录制和矩形入口保持动作。

```sh
python tools/variation/sapien_sdk/native_lock/tools/run_task_check.py --repo-root . --checker tools/variation/position_profiles/check_cuda.py --sapien-root SDK --artifact ARTIFACT_JSON --physx-gpu-dir PHYSX --output OUTPUT pairs nut_bolt
```

`pairs` 现在包含短任务和 Long，仅运行 Long 可用 `long-pairs`。双环境使用 PhysX CUDA、GPU RGB、pd_joint_pos、reconfiguration_freq=0。完整复位 seed 17，局部复位不传 seed。每次取图同步 CUDA，立即复制像素并校验 PNG 与观测摘要。图片按 RGB 字节的 SHA-256 去重，PNG 文件本身的 SHA-256 单列于 [frames.json](frames.json)。未选行任一通道变化即失败。

从原件包解出 `native_check.py`，将仓库根及解压目录加入 PYTHONPATH，在上述 main 和受测提交分别运行 `python -m native_check nut_bolt result.json`。旧回执仅用于其原版本与原输入。
