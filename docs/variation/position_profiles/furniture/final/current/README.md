# 家具装配 · 当前复核

2026-12-22　[操作步骤](../README.md) · [世界坐标图](../rectangles.svg) · [当前点表](../../operator_points.csv) · [逐点读数](points.csv) · [版本与摘要](run.json) · [原始回执](readbacks.zip)

受测提交 [1e44bf5d4aa8](https://github.com/DennisXu626/DexArena-Variation/commit/1e44bf5d4aa860274140be493400677d095b74c2)，对照 [main 15ab57fd821d](https://github.com/DennisXu626/DexArena-Variation/commit/15ab57fd821dbc448948de65617755fc7d3d3349)。另以 [42b8f282a0](https://github.com/DennisXu626/DexArena-Variation/commit/42b8f282a0cce3455963e5f28c395d4eb2cd6d1b) 补充单阶段对照，唯一增量为 `verify_furniture_rgb.py`。v7 点位复验和两版单阶段对照使用补充提交。 后续变更限于展示页、绘图脚本和回执，运行逻辑与任务检查器一致。以下数据仅覆盖已测输入。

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

[发布前组合测试及页面检查](integration.json)　四支以当前 main 为底逐文件叠加，重名修改内容相同。家族及通用测试去重后 198/198。另在各支独立复测，并核对 1280 和 390 像素宽度的展示页。组合目录只用于测试。

| 检查 | 结果 | 对应原件 |
|---|---|---|
| 位置及角度 | CPU、CUDA 各 38/38，各 30 条合法输入及 8 条向外 1 mm 拒绝 | [逐点表](points.csv)及包内 cpu.json、cuda.json |
| 物体根位姿 | 最大 XY 分量误差 2.6703e-08 m，最大偏航误差 6.2700e-06° | poses_xyz_wxyz 与角度读数 |
| 初始手姿保持五步 | 短任务最大根位移 CPU 1.500 mm、CUDA 1.500 mm，包含重力落座 | after_five_holds |
| 双环境局部复位 | 6/6，只重置 env0 和只重置 env1 分列 | [选中及未选行](pairs.json) · [原始 PNG](frames.zip) · [文件摘要](frames.json) |
| 固定与随机重放 | 24/24，抽样及拒绝回滚 4/4 | replay.json、sampling.json |
| 静态指尖接近 | 8/8 在 10 mm 内，最大误差 0.0072 mm | approach.json |
| 原生默认 | seed 717，各阶段复位，短任务再执行保持一步。原生对照逐字段无差异。 | main.json、native.json |
| 家族与共用测试 | 67/67，包含单像素变化反例 | unit.log |

Windows v7 两次严格隔离检查均为 6/6。v5 首次 5/6，重跑 6/6。仅重置 env0 时，未选 env1 木桌区域一像素蓝通道相差 1。未发现状态或驱动目标变化，渲染差异的根因未确定。

**局部复位**　[两次 v7 检查及两版对照数据](readbacks.zip)各自单列。重放采用双环境 FastenScrew，seed 17，两个环境的机械臂第一关节指令分别加减 0.055，保持一步后只重置 env0，省略局部 seed。平板从 (−130, −60) mm、0° 移到 (−144, −56) mm、−3°。两路物理姿态分别与全复位参考和保留行比较。

[v5 首次运行](pairs-v5.json)的未选行 base_camera 在 (248, 103) 的蓝通道由 90 变为 91。两个时刻的原 PNG 均在 [frames.zip](frames.zip)。本次同时执行同帧重读、同位置重置和移动重置，各两次，两版分别 6/6。主验证采用仓库提供的 v7，保留 v5 失败。两次通过无法排除偶发差异，维护者需在目标平台核验。

## 人工接手

此前 F1 +30° 和 F3 触发原生铺板成功。F1 −30° 未完全落位，F2 ±30° 均未完成原生插轨。 从 F1 负角度取板，确认平板完全落位。F2 两端角度都要观察提轨后的完整插入。F3 关注等待轨是否移动。 请操作者另存完整请求、首个受阻动作、抓持及原生判定。本轮未采集新的人工动作、长任务成功率、真实交接或硬件结果。静态接近仅检查几何误差。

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
