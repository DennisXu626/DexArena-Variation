[当前矩形与验证](../../../position_profiles/furniture/rectangular/index.html) · [历史关键帧](native-review.html) · [媒体归档摘要](../../../position_profiles/furniture/final/current/audit/media.json)

已完成人工审核。

原始页面与录像已归档。历史清单中的哈希对应原采集版本，当前静态页另列摘要。

# Furniture Assembly · 共桌位置边界

The tested code for this archive is `3db74feaafb2`. [State and transfer review](../../../position_profiles/furniture/verification/restore/README.md) · [Interactive evidence](index.html#review)

## Current position profiles

407 accepted, 8 expected refusals and 0 mismatches in 415 requests. Transfer checks the actual loose rail before insertion and the seated rail before fastening. The source can meet its native condition while the receiving pose is refused. [Interactive page](index.html) · [Current verification](../../../position_profiles/furniture/verification/restore/README.md) · [Full point ledger](../../../position_profiles/furniture/verification/final/points.csv) · [Evidence hashes](review-manifest.json)

![Current desktop review](../../../position_profiles/furniture/verification/restore/visual/desktop.png)

[Phone view](../../../position_profiles/furniture/verification/restore/visual/phone.png) · [Rendered native action frames](../../../position_profiles/furniture/verification/final/action-frames/frames.json) · [Original boundary replay player](native-review.html#replay)

## Earlier native workspace review

LayFlatPanel、InsertRail、FastenScrew。板架、板件及散轨的阶段条件与共桌范围。

公开 reference 和 far 的十字槽插轨冷启动分别在第 484 和 511 步成功。通过正常 reset 初始化，随后仅回放冻结机器人动作。

[历史关键帧](native-review.html) · [媒体来源与校验](sources.json)

![共桌主相机起姿](range.jpg)

## 范围与边界

| 移动对象 | 粗筛范围 · mm | 最终范围 · mm | 面积 · cm² | 边框 / 内部 XY |
| --- | --- | --- | ---: | --- |
| 板架与板件 | X [-195, 35] / Y [220, 680] | X [-195, 35] / Y [225, 670] | 1,023.50 | 48 / 36 |
| 散轨与翼钉 | X [-270, -25] / Y [-710, -295] | X [-270, -25] / Y [-695, -300] | 967.75 | 46 / 32 |

[板架与板件 XY](xy-rack.png) · [板架与板件 偏航](yaw-rack.png) · [散轨与翼钉 XY](xy-rail.png) · [散轨与翼钉 偏航](yaw-rail.png)

## 主相机实录

Windows PhysX CPU · seed 717 · l24-30 冻结布局同步录像。插轨与紧钉录像使用归档翼钉场景。

[历史关键帧](native-review.html#replay)

## 验证与证据

公开 reference 和 far 的十字槽插轨冷启动分别在第 484 和 511 步成功。通过正常 reset 初始化，随后仅回放冻结机器人动作。 [补测与原件](followup/README.md)

[完整逐点票表](boundary-votes.csv) · [原生成功见证](boundary-successes.csv) · [各组票数与门槛](boundary-groups.json)

| 用例与状态 | 实际受测版本和条件 | 判据与实测值 | 原始回执／原帧入口 |
| --- | --- | --- | --- |
| 铺板正式入口与隔离 | Windows PhysX CPU seed 717。Pair 162724／162738 同卡双环境 | 东南角第 323 步原生成功。两个局部 reset 方向的未选行状态与 RGB 差为 0。 | [原件](cpu-entry-motion.json) |
| 十字槽原生插轨诊断 | Windows PhysX CPU seed 717。同一板轨初态、同一冻结动作，补入原板架 | 第 196 步轴向对准时轨根横向仍偏 252.54 mm。末次抓持在第 500 步，552 步内无入槽。 | [原件](native-insert-contact.json) |
| 沿槽路点复验 | 同起姿、原动作前 260 步，沿槽口重新对齐并推进 | 释放前最后抓持到第 532 步，其时横向偏差 0.86 mm，距挡 83.62 mm，未入槽。 | [原件](native-insert-guided.json) |
| 沿槽路点加横滚反馈 | 同起姿及路点，实际横滚误差做限幅反馈 | 第 532 步上向余弦从 0.476 增至 0.775，止挡误差为 122.22 mm，未入槽。 | [原件](native-insert-roll-feedback.json) |
| 十字槽抬高进给对照 | Windows PhysX CPU · seed 717 · 注册任务按归档初态复跑。推进段路点单调整高度 +5 mm。 | 低位路点失败。抬高后第 533 步入槽并释放，第 537 步原生成功，552 步末态静稳且距挡 0.657 mm。带板架与冻结动作重播得到同一逐步数据。 | [原件](native-insert-raised-feed-replay.json) |
| 原生翼钉独立紧钉 | Windows PhysX CPU · 正常注册 reset reference · 按板根变换重定向归档动作 | 第 194 步原生成功，实际最大角 89.05°。归档翼钉夹具对照在第 190 步成功。已测十字槽的板轨末态不直接作为翼钉关节状态。 | [原件](fasten-native-stage-v2.json) |
| 最终提交前回归 | 正式注册入口和版本绑定的测试回执，按用例附 CPU／CUDA 后端 | 公开 reference 和 far 的十字槽插轨冷启动分别在第 484 和 511 步成功。通过正常 reset 初始化，随后仅回放冻结机器人动作。 | [原件](final-review/README.md) |

## 人工复核与复现

铺板先试 reference 和 boundary。十字槽复演抬高进给的冻结动作，记录槽口、到挡、释放和静稳。紧钉试独立原生翼钉 reference，回传到角度门槛的结果。

从正式 reference 和 far 分别复验十字槽。两种抓持后立即提升的改轨首次抓持在第 46／45 步，均未达到任务抬起门槛。归档测得板轨初态仍可复现静稳入槽，紧钉独立采用翼钉实体。遥操记录首次失持及从哪侧进入。

[最小复现与遥操回执](REPLAY.md) · [证据文件校验值](review-manifest.json) · [原工作空间说明](../README.md)
