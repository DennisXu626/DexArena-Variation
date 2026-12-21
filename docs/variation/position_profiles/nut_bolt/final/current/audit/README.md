# 螺栓与螺母 · 独立复算与补测

[代码 f3188e352918](https://github.com/DennisXu626/DexArena-Variation/commit/f3188e35291881ec51c6f7218b40ac74beb3d0a4) · [上轮原始归档](../readbacks.zip) · [输入版本](../run.json) · [本次环境、命令、测试及摘要](revision.json)

已完成人工审核。

## 从原请求复算

[逐点 CSV](points.csv)包含任务 ID、样点、seed、env_idx、构建参数、请求、解析结果、位姿、误差、五步保持读数及拒绝原因。先比对归档 SHA-256、每个成员和操作点表，再由固定配置独立生成 Long 边界请求。原始采集使用 [efe83382fa9a](https://github.com/DennisXu626/DexArena-Variation/commit/efe83382fa9ada789d0ce779c942319584f9f9a4)。复算双端原始初态，独立重采 CPU 复位及偏航读数。默认原生入口沿用 main 的计数时序。仅显式 shared_table 和 rectangular 按真实控制步计数，退出阈值仍为 5。

| 后端 | 合法读回 | 向外 1 mm 拒绝 | 最大 XY 分量误差（m） | 最大偏航或槽内倾角误差（°） |
|---|---:|---:|---:|---:|
| CPU | 28 | 8 | 1.43051e-08 | 3.65621e-06 |
| CUDA | 28 | 8 | 1.43051e-08 | 1.8026e-05 |

要求 XY 各分量误差小于 0.00001 m，角度误差小于 0.002°。躺栓读取局部 Z 轴的水平投影。立栓和螺母使用交接样本，TurnNut 对照啮合螺母。 关节、支撑和保持数据单列，位置列通过仅表示该输入读回符合预期。

**检查器反例**　以 Long 的 all.center 为基准，原请求不变，将螺母的解析值和实测 X 同移 10 mm。旧检查器误收，本版拒绝。删除必需物体、仅移动实测值、仅改解析值、非有限位姿、零四元数和错误朝向也全部拒绝。原记录通过。详见[修复前后原反例](counterexamples.json)、[逐项输出](summary.json)和[可重放测试](../../../../../../../tests/test_position_review_oracle.py)。独立测试 84/84，四家族代码组合 212/212。

## 本轮交叉核对

固定单环境回执要求请求 seed、布局 seed 和原生复位 seed 为相同整数。独立重采 28 个合法初态及 5 个偏航样本的复位与五步保持，共 38 份状态，与原回执逐项匹配。

- 按阶段、样点、seed、完整请求及采样时刻查找[独立重采摘要](reference.json)。逐项核对机器人和任务关节，校验每个物体的实测位姿、碰撞形状数和完整投影顶点。投影凸包须包含当前物体的根位置。
- 使用 [f86359e37690](https://github.com/DennisXu626/DexArena-Variation/commit/f86359e376900c3e81cc66380d593309c10c8da8) 的原反例。原生种子加 66、关节加 1、异地正方形并重算桌边余量，以前均误收，本次均拒绝。原有错误高度和缺关节两例继续拒绝。补测同中心替换投影及保持阶段的关节错误。[同输入前后对照](association_controls.json) · [检查结果](summary.json) · [回归代码](../../../../../../../tests/test_position_review_associations.py)。
- 固定回执使用精确摘要，跨平台出现数值差异时需核对原始读数。新增诊断输入没有已发布参考时只作结构与几何检查，不能替代归档核验。局部复位无新 seed，另按选行请求及实际状态核验。

原生与矩形 Long 都拒绝启用外观。关闭外观的八个入口均正常，三个短任务的原生和矩形入口启用后均新增一条记录。 [外观开关对照](appearance.json)。旧版按类名判断，矩形 Long 在启用时能构建却不产生记录。改用短任务白名单。以 seed 717、CPU 物理和 sapien_cpu 渲染检查 variant_1。两个 Long 均在构建时抛出约定错误，短任务逐个验证复位前后记录增量。这里只检验开关与记录行为。默认入口、恢复及计数重新运行，读数与既有归档逐字段一致。

### 矩形 Long 双环境局部复位

矩形 Long 双向局部复位 2/2。未选行 23 项读数与 8 对相机原帧完全一致。 Windows PhysX CUDA，wininterop7。先以 seed 17 完整复位并执行一步控制，再读取两行。仅复位所选环境，局部请求不传 seed，读取前后不推进物理。表中为横卧螺栓的世界坐标，姿态及其他物体见逐行记录。

| 选中行 | 请求 XY（mm） | 实测 XY（mm） | 请求偏航 | 实测偏航误差 | 选中行主相机变化像素 | 未选行全部相机变化像素 |
|---|---|---|---:|---:|---:|---|
| env0 | -261.90000, 449.20000 | -261.89995, 449.19991 | -3° | 1.585e-07° | 10581 | env1，0 |
| env1 | -115.10000, 449.20000 | -115.10000, 449.19991 | +3° | 1.119e-07° | 9020 | env0，0 |

所选行的全部物体位姿与同布局全复位一致，任务状态相同，步数归零。人为错位 10 mm 两次均被拒绝。另一行仍在第 1 步，核对任务向量、物体、机器人、控制与驱动目标、渲染，以及请求与采样流。未测试连续操作成功率。

[逐行请求、全复位对照及前后状态](long-pairs.json) · [无损原帧](long-frames.zip) · [SDK、构造参数及文件校验](long-frames.json)。文件名为 RGB 字节的 SHA-256，索引另列 PNG 文件摘要。

## 三维姿态及支撑

横卧螺栓核对轴向与六角头自转。直立阶段按托台和螺母支撑面核对，接收自由螺母时保留交接高度与微倾。 从请求和原生配置独立计算支撑根高度及参考旋转。根高度误差与枪尖三维误差均须小于 0.01 mm，四元数相对旋转角须小于 0.002°。四元数整体反号表示同一旋转。只核对该阶段有效的实体。

| 后端 | 合法初态 | 最大根高度误差（mm） | 最大三维旋转误差（°） | 最大枪尖误差（mm） |
|---|---:|---:|---:|---:|
| CPU | 28 | 3.69549e-06 | 4.39925e-06 | — |
| CUDA | 28 | 4.23245e-06 | 1.84798e-05 | — |

[CPU 补充读数](support.json)覆盖 28 个合法初态。逐个匹配原任务 ID、阶段、样点、构造参数、seed、env_idx 和请求。记录复位后的碰撞体投影、最低 Z、任务关节和机器人关节。短任务 29 个机器人关节，Long 为 58 个，检查关节数量、有限性和重采结果。碰撞体最低点按阶段核对原生释放间隙或支撑面，偏差须小于 0.1 mm，允许曲面离散和短时落稳造成的小差异。由投影顶点复算最低桌边余量，要求至少 5 mm。实测最小 5.3519 mm，最低点最大偏差 6.55651e-06 mm。

[复算明细](summary.json)中的 `support_cpu` 对应上述初态，`yaw_cpu` 单列 5 组偏航初态及五步保持。CUDA 使用原回执的实测根位姿，未补采 CUDA 碰撞轮廓和关节。桌边和高度核对不代替物体间 20 mm 净距检查或动态任务验证。

[新旧检查器同输入对照](spatial_controls.json)使用 [c463118dcf9b](https://github.com/DennisXu626/DexArena-Variation/commit/c463118dcf9b258c18f8176b776a7bffd742a112) 与 [1b4cbf32003b](https://github.com/DennisXu626/DexArena-Variation/commit/1b4cbf32003b9cd7ccad00216084617b2c2a6ff9)。保持请求和布局不变，5 个姿态反例在旧版均被误收，新版全部拒绝，包含几乎直立的横卧螺栓及错误自转 30° 的六角头。原始对照通过。另将碰撞最低点分别上下移动 50 mm、将轮廓移出桌面、删除形状或关节读数，5 个异常均被拒绝。见 `support_cpu.controls`。

[旧页面归档摘要](media.json)记录原页面与 1 段内嵌录像的摘要。历史页面保留原关键帧。原回执和采集版本保持不变。

## 单变量边界与实测图

| 物体 | 位置 XY | 偏航 |
|---|---|---|
| 螺栓 | [四角、边中点和中心](bolt-xy.png) | [端点与基准](bolt-yaw.png) |
| 螺母 | [四角、边中点和中心](nut-xy.png) | [端点与基准](nut-yaw.png) |

每个矩形在 Long 使用两端相同的四角与四个边中点。图中编号按 CSV 内本物体的 edge 和 corner 行序排列。左图显示整个桌面、原生标称位置、粗筛域和当前全偏航包络。右图按比例放大。标称位置可位于新域外。

[偏航实测记录](angles.json)包含 5 个 Long 初态。CPU 单环境，seed 717，其他物体取中心和基准角，每次只改变一个偏航。记录复位与保持五步后的机器人、任务关节、各物体碰撞形状投影、最低 Z 和距桌边余量。无活动关节的实体只记录位姿和投影。两次采样中的最小桌边余量为 182.342 mm（nut.yaw.high，nut），五步最大根位移为 4.070 mm（yaw.reference，bolt）。曲面投影采用离散轮廓，桌边余量不代表物体间净距。这些记录不用于推断全域动态无碰撞或连续任务成功率。

## 原生与位置入口的计数对照

使用 [main 原始读数](base.json) 和 [本版默认入口](native.json) 复核 seed 717，未传位置选项。四个任务复位、三个短任务首步保持的状态及成功标志逐字段相等。修复前 SeatNut 和 Long 复位时索引 18 为 0，SeatNut 首步为 1。修复后分别为 1、1、2，与 main 相同。

[恢复专项回执](restore.json) 的 original 表示显式 shared_table，rectangular 表示矩形入口。退出阈值 5 不变。矩形保存、载入、同帧、下一步计数 4 / 4 / 4 / 5。计数对照 6/6，物理恢复 6/6，旧格式 4/4。严格全状态相等 0/6，差异为三项短任务各自的新回合时钟字段 23、21、1。本轮重跑结果与归档相同。复现时从原包取 native_check.py，在 main 和本版分别运行，输出文件分开保存。

旧录像超出当前范围，已移出交付树。[历史索引](archive.json)保留原提交、路径和 SHA-256。

## 复现

在仓库根运行，私有 SDK 参数见[复现环境](../README.md)，LONG_OUTPUT 使用独立目录。重采时保留已发布参考文件，先将 OUTPUT 替换为可写的输出目录。前两条使用已保存数据核验实测与文件。后续命令可单独重采 CPU 初态并重新计量，输出到独立目录。测试环境、版本和命令见 [revision.json](revision.json)。

```bash
python -m tools.variation.position_profiles.audit_readbacks nut_bolt OUTPUT
python -m tools.variation.position_profiles.verify_media 15ab57fd821dbc448948de65617755fc7d3d3349
python -m tools.variation.position_profiles.review_support nut_bolt OUTPUT/support.json
python -m tools.variation.position_profiles.review_angles nut_bolt OUTPUT/angles.json
python -m tools.variation.position_profiles.support_reference nut_bolt OUTPUT/support.json OUTPUT/angles.json OUTPUT/reference.json
python -m tools.variation.position_profiles.verify_nut_appearance_scope OUTPUT/appearance.json
python tools/variation/sapien_sdk/native_lock/tools/run_task_check.py --repo-root . --checker tools/variation/position_profiles/check_cuda.py --sapien-root SDK --artifact ARTIFACT_JSON --physx-gpu-dir PHYSX --output LONG_OUTPUT long-pairs nut_bolt
python -m tools.variation.position_profiles.audit_readbacks nut_bolt OUTPUT --support OUTPUT/support.json --angles OUTPUT/angles.json
python -m tools.variation.position_profiles.review_maps nut_bolt OUTPUT
```
