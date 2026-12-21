# 螺栓与螺母 · 当前复核

2026-12-22　[操作步骤](../README.md) · [世界坐标图](../rectangles.svg) · [当前点表](../../operator_points.csv) · [逐点读数](points.csv) · [版本与摘要](run.json) · [原始回执](readbacks.zip)

受测提交 [efe83382fa9a](https://github.com/DennisXu626/DexArena-Variation/commit/efe83382fa9ada789d0ce779c942319584f9f9a4)，对照 [main 15ab57fd821d](https://github.com/DennisXu626/DexArena-Variation/commit/15ab57fd821dbc448948de65617755fc7d3d3349)。 后续变更限于展示页、绘图脚本和回执，运行逻辑与任务检查器一致。以下数据仅覆盖已测输入。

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

[发布前组合测试及页面检查](integration.json)　四支以当前 main 为底逐文件叠加，重名修改内容相同。家族及通用测试去重后 198/198。另在各支独立复测，并核对 1280 和 390 像素宽度的展示页。组合目录只用于测试。

| 检查 | 结果 | 对应原件 |
|---|---|---|
| 位置及角度 | CPU、CUDA 各 36/36，各 28 条合法输入及 8 条向外 1 mm 拒绝 | [逐点表](points.csv)及包内 cpu.json、cuda.json |
| 物体根位姿 | 最大 XY 分量误差 1.4305e-08 m，最大偏航误差 1.6954e-05° | poses_xyz_wxyz 与角度读数 |
| 初始手姿保持五步 | 短任务最大根位移 CPU 4.070 mm、CUDA 3.362 mm，包含重力落座 | after_five_holds |
| 双环境局部复位 | 6/6，只重置 env0 和只重置 env1 分列 | [选中及未选行](pairs.json) · [原始 PNG](frames.zip) · [文件摘要](frames.json) |
| 固定与随机重放 | 22/22，抽样及拒绝回滚 6/6 | replay.json、sampling.json |
| 静态指尖接近 | 8/8 在 10 mm 内，最大误差 0.0018 mm | approach.json |
| 原生默认 | seed 717，各阶段复位，短任务再执行保持一步。原生对照有 3 个计数读数差异，详见下方。 | main.json、native.json |
| 家族与共用测试 | 71/71，包含单像素变化反例 | unit.log |

重放 34 个实测角略超 ±30° 的交接样本及两个显式端点，36/36 姿态和布局一致。原生退出计数按真实控制步更新，阈值仍为 5。载入时新回合时钟归零。

**交接角度与重放**　[逐样本对照](donors.json)保留每次输入、实测姿态和重放结果。显式命令限 ±30°。省略角度会继承原生交接四元数、倾角和速度。102 个样本中有 34 个落稳后的实测偏航略超该命令区间。样本 66 在 (−40, −735) mm 读回约 +30.032952°，将读回值写成命令会被拒绝。保留原请求和 donor_index，勿裁剪实测角。单环境 SeatNut 的复现方式如下。

```python
from tools.variation.position_profiles.nut_bolt import seat_nut_replay

point = dict(axis_uv=[0.5, 0.5], nut_xy_m=[-0.04, -0.735], donor_index=66)
_, info = env.reset(seed=717, options={"profile_layout": {"0": point}})
seed, options = seat_nut_replay(info["profile_layout"]["0"])
_, replay = env.reset(seed=seed, options=options)
```

**原生计数变化，提请维护者单独确认**　SeatNut 和 Long 复位时状态列 18 从 main 的 1 变为 0，SeatNut 保持一步后从 2 变为 1。重复读取同一控制帧不再增加退出计数，退出阈值仍为 5。此行为也作用于原生任务。本次保留既有按步计数修复，未改动成功公式、物理参数或计数阈值。

[恢复与时钟读数](restore.json)中，矩形入口保存、载入、同帧重读、下一步的计数依次为 1/1/1/2、4/4/4/5、5/5/5/6。原生及矩形计数 6/6，旧状态 4/4，物理恢复 6/6。含时钟全状态严格相等 0/6，三个短任务各自的时钟差异列为 23、21、1。

## 人工接手

此前 N2 约 −30° 入轴松手后触发原生成功，未录影。操作者记录过三次跟随受阻和一次手柄跳变后恢复，其他边界仍待复核。 先试 N1 与螺栓 Y=161 mm 边，再试 N2、N3 的抓取及入轴。确认栓头锁定，松手后检查螺母是否仍处于啮合状态。 请操作者另存完整请求、首个受阻动作、抓持及原生判定。本轮未采集新的人工动作、长任务成功率、真实交接或硬件结果。静态接近仅检查几何误差。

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

双环境使用 PhysX CUDA、GPU RGB、pd_joint_pos、reconfiguration_freq=0。完整复位 seed 17，局部复位不传 seed。每次取图同步 CUDA，立即复制像素并校验 PNG 与观测摘要。图片按 RGB 字节的 SHA-256 去重，PNG 文件本身的 SHA-256 单列于 [frames.json](frames.json)。未选行任一通道变化即失败。

从原件包解出 `native_check.py`，将仓库根及解压目录加入 PYTHONPATH，在上述 main 和受测提交分别运行 `python -m native_check nut_bolt result.json`。旧回执仅用于其原版本与原输入。
