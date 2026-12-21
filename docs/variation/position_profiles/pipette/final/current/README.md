# 移液 · 当前复核

已完成人工审核。

本轮核对固定单环境的原生种子、关节与物体碰撞轮廓，46 份 CPU 状态与独立重采结果一致。倾斜枪尖按半径 3.5 mm 的端面最低点核对。12 个采样布局全部通过，抬升和下沉反例共 24 个，全部拒绝。矩形 Long 双向局部复位 2/2。未选行 23 项读数与 6 对相机原帧完全一致。 [交叉核对与实测](audit/README.md#本轮交叉核对) · [前后反例](audit/association_controls.json)

[三维姿态及支撑](audit/README.md#三维姿态及支撑) · [CPU 支撑读数](audit/support.json) · [新旧反例](audit/spatial_controls.json)

[逐物体图与验证方法](audit/README.md) · [复算结果](audit/summary.json) · [偏航及关节读数](audit/angles.json)

2026-12-22　[操作步骤](../README.md) · [世界坐标图](../rectangles.svg) · [当前点表](../../operator_points.csv) · [原采集点表](points.csv) · [版本与摘要](run.json) · [原始回执](readbacks.zip)

原始采集提交 [20c22e934f4c](https://github.com/DennisXu626/DexArena-Variation/commit/20c22e934f4cd6a96cf9a762d7931eaf22990cc1)，对照 [main 15ab57fd821d](https://github.com/DennisXu626/DexArena-Variation/commit/15ab57fd821dbc448948de65617755fc7d3d3349)。 本次受测代码 [f523b0637953](https://github.com/DennisXu626/DexArena-Variation/commit/f523b06379534848effc0d381cc8979d13f90416)，复算双端三维位姿并重采 CPU 碰撞轮廓与关节，版本差异见[本次证据](audit/revision.json)。

| 物体 | 位置 XY | 偏航 |
|---|---|---|
| 枪架 | [四角、边中点和中心](audit/stand-xy.png) | [端点与基准](audit/stand-yaw.png) |
| 样品杯 | [四角、边中点和中心](audit/cup-xy.png) | 固定 |
| 试管架 | [四角、边中点和中心](audit/rack-xy.png) | [端点与基准](audit/rack-yaw.png) |

## 当前范围与主相机

[同轴粗筛图](../coarse.svg) · [当前矩形图](../rectangles.svg)　运行 `python -m tools.variation.pipette_stage_page` 可重绘两图。绘图环境使用 Python 3.11.9。

| 物体 | X（mm） | Y（mm） | 偏航 |
|---|---:|---:|---|
| 枪架 | [-340, -81] | [8, 165] | 60° – 120° |
| 样品杯 | [-361, -124] | [-622, -165] | 固定 |
| 试管架 | [-325, -151] | [360, 650] | ±30° |

枪架使用世界偏航，样品杯偏航固定。0–8 号孔随试管架旋转，孔距 35 mm，中心孔为 4。管在孔内与本架脚、柱的必要配合仍须无穿透，离孔后恢复 20 mm 净距。 接口 XY 单位为米。原粗筛与当前范围重合，保留已审范围、点表及实际管口与旋转坐标对照。

![移液的当前 Long 初始画面](scene.png)

[场景请求、读回与内外参](scene.json)来自 Long 的 `outer`，1024 × 1024，垂直视场角 90°。显示相机独立于原生传感器，画面在第 0 步采集。未执行连续动作。

## 回归读数

[新回归与源文件摘要](audit/revision.json)　独立测试 50/50，四家族代码组合 212/212。下表的双端数据来自原始回执重新计算。

| 检查 | 结果 | 对应原件 |
|---|---|---|
| 位置及角度 | CPU、CUDA 各 48/48，各 36 条合法输入及 12 条向外 1 mm 拒绝 | [逐点表](audit/points.csv)及包内 cpu.json、cuda.json |
| 实测位姿 | 最大 XY 分量误差 2.66966e-08 m，最大角误差 6.77166e-06° | [逐项复算](audit/summary.json) |
| 初始手姿保持五步 | 短任务最大根位移 CPU 7.261 mm、CUDA 7.274 mm，包含重力落座 | after_five_holds |
| Long 双环境局部复位 | 2/2，未选行状态和所有相机一致 | [双向读数](audit/long-pairs.json) · [原帧](audit/long-frames.zip) · [SDK 与摘要](audit/long-frames.json) |
| 短任务双环境局部复位 | 4/4，只重置 env0 和只重置 env1 分列 | [选中及未选行](pairs.json) · [原始 PNG](frames.zip) · [文件摘要](frames.json) |
| 固定与随机重放 | 19/19，抽样及拒绝回滚 3/3 | replay.json、sampling.json |
| 静态指尖接近 | 8/8 在 10 mm 内，最大误差 0.0022 mm | approach.json |
| 原生默认 | seed 717，各阶段复位，短任务再执行保持一步。原生对照逐字段无差异。 | main.json、native.json |
| 家族与共用测试 | 50/50，含种子、关节与轮廓反例 | [本轮记录](audit/revision.json) |

逐孔取一个角度，九孔位置均正确，四个非法孔值均拒绝。P2 和枪架左手远角三个角度通过复位及五步保持检查。排液保持时枪体最大位移 7.274 mm，接枪前应重新读取实测姿态。

**孔位与初态**　[逐孔实测及四个补测位置](holes.json)在 (−151, 650) mm 逐孔指定偏航。8 号孔 −14.118° 的试管根 XY 约为 (−108.520, 675.406) mm。九孔最大 XY 误差小于 0.000030 mm。非法输入 −1、9、true、2.4 均被拒绝。P2 与左手枪架 60°、90°、120° 测了实物复位和五步保持。本表仅覆盖记录的孔角组合。

## 复现

从仓库根目录执行。Windows 本机 RTX 4070 Laptop，Python 3.10.22，CPU 为 SAPIEN 3.0.3，CUDA 采用 `3.0.3+dexarena.gpu1.wininterop5`。硬件信息、依赖、提交及归档成员摘要见 [run.json](run.json)。原生资产无独立发行号，资产清单和 SDK 二进制摘要分别见包内 assets.json 和 sdk/。单测日志隐去本地解释器路径。

```sh
python -m tools.variation.position_profiles.review_points pipette --output cpu.json
python -m tools.variation.position_profiles.verify pipette --output replay.json
python -m tools.variation.position_profiles.verify_sampling pipette sampling.json
python -m tools.variation.position_profiles.review_approach pipette --output approach.json
python -m tools.variation.position_profiles.review_frame pipette outer scene.png
python -m tools.variation.position_profiles.verify_tube_positions holes.json
python -m unittest discover -s tests -p 'test_pipette*.py'
python -m unittest discover -s tests -p 'test_position_review*.py'
```

CUDA 启动器为 `tools/variation/sapien_sdk/run_task_check.py`。将下列占位目录指向已安装的对应私有 SDK。切换为 `points pipette` 可复核点表，输出目录另选。九孔补测使用 CPU，独立于双端点位统计。

```sh
python tools/variation/sapien_sdk/run_task_check.py --repo-root . --checker tools/variation/position_profiles/check_cuda.py --sapien-root SDK --artifact ARTIFACT_JSON --physx-gpu-dir PHYSX --output OUTPUT pairs pipette
```

`pairs` 现在包含短任务和 Long，仅运行 Long 可用 `long-pairs`。双环境使用 PhysX CUDA、GPU RGB、pd_joint_pos、reconfiguration_freq=0。完整复位 seed 17，局部复位不传 seed。每次取图同步 CUDA，立即复制像素并校验 PNG 与观测摘要。图片按 RGB 字节的 SHA-256 去重，PNG 文件本身的 SHA-256 单列于 [frames.json](frames.json)。未选行任一通道变化即失败。

从原件包解出 `native_check.py`，将仓库根及解压目录加入 PYTHONPATH，在上述 main 和受测提交分别运行 `python -m native_check pipette_transfer result.json`。旧回执仅用于其原版本与原输入。
