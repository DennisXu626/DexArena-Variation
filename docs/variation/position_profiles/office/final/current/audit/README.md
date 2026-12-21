# 办公桌 · 独立复算与补测

[代码 c5b815637dbd](https://github.com/DennisXu626/DexArena-Variation/commit/c5b815637dbd2eff6323893bc364c3b6013e7cda) · [上轮原始归档](../readbacks.zip) · [输入版本](../run.json) · [本次环境、命令、测试及摘要](revision.json)

已完成人工审核。

## 从原请求复算

[逐点 CSV](points.csv)包含任务 ID、样点、seed、env_idx、构建参数、请求、解析结果、位姿、误差、五步保持读数及拒绝原因。先比对归档 SHA-256、每个成员和操作点表，再由固定配置独立生成 Long 边界请求。原始采集使用 [3b1099f6efb8](https://github.com/DennisXu626/DexArena-Variation/commit/3b1099f6efb82731f248de3148e70b696266d9aa)。本轮复用已保存的 CPU、CUDA 初态，新增 CPU 偏航补测。TypeKeys 的回调内控制目标与目标键标记按原反例单列，原审阅人可直接复核。

| 后端 | 合法读回 | 向外 1 mm 拒绝 | 最大 XY 分量误差（m） | 最大角误差（°） |
|---|---:|---:|---:|---:|
| CPU | 37 | 12 | 1.66893e-08 | 5.00896e-06 |
| CUDA | 37 | 12 | 1.66893e-08 | 5.00896e-06 |

要求 XY 各分量误差小于 0.00001 m，角度误差小于 0.002°。笔记本、键盘与鼠标逐项检查，鼠标使用原生 180° 基准。 关节、支撑和保持数据单列，位置列通过仅表示该输入读回符合预期。

**检查器反例**　以 Long 的 all.center 为基准，原请求不变，将鼠标的解析值和实测 X 同移 10 mm。旧检查器误收，本版拒绝。删除必需物体、仅移动实测值、仅改解析值、非有限位姿、零四元数和错误朝向也全部拒绝。原记录通过。详见[修复前后原反例](counterexamples.json)、[逐项输出](summary.json)和[可重放测试](../../../../../../../tests/test_position_review_oracle.py)。独立测试 42/42，四家族代码组合 202/202。

## 单变量边界与实测图

| 物体 | 位置 XY | 偏航 |
|---|---|---|
| 键盘 | [四角、边中点和中心](keyboard-xy.png) | [端点与基准](keyboard-yaw.png) |
| 笔记本 | [四角、边中点和中心](laptop-xy.png) | [端点与基准](laptop-yaw.png) |
| 鼠标 | [四角、边中点和中心](mouse-xy.png) | [端点与基准](mouse-yaw.png) |

每个矩形在 Long 使用两端相同的四角与四个边中点。图中编号按 CSV 内本物体的 edge 和 corner 行序排列。左图显示整个桌面、原生标称位置、粗筛域和当前全偏航包络。右图按比例放大。标称位置可位于新域外。

[偏航实测记录](angles.json)包含 7 个 Long 初态。CPU 单环境，seed 717，其他物体取中心和基准角，每次只改变一个偏航。记录复位与保持五步后的机器人、任务关节、各物体碰撞形状投影、最低 Z 和距桌边余量。无活动关节的实体只记录位姿和投影。两次采样中的最小桌边余量为 75.706 mm（keyboard.yaw.high，keyboard），五步最大根位移为 0.000 mm（yaw.reference，mouse）。曲面投影采用离散轮廓，桌边余量不代表物体间净距。这些记录不用于推断全域动态无碰撞或连续任务成功率。

旧录像超出当前范围，已移出交付树。[历史索引](archive.json)保留原提交、路径和 SHA-256。

## 复现

在仓库根运行。第一条命令只读取已有回执，第二条以 CPU 补测角度，第三条使用交付的原始数据生成独立图。新输出写入单独目录。

```bash
python -m tools.variation.position_profiles.audit_readbacks office OUTPUT
python -m tools.variation.position_profiles.review_angles office OUTPUT/angles.json
python -m tools.variation.position_profiles.review_maps office OUTPUT
```
