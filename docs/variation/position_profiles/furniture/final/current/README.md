# 家具装配 · 当前复核

已完成人工审核。

本轮核对固定单环境的原生种子、关节与物体碰撞轮廓，40 份 CPU 状态与独立重采结果一致。Long 沿用原生单环境限制。短任务仍按两个环境分别复位。 [交叉核对与实测](audit/README.md#本轮交叉核对) · [前后反例](audit/association_controls.json)

[三维姿态及支撑](audit/README.md#三维姿态及支撑) · [CPU 支撑读数](audit/support.json) · [新旧反例](audit/spatial_controls.json)

[逐物体图与验证方法](audit/README.md) · [复算结果](audit/summary.json) · [偏航及关节读数](audit/angles.json)

2026-12-22　[操作步骤](../README.md) · [世界坐标图](../rectangles.svg) · [当前点表](../../operator_points.csv) · [原采集点表](points.csv) · [版本与摘要](run.json) · [原始回执](readbacks.zip)

原始采集提交 [1e44bf5d4aa8](https://github.com/DennisXu626/DexArena-Variation/commit/1e44bf5d4aa860274140be493400677d095b74c2)，对照 [main 15ab57fd821d](https://github.com/DennisXu626/DexArena-Variation/commit/15ab57fd821dbc448948de65617755fc7d3d3349)。另以 [42b8f282a0](https://github.com/DennisXu626/DexArena-Variation/commit/42b8f282a0cce3455963e5f28c395d4eb2cd6d1b) 补充单阶段对照，唯一增量为 `verify_furniture_rgb.py`。v7 点位复验和两版单阶段对照使用补充提交。 本次受测代码 [904b6fcb7317](https://github.com/DennisXu626/DexArena-Variation/commit/904b6fcb731786748f7601a88501fbc24715d24c)，复算双端三维位姿并重采 CPU 碰撞轮廓与关节，版本差异见[本次证据](audit/revision.json)。

| 物体 | 位置 XY | 偏航 |
|---|---|---|
| 板架 | [四角、边中点和中心](audit/rack-xy.png) | [端点与基准](audit/rack-yaw.png) |
| 散轨 | [四角、边中点和中心](audit/rail-xy.png) | [端点与基准](audit/rail-yaw.png) |

## 当前范围与主相机

[同轴粗筛图](../coarse.svg) · [当前矩形图](../rectangles.svg)　运行 `python -m tools.variation.position_profiles.furniture_stage_page` 可重绘两图。绘图环境使用 Python 3.10.22。

| 物体 | X（mm） | Y（mm） | 偏航 |
|---|---:|---:|---|
| 板架 | [-196, 95] | [265, 670] | ±30° |
| 散轨 | [-274, 27] | [-701, -298] | ±30° |

板架和散轨完整扫掠包络避开铺板区外扩 20 mm 的等距线。平板可压边，取走散轨后允许进入装配区。板材槽内偏移及倾角仍受槽壁约束。 接口 XY 单位为米。旧 F1 板架 (125, 700) mm 已调整为 (95, 670) mm。旧远端立板和外侧散轨首帧超界。

![家具装配的当前 Long 初始画面](scene.png)

[场景请求、读回与内外参](scene.json)来自 Long 的 `rack-far-lean`，1024 × 1024，垂直视场角 90°。显示相机独立于原生传感器，画面在第 0 步采集。未执行连续动作。

## 回归读数

[新回归与源文件摘要](audit/revision.json)　独立测试 78/78，四家族代码组合 212/212。下表的双端数据来自原始回执重新计算。

| 检查 | 结果 | 对应原件 |
|---|---|---|
| 位置及角度 | CPU、CUDA 各 38/38，各 30 条合法输入及 8 条向外 1 mm 拒绝 | [逐点表](audit/points.csv)及包内 cpu.json、cuda.json |
| 实测位姿 | 最大 XY 分量误差 3.29458e-08 m，最大角误差 1.11038e-05° | [逐项复算](audit/summary.json) |
| 初始手姿保持五步 | 短任务最大根位移 CPU 1.500 mm、CUDA 1.500 mm，包含重力落座 | after_five_holds |
| 短任务双环境局部复位 | 6/6，只重置 env0 和只重置 env1 分列 | [选中及未选行](pairs.json) · [原始 PNG](frames.zip) · [文件摘要](frames.json) |
| 固定与随机重放 | 24/24，抽样及拒绝回滚 4/4 | replay.json、sampling.json |
| 静态指尖接近 | 8/8 在 10 mm 内，最大误差 0.0072 mm | approach.json |
| 原生默认 | seed 717，各阶段复位，短任务再执行保持一步。原生对照逐字段无差异。 | main.json、native.json |
| 家族与共用测试 | 78/78，含种子、关节与轮廓反例 | [本轮记录](audit/revision.json) |

逐像素隔离验收仅覆盖 Windows v7，两轮各 6/6。v5 首次 5/6，重跑 6/6。仅重置 env0 时，未选 env1 木桌区域一像素蓝通道相差 1。未发现状态或驱动目标变化，渲染差异的根因未确定。

**局部复位**　[两次 v7 检查及两版对照数据](readbacks.zip)各自单列。重放采用双环境 FastenScrew，seed 17，两个环境的机械臂第一关节指令分别加减 0.055，保持一步后只重置 env0，省略局部 seed。平板从 (−130, −60) mm、0° 移到 (−144, −56) mm、−3°。两路物理姿态分别与全复位参考和保留行比较。

[v5 首次运行](pairs-v5.json)的未选行 base_camera 在 (248, 103) 的蓝通道由 90 变为 91。两个时刻的原 PNG 均在 [frames.zip](frames.zip)。原采集同时执行同帧重读、同位置重置和移动重置，各两次，两版分别 6/6。主验证采用仓库提供的 v7，保留 v5 失败。逐像素隔离结论仅适用于本次 v7 输入。

## 复现

从仓库根目录执行。Windows 本机 RTX 4070 Laptop，Python 3.10.22，CPU 为 SAPIEN 3.0.3，CUDA 采用 `3.0.3+dexarena.gpu1.wininterop7`。硬件信息、依赖、提交及归档成员摘要见 [run.json](run.json)。原生资产无独立发行号，资产清单和 SDK 二进制摘要分别见包内 assets.json 和 sdk/。单测日志隐去本地解释器路径。

```sh
python -m tools.variation.position_profiles.review_points furniture --output cpu.json
python -m tools.variation.position_profiles.verify furniture --output replay.json
python -m tools.variation.position_profiles.verify_sampling furniture sampling.json
python -m tools.variation.position_profiles.review_approach furniture --output approach.json
python -m tools.variation.position_profiles.review_frame furniture rack-far-lean scene.png
python -m unittest discover -s tests -p 'test_furniture*.py'
python -m unittest discover -s tests -p 'test_position_review*.py'
```

CUDA 启动器为 `tools/variation/sapien_sdk/native_lock/tools/run_task_check.py`。将下列占位目录指向已安装的对应私有 SDK。切换为 `points furniture` 可复核点表，输出目录另选。另用同一启动器指定 `tools/variation/position_profiles/verify_furniture_rgb.py`，不传检查器的位置参数。单阶段对照在 v5 和 v7 各执行一次。v5 启动器路径去掉 `native_lock/tools/`。

```sh
python tools/variation/sapien_sdk/native_lock/tools/run_task_check.py --repo-root . --checker tools/variation/position_profiles/check_cuda.py --sapien-root SDK --artifact ARTIFACT_JSON --physx-gpu-dir PHYSX --output OUTPUT pairs furniture
```

双环境使用 PhysX CUDA、GPU RGB、pd_joint_pos、reconfiguration_freq=0。完整复位 seed 17，局部复位不传 seed。每次取图同步 CUDA，立即复制像素并校验 PNG 与观测摘要。图片按 RGB 字节的 SHA-256 去重，PNG 文件本身的 SHA-256 单列于 [frames.json](frames.json)。未选行任一通道变化即失败。

从原件包解出 `native_check.py`，将仓库根及解压目录加入 PYTHONPATH，在上述 main 和受测提交分别运行 `python -m native_check furniture_assembly result.json`。旧回执仅用于其原版本与原输入。
