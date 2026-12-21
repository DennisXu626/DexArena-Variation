# 办公桌 · 当前复核

2026-12-22　[操作步骤](../README.md) · [世界坐标图](../rectangles.svg) · [当前点表](../../operator_points.csv) · [逐点读数](points.csv) · [版本与摘要](run.json) · [原始回执](readbacks.zip)

受测提交 [3b1099f6efb8](https://github.com/DennisXu626/DexArena-Variation/commit/3b1099f6efb82731f248de3148e70b696266d9aa)，对照 [main 15ab57fd821d](https://github.com/DennisXu626/DexArena-Variation/commit/15ab57fd821dbc448948de65617755fc7d3d3349)。 后续交付只更新展示及证据文件。以下数据仅覆盖已测输入。

## 当前范围与主相机

[同轴粗筛图](../../../../evidence/office_workspace/boundary-review/preview/original.svg) · [当前矩形图](../rectangles.svg)

| 物体 | X（mm） | Y（mm） | 偏航 |
|---|---:|---:|---|
| 键盘 | [-242, -102] | [499, 639] | ±30° |
| 笔记本 | [-201, 79] | [-223, -22] | ±30° |
| 鼠标 | [-338, -80] | [-795, -601] | ±30° |

键盘、笔记本、鼠标沿 +Y 到 −Y 排列。偏航相对原生基准，鼠标另含 180°。开盖保留完整扫掠与三维净距检查，俯视轮廓可以重叠。 接口 XY 单位为米。旧 O3 鼠标 (−30, −845) mm 已调整为 (−80, −795) mm，邻物坐标也已变化。

![办公桌的当前 Long 初始画面](scene.png)

[场景请求、读回与内外参](scene.json)来自 Long 的 `edge`，1024 × 1024，垂直视场角 90°。显示相机独立于原生传感器，画面在第 0 步采集。未执行连续动作。

## 回归读数

[发布前组合测试及页面检查](integration.json)　四支以当前 main 为底逐文件叠加，重名修改内容相同。家族及通用测试去重后 198/198。另在各支独立复测，并核对 1280 和 390 像素宽度的展示页。组合目录只用于测试。

| 检查 | 结果 | 对应原件 |
|---|---|---|
| 位置及角度 | CPU、CUDA 各 49/49，各 37 条合法输入及 12 条向外 1 mm 拒绝 | [逐点表](points.csv)及包内 cpu.json、cuda.json |
| 物体根位姿 | 最大 XY 分量误差 1.6689e-08 m，最大偏航误差 6.2700e-06° | poses_xyz_wxyz 与角度读数 |
| 初始手姿保持五步 | 短任务最大根位移 CPU 0.000 mm、CUDA 0.000 mm，包含重力落座 | after_five_holds |
| 双环境局部复位 | 6/6，只重置 env0 和只重置 env1 分列 | [选中及未选行](pairs.json) · [原始 PNG](frames.zip) · [文件摘要](frames.json) |
| 固定与随机重放 | 23/23，抽样及拒绝回滚 4/4 | replay.json、sampling.json |
| 静态指尖接近 | 9/9 在 10 mm 内，最大误差 0.0693 mm | approach.json |
| 原生默认 | seed 717，各阶段复位，短任务再执行保持一步。原生对照逐字段无差异。 | main.json、native.json |
| 家族与共用测试 | 38/38，包含单像素变化反例 | unit.log |

TypeKeys 原生、矩形入口各 2/2。未选行 16 对画面逐像素一致，状态和回调期间控制目标最大差为 0。标记位置最大误差小于 0.000096 mm。

**复核原反例**　[原审阅记录](https://github.com/DennisXu626/DexArena-Variation/pull/43#pullrequestreview-6085314815)涉及未选行目标键标记移动。[按行修复](https://github.com/DennisXu626/DexArena-Variation/commit/50e5b81f17a2a1f03107a21c1a7c11bd01f92e8e)已包含在本次受测代码。TypeKeys 型号 13106，噪声 0，seed 717，双行从 near 与 original 开始。只将 env1 改为 far、外壳 variant_1、键帽 variant_2，局部复位省略 seed。反向只重置 env0，原生入口使用 nominal，矩形入口使用当前中心。

[原生回调及位姿](marker-original.json) · [矩形回调及位姿](marker-rectangular.json) · [专项原帧](markers.zip)。每条记录包括选中行的同姿态原色对照、材质绑定、标记位置及回调内的控制目标。请原审阅人独立确认。

## 人工接手

当前 O3 鼠标位于 (−80, −795) mm。原审阅人的标记漂移反例已复测，当前边角的连续人工动作仍待操作者记录。 先试 O3 鼠标左键，再试 O1 右手开盖与 O2 打字。最后用 edge 检查两臂同时接近及退让。 请操作者另存完整请求、首个受阻动作、抓持及原生判定。本轮未采集新的人工动作、长任务成功率、真实交接或硬件结果。静态接近仅检查几何误差。

## 复现

从仓库根目录执行。Windows 本机 RTX 4070 Laptop，Python 3.10.22，CPU 为 SAPIEN 3.0.3，CUDA 采用 `3.0.3+dexarena.gpu1.wininterop5`。硬件信息、依赖、提交及归档成员摘要见 [run.json](run.json)。原生资产无独立发行号，资产清单和 SDK 二进制摘要分别见包内 assets.json 和 sdk/。单测日志隐去本地解释器路径。

```sh
python -m tools.variation.position_profiles.review_points office --output cpu.json
python -m tools.variation.position_profiles.verify office --output replay.json
python -m tools.variation.position_profiles.verify_sampling office sampling.json
python -m tools.variation.position_profiles.review_approach office --output approach.json
python -m tools.variation.position_profiles.review_frame office edge scene.png
python -m unittest discover -s tests -p 'test_office*.py'
python -m unittest discover -s tests -p 'test_position_review*.py'
```

CUDA 启动器为 `tools/variation/sapien_sdk/run_task_check.py`。将下列占位目录指向已安装的对应私有 SDK。切换为 `points office` 可复核点表，输出目录另选。标记专项另传 `original office` 和 `rectangular office`，每项使用单独的输出目录。

```sh
python tools/variation/sapien_sdk/run_task_check.py --repo-root . --checker tools/variation/position_profiles/check_cuda.py --sapien-root SDK --artifact ARTIFACT_JSON --physx-gpu-dir PHYSX --output OUTPUT pairs office
```

双环境使用 PhysX CUDA、GPU RGB、pd_joint_pos、reconfiguration_freq=0。完整复位 seed 17，局部复位不传 seed。每次取图同步 CUDA，立即复制像素并校验 PNG 与观测摘要。图片按 RGB 字节的 SHA-256 去重，PNG 文件本身的 SHA-256 单列于 [frames.json](frames.json)。未选行任一通道变化即失败。

从原件包解出 `native_check.py`，将仓库根及解压目录加入 PYTHONPATH，在上述 main 和受测提交分别运行 `python -m native_check office_desk result.json`。旧回执仅用于其原版本与原输入。
