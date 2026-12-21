[当前矩形与验证](../../../position_profiles/nut_bolt/index.html) · [历史关键帧](native-review.html) · [媒体归档摘要](../../../position_profiles/nut_bolt/final/current/audit/media.json)

已完成人工审核。

原始页面与录像已归档。历史清单中的哈希对应原采集版本，当前静态页另列摘要。

# Nut & Bolt · 共桌位置边界

The tested code for this archive is `cc89ca43a0bc`. [State and transfer review](../../../position_profiles/nut_bolt/verification/restore/README.md) · [Interactive evidence](index.html#review)

## Current position profiles

272 accepted, 22 expected refusals and 0 mismatches in 294 requests. The receiver checks the bolt's measured lock, the loose nut's bottom ring and motion, or the engaged nut's position on the axis. A settled boundary preset includes its small measured XY drift. [Interactive page](index.html) · [Current verification](../../../position_profiles/nut_bolt/verification/restore/README.md) · [Full point ledger](../../../position_profiles/nut_bolt/verification/final/points.csv) · [Evidence hashes](review-manifest.json)

![Current desktop review](../../../position_profiles/nut_bolt/verification/restore/visual/desktop.png)

[Phone view](../../../position_profiles/nut_bolt/verification/restore/visual/phone.png) · [Rendered native action frames](../../../position_profiles/nut_bolt/verification/final/action-frames/frames.json) · [Original boundary replay player](native-review.html#replay)

[Historical notebook files and version comparisons](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md)

## Earlier native workspace review

PickBolt、SeatNut、TurnNut。躺栓、自由螺母及装配轴的位置和接续条件。

SeatNut 共桌入口按原始交接记录恢复松螺母状态。公开 boundary 第 685 步完成，另外三个公开起姿分别于 222、160 和 93 步成功。

[历史关键帧](native-review.html) · [媒体来源与校验](sources.json)

![共桌主相机起姿](range.jpg)

## 范围与边界

| 移动对象 | 粗筛范围 · mm | 最终范围 · mm | 面积 · cm² | 边框 / 内部 XY |
| --- | --- | --- | ---: | --- |
| 装配轴 | X [-171, -69] / Y [-54, 56] | X [-171, -69] / Y [-54, 56] | 112.20 | 16 / 4 |
| 躺栓 | X [-372, -179] / Y [-601, 1029] | X [-362, -184] / Y [-566, 1014] | 2,812.40 | 124 / 96 |
| 自由螺母 | X [-85, 211] / Y [-425, -119] | X [-85, 161] / Y [-425, -119] | 752.76 | 42 / 30 |

[装配轴 XY](xy-axis.png) · [装配轴 偏航](yaw-axis.png) · [躺栓 XY](xy-bolt.png) · [躺栓 偏航](yaw-bolt.png) · [自由螺母 XY](xy-nut.png) · [自由螺母 偏航](yaw-nut.png)

## 主相机实录

Windows PhysX CPU · seed 717 · 装配轴西北 axis004。依次记录锁栓、啮合及真实交接。

[历史关键帧](native-review.html#replay)

## 验证与证据

SeatNut 共桌入口按原始交接记录恢复松螺母状态。公开 boundary 第 685 步完成，另外三个公开起姿分别于 222、160 和 93 步成功。 [补测与原件](followup/README.md)

[完整逐点票表](boundary-votes.csv) · [原生成功见证](boundary-successes.csv) · [各组票数与门槛](boundary-groups.json)

| 用例与状态 | 实际受测版本和条件 | 判据与实测值 | 原始回执／原帧入口 |
| --- | --- | --- | --- |
| 三个短任务的实际接续 | Windows PhysX CPU seed 717，西北轴冻结链 | 142／310／92 步原生成功，两次真实交接读回差 0。 | [原件](cpu-chain.json) |
| 套母和旋母的独立初态 | Windows PhysX CPU。分别读取归档的真实接收位和关节起角 | 重复随机、两个预设及非法组合拒绝通过。SeatNut 起始锁栓，TurnNut 起始锁栓并啮合。 | [原件](receiving-cpu.json) |
| 四个独立起姿动作 | Windows PhysX CPU · seed 717 · 正式 reset 两预设，逐案配对归档动作及同点交接 | 套母 reference 第 222 步成功，boundary 未达；旋母 reference／boundary 第 160／93 步成功。套母 boundary 的真实前驱对照第 685 步完成。 | [原件](receiving-motion/summary.json) |
| 套母困难点同点补测 | 保持合法初态，对照自然沉降、渐入、退手阶段腕位修正及末尾 40 步保持 | 原轨迹在独立起姿未有效起吊。渐入后可抬升，释放时仍偏离轴心。补测均未触发原生啮合。 | [原件](receiving-motion/correct-release-hold/summary.json) |
| 接收阶段双向局部 reset | Pair A800 作业 162832，单次 18 分片秒，两个环境 | 两个任务各两个方向、每方向两个预设，未选行状态与 RGB 逐项相同。32 张原帧。 | [原件](review-evidence/nut-receiving-gpu/readback.json) |
| 最终提交前回归 | 正式注册入口和版本绑定的测试回执，按用例附 CPU／CUDA 后端 | SeatNut 共桌入口按原始交接记录恢复松螺母状态。公开 boundary 第 685 步完成，另外三个公开起姿分别于 222、160 和 93 步成功。 | [原件](final-review/README.md) |

## 人工复核与复现

先复现三个任务的 reference，再试 boundary。记录套母接近手势、啮合、旋紧方向和释放。

对同点冻结动作分别置入归档螺母的平移、转角、速度、整姿和完整刚体状态。只有完整刚体状态成功，公开起姿保持静置、离桌面 1 mm 的原有初始化。请在合法困难点遥操记录抓起、对轴、释放和考核步骤。

[最小复现与遥操回执](REPLAY.md) · [证据文件校验值](review-manifest.json) · [原工作空间说明](../README.md)
