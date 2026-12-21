# 移液 · 当前复核

2026-12-22　[操作步骤](../README.md) · [世界坐标图](../rectangles.svg) · [当前点表](../../operator_points.csv) · [逐点读数](points.csv) · [版本与摘要](run.json) · [原始回执](readbacks.zip)

受测提交 [20c22e934f4c](https://github.com/DennisXu626/DexArena-Variation/commit/20c22e934f4cd6a96cf9a762d7931eaf22990cc1)，对照 [main 15ab57fd821d](https://github.com/DennisXu626/DexArena-Variation/commit/15ab57fd821dbc448948de65617755fc7d3d3349)。 后续变更限于展示页、绘图脚本和回执，运行逻辑与任务检查器一致。以下数据仅覆盖已测输入。

## 当前范围与主相机

[同轴粗筛图](../coarse.svg) · [当前矩形图](../rectangles.svg)　运行 `python -m tools.variation.pipette_stage_page` 可重绘两图。绘图环境使用 Python 3.11.9。

| 物体 | X（mm） | Y（mm） | 偏航 |
|---|---:|---:|---|
| 枪架 | [-340, -81] | [8, 165] | 60° – 120° |
| 样品杯 | [-361, -124] | [-622, -165] | 固定 |
| 试管架 | [-325, -151] | [360, 650] | ±30° |

枪架使用世界偏航，样品杯偏航固定。0–8 号孔随试管架旋转，孔距 35 mm，中心孔为 4。管在孔内与本架脚、柱的必要配合仍须无穿透，离孔后恢复 20 mm 净距。 接口 XY 单位为米。原粗筛与当前范围重合，本轮沿用已审范围和点表，新增实际管口与旋转坐标对照。

![移液的当前 Long 初始画面](scene.png)

[场景请求、读回与内外参](scene.json)来自 Long 的 `outer`，1024 × 1024，垂直视场角 90°。显示相机独立于原生传感器，画面在第 0 步采集。未执行连续动作。

## 回归读数

[发布前组合测试及页面检查](integration.json)　四支以当前 main 为底逐文件叠加，重名修改内容相同。家族及通用测试去重后 198/198。另在各支独立复测，并核对 1280 和 390 像素宽度的展示页。组合目录只用于测试。

| 检查 | 结果 | 对应原件 |
|---|---|---|
| 位置及角度 | CPU、CUDA 各 48/48，各 36 条合法输入及 12 条向外 1 mm 拒绝 | [逐点表](points.csv)及包内 cpu.json、cuda.json |
| 物体根位姿 | 最大 XY 分量误差 2.6697e-08 m，最大偏航误差 1.7358e-05° | poses_xyz_wxyz 与角度读数 |
| 初始手姿保持五步 | 短任务最大根位移 CPU 7.261 mm、CUDA 7.274 mm，包含重力落座 | after_five_holds |
| 双环境局部复位 | 4/4，只重置 env0 和只重置 env1 分列 | [选中及未选行](pairs.json) · [原始 PNG](frames.zip) · [文件摘要](frames.json) |
| 固定与随机重放 | 19/19，抽样及拒绝回滚 3/3 | replay.json、sampling.json |
| 静态指尖接近 | 8/8 在 10 mm 内，最大误差 0.0022 mm | approach.json |
| 原生默认 | seed 717，各阶段复位，短任务再执行保持一步。原生对照逐字段无差异。 | main.json、native.json |
| 家族与共用测试 | 37/37，包含单像素变化反例 | unit.log |

逐孔取一个角度，九孔位置均正确，四个非法孔值均拒绝。P2 和枪架左手远角三个角度通过复位及五步保持检查。排液保持时枪体最大位移 7.274 mm，接枪前应重新读取实测姿态。

**孔位与初态**　[逐孔实测及四个补测位置](holes.json)在 (−151, 650) mm 逐孔指定偏航。8 号孔 −14.118° 的试管根 XY 约为 (−108.520, 675.406) mm。九孔最大 XY 误差小于 0.000030 mm。非法输入 −1、9、true、2.4 均被拒绝。P2 与左手枪架 60°、90°、120° 测了实物复位和五步保持。尚未测所有孔角组合或实际交接。

## 人工接手

此前七轮人工试用有两次原生成功，均为枪架操作。样品杯、试管架未记录到原生成功，P2 与枪架左手远角缺少人工确认。 先试 P2 样品杯，再试枪架 (−81, 8) mm 的提起和归架。检查 P3、P4 的实际管口与排液，使用真实吸液后的交接状态。 请操作者另存完整请求、首个受阻动作、抓持及原生判定。本轮未采集新的人工动作、长任务成功率、真实交接或硬件结果。静态接近仅检查几何误差。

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

双环境使用 PhysX CUDA、GPU RGB、pd_joint_pos、reconfiguration_freq=0。完整复位 seed 17，局部复位不传 seed。每次取图同步 CUDA，立即复制像素并校验 PNG 与观测摘要。图片按 RGB 字节的 SHA-256 去重，PNG 文件本身的 SHA-256 单列于 [frames.json](frames.json)。未选行任一通道变化即失败。

从原件包解出 `native_check.py`，将仓库根及解压目录加入 PYTHONPATH，在上述 main 和受测提交分别运行 `python -m native_check pipette_transfer result.json`。旧回执仅用于其原版本与原输入。
