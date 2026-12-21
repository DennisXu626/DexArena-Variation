# 办公桌 · 独立复算与补测

[代码 56fb10d09817](https://github.com/DennisXu626/DexArena-Variation/commit/56fb10d09817f4a6fdf7027ae623b23fb76a1797) · [上轮原始归档](../readbacks.zip) · [输入版本](../run.json) · [本次环境、命令、测试及摘要](revision.json)

已完成人工审核。

## 从原请求复算

[逐点 CSV](points.csv)包含任务 ID、样点、seed、env_idx、构建参数、请求、解析结果、位姿、误差、五步保持读数及拒绝原因。先比对归档 SHA-256、每个成员和操作点表，再由固定配置独立生成 Long 边界请求。原始采集使用 [3b1099f6efb8](https://github.com/DennisXu626/DexArena-Variation/commit/3b1099f6efb82731f248de3148e70b696266d9aa)。复算双端原始初态，独立重采 CPU 复位及偏航读数。TypeKeys 的回调内控制目标与目标键标记按原反例单列，原审阅人可直接复核。

| 后端 | 合法读回 | 向外 1 mm 拒绝 | 最大 XY 分量误差（m） | 最大偏航或槽内倾角误差（°） |
|---|---:|---:|---:|---:|
| CPU | 37 | 12 | 1.66893e-08 | 5.00896e-06 |
| CUDA | 37 | 12 | 1.66893e-08 | 5.00896e-06 |

要求 XY 各分量误差小于 0.00001 m，角度误差小于 0.002°。笔记本、键盘与鼠标逐项检查，鼠标使用原生 180° 基准。 关节、支撑和保持数据单列，位置列通过仅表示该输入读回符合预期。

**检查器反例**　以 Long 的 all.center 为基准，原请求不变，将鼠标的解析值和实测 X 同移 10 mm。旧检查器误收，本版拒绝。删除必需物体、仅移动实测值、仅改解析值、非有限位姿、零四元数和错误朝向也全部拒绝。原记录通过。详见[修复前后原反例](counterexamples.json)、[逐项输出](summary.json)和[可重放测试](../../../../../../../tests/test_position_review_oracle.py)。独立测试 49/49，四家族代码组合 212/212。

## 本轮交叉核对

固定单环境回执要求请求 seed、布局 seed 和原生复位 seed 为相同整数。独立重采 37 个合法初态及 7 个偏航样本的复位与五步保持，共 51 份状态，与原回执逐项匹配。

- 按阶段、样点、seed、完整请求及采样时刻查找[独立重采摘要](reference.json)。逐项核对机器人和任务关节，校验每个物体的实测位姿、碰撞形状数和完整投影顶点。投影凸包须包含当前物体的根位置。
- 使用 [25feca191155](https://github.com/DennisXu626/DexArena-Variation/commit/25feca19115535bc4f13d63a3e41d886491bb3d1) 的原反例。原生种子加 66、关节加 1、异地正方形并重算桌边余量，以前均误收，本次均拒绝。原有错误高度和缺关节两例继续拒绝。补测同中心替换投影及保持阶段的关节错误。[同输入前后对照](association_controls.json) · [检查结果](summary.json) · [回归代码](../../../../../../../tests/test_position_review_associations.py)。
- 固定回执使用精确摘要，跨平台出现数值差异时需核对原始读数。新增诊断输入没有已发布参考时只作结构与几何检查，不能替代归档核验。局部复位无新 seed，另按选行请求及实际状态核验。

Long 沿用原生单环境限制。短任务仍按两个环境分别复位。 [短任务双向复位](../pairs.json)。

## 三维姿态及支撑

键盘、笔记本与鼠标分别使用原生根高度。鼠标保留 180° 基准，屏盖关节与机身姿态分开记录。 从请求和原生配置独立计算支撑根高度及参考旋转。根高度误差与枪尖三维误差均须小于 0.01 mm，四元数相对旋转角须小于 0.002°。四元数整体反号表示同一旋转。只核对该阶段有效的实体。

| 后端 | 合法初态 | 最大根高度误差（mm） | 最大三维旋转误差（°） | 最大枪尖误差（mm） |
|---|---:|---:|---:|---:|
| CPU | 37 | 7.45058e-06 | 5.00896e-06 | — |
| CUDA | 37 | 1.76951e-05 | 5.00896e-06 | — |

[CPU 补充读数](support.json)覆盖 37 个合法初态。逐个匹配原任务 ID、阶段、样点、构造参数、seed、env_idx 和请求。记录复位后的碰撞体投影、最低 Z、任务关节和机器人关节。短任务 29 个机器人关节，Long 为 58 个，检查关节数量、有限性和重采结果。碰撞体最低点按阶段核对原生释放间隙或支撑面，偏差须小于 0.1 mm，允许曲面离散和短时落稳造成的小差异。由投影顶点复算最低桌边余量，要求至少 5 mm。实测最小 5.3771 mm，最低点最大偏差 9.17912e-06 mm。

[复算明细](summary.json)中的 `support_cpu` 对应上述初态，`yaw_cpu` 单列 7 组偏航初态及五步保持。CUDA 使用原回执的实测根位姿，未补采 CUDA 碰撞轮廓和关节。桌边和高度核对不代替物体间 20 mm 净距检查或动态任务验证。

[新旧检查器同输入对照](spatial_controls.json)使用 [cea1331b184e](https://github.com/DennisXu626/DexArena-Variation/commit/cea1331b184e61835378c543b3757461edfd3ed0) 与 [f572f67aed95](https://github.com/DennisXu626/DexArena-Variation/commit/f572f67aed95ddd715d77a61d366d05fb900fe7f)。保持请求和布局不变，3 个姿态反例在旧版均被误收，新版全部拒绝，包含绕本地 X 轴翻转 35° 的鼠标。原始对照通过。另将碰撞最低点分别上下移动 50 mm、将轮廓移出桌面、删除形状或关节读数，5 个异常均被拒绝。见 `support_cpu.controls`。

[旧页面归档摘要](media.json)记录原页面与 3 段内嵌录像的摘要。历史页面保留原关键帧。原回执和采集版本保持不变。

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

在仓库根运行，重采时保留已发布参考文件，先将 OUTPUT 替换为可写的输出目录。前两条使用已保存数据核验实测与文件。后续命令可单独重采 CPU 初态并重新计量，输出到独立目录。测试环境、版本和命令见 [revision.json](revision.json)。

```bash
python -m tools.variation.position_profiles.audit_readbacks office OUTPUT
python -m tools.variation.position_profiles.verify_media 15ab57fd821dbc448948de65617755fc7d3d3349
python -m tools.variation.position_profiles.review_support office OUTPUT/support.json
python -m tools.variation.position_profiles.review_angles office OUTPUT/angles.json
python -m tools.variation.position_profiles.support_reference office OUTPUT/support.json OUTPUT/angles.json OUTPUT/reference.json
python -m tools.variation.position_profiles.audit_readbacks office OUTPUT --support OUTPUT/support.json --angles OUTPUT/angles.json
python -m tools.variation.position_profiles.review_maps office OUTPUT
```
