[当前矩形与验证](index.html) · [历史关键帧](native-review.html) · [媒体归档摘要](../../../position_profiles/pipette/final/current/audit/media.json)

已完成人工审核。

原始页面与录像已归档。历史清单中的哈希对应原采集版本，当前静态页另列摘要。

# Pipette Transfer · 共桌位置边界

The tested code for this archive is `7f42b000e122`. [State and transfer review](../../../position_profiles/pipette/verification/restore/README.md) · [Interactive evidence](index.html#review)

## Current position profiles

336 accepted, 6 expected refusals and 0 mismatches in 342 requests. A direct transfer clips the tube collision wall to both guide slabs on the current frame. An upright offset of 2.35 mm fits. At 2.75 mm the wall extends 0.25 mm into the guide. The frozen replay checks every control frame. [Interactive page](index.html) · [Current verification](../../../position_profiles/pipette/verification/restore/README.md) · [Full point ledger](../../../position_profiles/pipette/verification/final/points.csv) · [Evidence hashes](review-manifest.json)

![Current desktop review](../../../position_profiles/pipette/verification/restore/visual/desktop.png)

[Phone view](../../../position_profiles/pipette/verification/restore/visual/phone.png) · [Rendered native action frames](../../../position_profiles/pipette/verification/final/action-frames/frames.json) · [Original boundary replay player](native-review.html#replay)

## Earlier native workspace review

AspirateLiquid、DispenseLiquid。五物三站，保留 20 mm 净距和真实交接。

Windows 西北角 105° 复现吸液第 438 步、排液本段第 727 步。 原 Linux 全链 415／573／1253 步已复验。78 份历史 Windows 回执缺逐案 SDK 版本。 Windows 吸液使用默认关节噪声，排液使用默认设置。第 597 步交接，排液累计第 1324 步。

[历史关键帧](native-review.html) · [媒体来源与校验](sources.json)

![共桌主相机起姿](range.jpg)

## 范围与边界

| 移动对象 | 粗筛范围 · mm | 最终范围 · mm | 面积 · cm² | 边框 / 内部 XY |
| --- | --- | --- | ---: | --- |
| 样品杯 | X [-361, -67] / Y [-31, 50] | X [-361, -67] / Y [-31, 50] | 238.14 | 26 / 5 |
| 试管架与试管 | X [-350, -29] / Y [189, 503] | X [-350, -29] / Y [189, 503] | 1,007.94 | 44 / 36 |
| 移液枪架与移液枪 | X [-341, -149] / Y [-313, -189] | X [-341, -149] / Y [-313, -189] | 238.08 | 24 / 6 |

[样品杯 XY](xy-cup.png) · [样品杯 偏航](yaw-cup.png) · [试管架与试管 XY](xy-rack.png) · [试管架与试管 偏航](yaw-rack.png) · [移液枪架与移液枪 XY](xy-stand.png) · [移液枪架与移液枪 偏航](yaw-stand.png)

## 主相机实录

Windows PhysX CPU · seed 717 · 历史代表布局同步补录。两段在第 352 步交接。

[历史关键帧](native-review.html#replay)

## 验证与证据

Windows 西北角 105° 复现吸液第 438 步、排液本段第 727 步。 原 Linux 全链 415／573／1253 步已复验。78 份历史 Windows 回执缺逐案 SDK 版本。 Windows 吸液使用默认关节噪声，排液使用默认设置。第 597 步交接，排液累计第 1324 步。 [补测与原件](followup/README.md)

[完整逐点票表](boundary-votes.csv) · [原生成功见证](boundary-successes.csv) · [各组票数与门槛](boundary-groups.json)

| 用例与状态 | 实际受测版本和条件 | 判据与实测值 | 原始回执／原帧入口 |
| --- | --- | --- | --- |
| Linux 西北角连续链 | Pair 162724。原 Linux PhysX CPU SDK，seed 1917，冻结输入及原噪声 | 吸液第 415 步，交接第 573 步，排液累计第 1253 步。交接差 0。 | [原件](review-evidence/pair-162738/linux-cpu-motion.json) |
| Windows 同输入物理对照 | Windows PhysX CPU seed 1917，与 Linux 原始逐步读回对齐 | 首个越阈通道为第 64 步机器人 qpos，枪体第 65 步。Linux 第 415 步成功时 Windows 尚未成功。 | [原件](platform-comparison.json) |
| 闭合阶段接触窗口与动作对照 | 原冻结动作、Windows PhysX CPU。保留第 48–85 步关节命令、驱动目标、速度、接触和压头。 | 第 64 步无名指根关节误差 0.467 mrad。放缓第 62–68 步手指命令后 Windows 仍无吸液成功。Linux 归档可对照枪架接触合量，逐指接触因果待确认。 | [原件](contact-window.json) |
| 历史 Windows SDK 追溯 | 逐一打开 78 份原回执、证据包及现存的两个工作日志 | 78 份源回执与封存副本逐字节一致。所查原件均缺可绑定到该案的 SDK 版本信息。 | [原件](windows-sdk-provenance.json) |
| 双向局部 reset | Pair 162724／162738 同卡双环境 | 两个任务的四个方向通过，未选行状态及主相机 RGB 差为 0。 | [原件](review-evidence/pair-162738/runtime.json) |
| 最终提交前回归 | 正式注册入口和版本绑定的测试回执，按用例附 CPU／CUDA 后端 | Windows 西北角 105° 复现吸液第 438 步、排液本段第 727 步。 原 Linux 全链 415／573／1253 步已复验。78 份历史 Windows 回执缺逐案 SDK 版本。 Windows 吸液使用默认关节噪声，排液使用默认设置。第 597 步交接，排液累计第 1324 步。 | [原件](final-review/README.md) |

## 人工复核与复现

遥操以 Linux 样点为复现入口，试西北 105° 时回传取枪、压头、退手及试管留架状态。以第 64 步接触前后为 Windows 下轮入口。

Linux 与 Windows 采用同一输入逐指对照。第 64 步关节首次分歧前，两侧已出现枪尖与枪架的接触冲量差。首次记录到的食指近节与枪身接触为 Windows 第 65 步、Linux 第 66 步。一次放缓手指目标的对照未恢复 Windows 吸液。此证据支持运行范围差异，接触差的单一因果仍未验证。78 项历史回执缺逐项 SDK 身份，当前 SDK 连续动作结论采用另行实跑的 Linux 样点。

[最小复现与遥操回执](REPLAY.md) · [证据文件校验值](review-manifest.json) · [原工作空间说明](../README.md)
