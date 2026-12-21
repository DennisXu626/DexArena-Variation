# 螺栓与螺母 · 独立复算与补测

[代码 6f889b68d7b3](https://github.com/DennisXu626/DexArena-Variation/commit/6f889b68d7b31844d211277e583dc09ad0b3d50e) · [上轮原始归档](../readbacks.zip) · [输入版本](../run.json) · [本次环境、命令、测试及摘要](revision.json)

已完成人工审核。

## 从原请求复算

[逐点 CSV](points.csv)包含任务 ID、样点、seed、env_idx、构建参数、请求、解析结果、位姿、误差、五步保持读数及拒绝原因。先比对归档 SHA-256、每个成员和操作点表，再由固定配置独立生成 Long 边界请求。原始采集使用 [efe83382fa9a](https://github.com/DennisXu626/DexArena-Variation/commit/efe83382fa9ada789d0ce779c942319584f9f9a4)。本轮复用已保存的 CPU、CUDA 初态，新增 CPU 偏航补测。默认原生入口沿用 main 的计数时序。仅显式 shared_table 和 rectangular 按真实控制步计数，退出阈值仍为 5。

| 后端 | 合法读回 | 向外 1 mm 拒绝 | 最大 XY 分量误差（m） | 最大角误差（°） |
|---|---:|---:|---:|---:|
| CPU | 28 | 8 | 1.43051e-08 | 3.65621e-06 |
| CUDA | 28 | 8 | 1.43051e-08 | 1.8026e-05 |

要求 XY 各分量误差小于 0.00001 m，角度误差小于 0.002°。躺栓读取局部 Z 轴的水平投影。立栓和螺母使用交接样本，TurnNut 对照啮合螺母。 关节、支撑和保持数据单列，位置列通过仅表示该输入读回符合预期。

**检查器反例**　以 Long 的 all.center 为基准，原请求不变，将螺母的解析值和实测 X 同移 10 mm。旧检查器误收，本版拒绝。删除必需物体、仅移动实测值、仅改解析值、非有限位姿、零四元数和错误朝向也全部拒绝。原记录通过。详见[修复前后原反例](counterexamples.json)、[逐项输出](summary.json)和[可重放测试](../../../../../../../tests/test_position_review_oracle.py)。独立测试 75/75，四家族代码组合 202/202。

## 单变量边界与实测图

| 物体 | 位置 XY | 偏航 |
|---|---|---|
| 螺栓 | [四角、边中点和中心](bolt-xy.png) | [端点与基准](bolt-yaw.png) |
| 螺母 | [四角、边中点和中心](nut-xy.png) | [端点与基准](nut-yaw.png) |

每个矩形在 Long 使用两端相同的四角与四个边中点。图中编号按 CSV 内本物体的 edge 和 corner 行序排列。左图显示整个桌面、原生标称位置、粗筛域和当前全偏航包络。右图按比例放大。标称位置可位于新域外。

[偏航实测记录](angles.json)包含 5 个 Long 初态。CPU 单环境，seed 717，其他物体取中心和基准角，每次只改变一个偏航。记录复位与保持五步后的机器人、任务关节、各物体碰撞形状投影、最低 Z 和距桌边余量。无活动关节的实体只记录位姿和投影。两次采样中的最小桌边余量为 182.342 mm（nut.yaw.high，nut），五步最大根位移为 4.070 mm（yaw.reference，bolt）。曲面投影采用离散轮廓，桌边余量不代表物体间净距。这些记录不用于推断全域动态无碰撞或连续任务成功率。

## 原生与位置入口的计数对照

使用 [main 原始读数](base.json) 和 [本版默认入口](native.json) 复核 seed 717，未传位置选项。四个任务复位、三个短任务首步保持的状态及成功标志逐字段相等。修复前 SeatNut 和 Long 复位时索引 18 为 0，SeatNut 首步为 1。修复后分别为 1、1、2，与 main 相同。

[本次恢复回执](restore.json) 的 original 表示显式 shared_table，rectangular 表示矩形入口。退出阈值 5 不变。矩形保存、载入、同帧、下一步计数 4 / 4 / 4 / 5。计数对照 6/6，物理恢复 6/6，旧格式 4/4。严格全状态相等 0/6，差异为三项短任务各自的新回合时钟字段 23、21、1。重跑结果与上轮相同。复现时从原包取 native_check.py，在 main 和本版分别运行，输出文件分开保存。

旧录像超出当前范围，已移出交付树。[历史索引](archive.json)保留原提交、路径和 SHA-256。

## 复现

在仓库根运行。第一条命令只读取已有回执，第二条以 CPU 补测角度，第三条使用交付的原始数据生成独立图。新输出写入单独目录。

```bash
python -m tools.variation.position_profiles.audit_readbacks nut_bolt OUTPUT
python -m tools.variation.position_profiles.review_angles nut_bolt OUTPUT/angles.json
python -m tools.variation.position_profiles.review_maps nut_bolt OUTPUT
```
