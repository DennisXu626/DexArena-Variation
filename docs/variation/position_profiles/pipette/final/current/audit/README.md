# 移液 · 独立复算与补测

[代码 f523b0637953](https://github.com/DennisXu626/DexArena-Variation/commit/f523b06379534848effc0d381cc8979d13f90416) · [上轮原始归档](../readbacks.zip) · [输入版本](../run.json) · [本次环境、命令、测试及摘要](revision.json)

已完成人工审核。

## 从原请求复算

[逐点 CSV](points.csv)包含任务 ID、样点、seed、env_idx、构建参数、请求、解析结果、位姿、误差、五步保持读数及拒绝原因。先比对归档 SHA-256、每个成员和操作点表，再由固定配置独立生成 Long 边界请求。原始采集使用 [20c22e934f4c](https://github.com/DennisXu626/DexArena-Variation/commit/20c22e934f4cd6a96cf9a762d7931eaf22990cc1)。复算双端原始初态，独立重采 CPU 复位及偏航读数。九孔各取一个角度。按输入和孔距重新核对旋转后的试管位置，并复核四个定向初态。

| 后端 | 合法读回 | 向外 1 mm 拒绝 | 最大 XY 分量误差（m） | 最大偏航或槽内倾角误差（°） |
|---|---:|---:|---:|---:|
| CPU | 36 | 12 | 2.66966e-08 | 2.6137e-06 |
| CUDA | 36 | 12 | 2.66966e-08 | 6.77166e-06 |

要求 XY 各分量误差小于 0.00001 m，角度误差小于 0.002°。试管随架体与选中孔旋转，孔距 35 mm。枪尖偏移和倾角共同决定枪体根位置。 关节、支撑和保持数据单列，位置列通过仅表示该输入读回符合预期。

**检查器反例**　以 Long 的 all.center 为基准，原请求不变，将样品杯的解析值和实测 X 同移 10 mm。旧检查器误收，本版拒绝。删除必需物体、仅移动实测值、仅改解析值、非有限位姿、零四元数和错误朝向也全部拒绝。原记录通过。详见[修复前后原反例](counterexamples.json)、[逐项输出](summary.json)和[可重放测试](../../../../../../../tests/test_position_review_oracle.py)。独立测试 50/50，四家族代码组合 212/212。

## 本轮交叉核对

固定单环境回执要求请求 seed、布局 seed 和原生复位 seed 为相同整数。独立重采 36 个合法初态及 5 个偏航样本的复位与五步保持，共 46 份状态，与原回执逐项匹配。

- 按阶段、样点、seed、完整请求及采样时刻查找[独立重采摘要](reference.json)。逐项核对机器人和任务关节，校验每个物体的实测位姿、碰撞形状数和完整投影顶点。投影凸包须包含当前物体的根位置。
- 使用 [895084747d43](https://github.com/DennisXu626/DexArena-Variation/commit/895084747d43b3f6cd3897857257cdb7daa66d66) 的原反例。原生种子加 66、关节加 1、异地正方形并重算桌边余量，以前均误收，本次均拒绝。原有错误高度和缺关节两例继续拒绝。补测同中心替换投影及保持阶段的关节错误。[同输入前后对照](association_controls.json) · [检查结果](summary.json) · [回归代码](../../../../../../../tests/test_position_review_associations.py)。
- 固定回执使用精确摘要，跨平台出现数值差异时需核对原始读数。新增诊断输入没有已发布参考时只作结构与几何检查，不能替代归档核验。局部复位无新 seed，另按选行请求及实际状态核验。

倾斜枪尖按半径 3.5 mm 的端面最低点核对。12 个采样布局全部通过，抬升和下沉反例共 24 个，全部拒绝。 [倾斜枪体实测](tilt.json)。旧判据固定为 19 mm，误拒 10/12。单环境 CPU 用 717 至 728 采样后显式重放。轴心 19 mm 减去半径乘倾斜角正弦，得到枪尖碰撞端面的理论最低高度。由双轴斜率求总倾角。实测最大偏差 0.000121 mm 以内，保留 0.1 mm 容差，反例分别偏移 ±0.11 mm。原生任务判定点 225 mm 和几何端面 220 mm 保持各自定义。

### 矩形 Long 双环境局部复位

矩形 Long 双向局部复位 2/2。未选行 23 项读数与 6 对相机原帧完全一致。 Windows PhysX CUDA，wininterop5。先以 seed 17 完整复位并执行一步控制，再读取两行。仅复位所选环境，局部请求不传 seed，读取前后不推进物理。表中为试管架的世界坐标，姿态及其他物体见逐行记录。

| 选中行 | 请求 XY（mm） | 实测 XY（mm） | 请求偏航 | 实测偏航误差 | 选中行主相机变化像素 | 未选行全部相机变化像素 |
|---|---|---|---:|---:|---:|---|
| env0 | -272.80000, 519.50000 | -272.79997, 519.49978 | -3° | 4.754e-08° | 28189 | env1，0 |
| env1 | -203.20000, 519.50000 | -203.20000, 519.49978 | +3° | 4.754e-08° | 35030 | env0，0 |

所选行的全部物体位姿与同布局全复位一致，任务状态相同，步数归零。人为错位 10 mm 两次均被拒绝。另一行仍在第 1 步，核对任务向量、物体、机器人、控制与驱动目标、渲染，以及请求与采样流。未测试连续操作成功率。

[逐行请求、全复位对照及前后状态](long-pairs.json) · [无损原帧](long-frames.zip) · [SDK、构造参数及文件校验](long-frames.json)。文件名为 RGB 字节的 SHA-256，索引另列 PNG 文件摘要。

## 三维姿态及支撑

枪体按枪架方向和双轴倾角计算。用实测轴向从枪根回退 220 mm 核对三维枪尖，试管按实际孔位及架角核对。 从请求和原生配置独立计算支撑根高度及参考旋转。根高度误差与枪尖三维误差均须小于 0.01 mm，四元数相对旋转角须小于 0.002°。四元数整体反号表示同一旋转。只核对该阶段有效的实体。

| 后端 | 合法初态 | 最大根高度误差（mm） | 最大三维旋转误差（°） | 最大枪尖误差（mm） |
|---|---:|---:|---:|---:|
| CPU | 36 | 7.39098e-06 | 2.6137e-06 | 1.05073e-05 |
| CUDA | 36 | 1.86265e-05 | 6.78231e-06 | 1.05073e-05 |

[CPU 补充读数](support.json)覆盖 36 个合法初态。逐个匹配原任务 ID、阶段、样点、构造参数、seed、env_idx 和请求。记录复位后的碰撞体投影、最低 Z、任务关节和机器人关节。短任务 29 个机器人关节，Long 为 58 个，检查关节数量、有限性和重采结果。碰撞体最低点按阶段核对原生释放间隙或支撑面，偏差须小于 0.1 mm，允许曲面离散和短时落稳造成的小差异。由投影顶点复算最低桌边余量，要求至少 5 mm。实测最小 5.2259 mm，最低点最大偏差 2.24113e-05 mm。

[复算明细](summary.json)中的 `support_cpu` 对应上述初态，`yaw_cpu` 单列 5 组偏航初态及五步保持。CUDA 使用原回执的实测根位姿，未补采 CUDA 碰撞轮廓和关节。桌边和高度核对不代替物体间 20 mm 净距检查或动态任务验证。

[新旧检查器同输入对照](spatial_controls.json)使用 [1c97cec53c98](https://github.com/DennisXu626/DexArena-Variation/commit/1c97cec53c98befb1257634e62b29492efd65f95) 与 [1aafe26dac32](https://github.com/DennisXu626/DexArena-Variation/commit/1aafe26dac3270edb1fb89fc0f1010b52def94bc)。保持请求和布局不变，4 个姿态反例在旧版均被误收，新版全部拒绝，包含丢失倾角、枪尖偏离约 2.239 mm 的移液枪。原始对照通过。另将碰撞最低点分别上下移动 50 mm、将轮廓移出桌面、删除形状或关节读数，5 个异常均被拒绝。见 `support_cpu.controls`。

[旧页面归档摘要](media.json)记录原页面与 2 段内嵌录像的摘要。历史页面保留原关键帧。原回执和采集版本保持不变。

## 单变量边界与实测图

| 物体 | 位置 XY | 偏航 |
|---|---|---|
| 枪架 | [四角、边中点和中心](stand-xy.png) | [端点与基准](stand-yaw.png) |
| 样品杯 | [四角、边中点和中心](cup-xy.png) | 固定 |
| 试管架 | [四角、边中点和中心](rack-xy.png) | [端点与基准](rack-yaw.png) |

每个矩形在 Long 使用两端相同的四角与四个边中点。图中编号按 CSV 内本物体的 edge 和 corner 行序排列。左图显示整个桌面、原生标称位置、粗筛域和当前全偏航包络。右图按比例放大。标称位置可位于新域外。

[偏航实测记录](angles.json)包含 5 个 Long 初态。CPU 单环境，seed 717，其他物体取中心和基准角，每次只改变一个偏航。记录复位与保持五步后的机器人、任务关节、各物体碰撞形状投影、最低 Z 和距桌边余量。无活动关节的实体只记录位姿和投影。两次采样中的最小桌边余量为 92.927 mm（rack.yaw.high，tube_rack），五步最大根位移为 7.000 mm（yaw.reference，pipette）。曲面投影采用离散轮廓，桌边余量不代表物体间净距。这些记录不用于推断全域动态无碰撞或连续任务成功率。

## 复现

在仓库根运行，私有 SDK 参数见[复现环境](../README.md)，LONG_OUTPUT 使用独立目录。重采时保留已发布参考文件，先将 OUTPUT 替换为可写的输出目录。前两条使用已保存数据核验实测与文件。后续命令可单独重采 CPU 初态并重新计量，输出到独立目录。测试环境、版本和命令见 [revision.json](revision.json)。

```bash
python -m tools.variation.position_profiles.audit_readbacks pipette OUTPUT
python -m tools.variation.position_profiles.verify_media 15ab57fd821dbc448948de65617755fc7d3d3349
python -m tools.variation.position_profiles.review_support pipette OUTPUT/support.json
python -m tools.variation.position_profiles.review_angles pipette OUTPUT/angles.json
python -m tools.variation.position_profiles.support_reference pipette OUTPUT/support.json OUTPUT/angles.json OUTPUT/reference.json
python -m tools.variation.position_profiles.verify_pipette_tilt OUTPUT/tilt.json
python tools/variation/sapien_sdk/run_task_check.py --repo-root . --checker tools/variation/position_profiles/check_cuda.py --sapien-root SDK --artifact ARTIFACT_JSON --physx-gpu-dir PHYSX --output LONG_OUTPUT long-pairs pipette
python -m tools.variation.position_profiles.audit_readbacks pipette OUTPUT --support OUTPUT/support.json --angles OUTPUT/angles.json
python -m tools.variation.position_profiles.review_maps pipette OUTPUT
```
