# 移液 · 独立复算与补测

[代码 99da4744dcbf](https://github.com/DennisXu626/DexArena-Variation/commit/99da4744dcbfcac5846f8af4a845425f6d1f6f87) · [上轮原始归档](../readbacks.zip) · [输入版本](../run.json) · [本次环境、命令、测试及摘要](revision.json)

已完成人工审核。

## 从原请求复算

[逐点 CSV](points.csv)包含任务 ID、样点、seed、env_idx、构建参数、请求、解析结果、位姿、误差、五步保持读数及拒绝原因。先比对归档 SHA-256、每个成员和操作点表，再由固定配置独立生成 Long 边界请求。原始采集使用 [20c22e934f4c](https://github.com/DennisXu626/DexArena-Variation/commit/20c22e934f4cd6a96cf9a762d7931eaf22990cc1)。本轮复用已保存的 CPU、CUDA 初态，新增 CPU 偏航补测。九孔各取一个角度。按输入和孔距重新核对旋转后的试管位置，并复核四个定向初态。

| 后端 | 合法读回 | 向外 1 mm 拒绝 | 最大 XY 分量误差（m） | 最大角误差（°） |
|---|---:|---:|---:|---:|
| CPU | 36 | 12 | 2.66966e-08 | 2.6137e-06 |
| CUDA | 36 | 12 | 2.66966e-08 | 6.77166e-06 |

要求 XY 各分量误差小于 0.00001 m，角度误差小于 0.002°。试管随架体与选中孔旋转，孔距 35 mm。枪尖偏移和倾角共同决定枪体根位置。 关节、支撑和保持数据单列，位置列通过仅表示该输入读回符合预期。

**检查器反例**　以 Long 的 all.center 为基准，原请求不变，将样品杯的解析值和实测 X 同移 10 mm。旧检查器误收，本版拒绝。删除必需物体、仅移动实测值、仅改解析值、非有限位姿、零四元数和错误朝向也全部拒绝。原记录通过。详见[修复前后原反例](counterexamples.json)、[逐项输出](summary.json)和[可重放测试](../../../../../../../tests/test_position_review_oracle.py)。独立测试 41/41，四家族代码组合 202/202。

## 单变量边界与实测图

| 物体 | 位置 XY | 偏航 |
|---|---|---|
| 枪架 | [四角、边中点和中心](stand-xy.png) | [端点与基准](stand-yaw.png) |
| 样品杯 | [四角、边中点和中心](cup-xy.png) | 固定 |
| 试管架 | [四角、边中点和中心](rack-xy.png) | [端点与基准](rack-yaw.png) |

每个矩形在 Long 使用两端相同的四角与四个边中点。图中编号按 CSV 内本物体的 edge 和 corner 行序排列。左图显示整个桌面、原生标称位置、粗筛域和当前全偏航包络。右图按比例放大。标称位置可位于新域外。

[偏航实测记录](angles.json)包含 5 个 Long 初态。CPU 单环境，seed 717，其他物体取中心和基准角，每次只改变一个偏航。记录复位与保持五步后的机器人、任务关节、各物体碰撞形状投影、最低 Z 和距桌边余量。无活动关节的实体只记录位姿和投影。两次采样中的最小桌边余量为 92.927 mm（rack.yaw.high，tube_rack），五步最大根位移为 7.000 mm（yaw.reference，pipette）。曲面投影采用离散轮廓，桌边余量不代表物体间净距。这些记录不用于推断全域动态无碰撞或连续任务成功率。

## 复现

在仓库根运行。第一条命令只读取已有回执，第二条以 CPU 补测角度，第三条使用交付的原始数据生成独立图。新输出写入单独目录。

```bash
python -m tools.variation.position_profiles.audit_readbacks pipette OUTPUT
python -m tools.variation.position_profiles.review_angles pipette OUTPUT/angles.json
python -m tools.variation.position_profiles.review_maps pipette OUTPUT
```
