# Office Desk · 共桌位置边界

The December 8 review covers the rebuilt geometric domains, final rectangular profiles and four continuous two-arm episodes. [Current review](index.html) · [Reproduction and evidence](../../../position_profiles/office/screen/README.md)

## Archived boundary campaign


The latest tested code is `f74607eff449`. [State and transfer review](../../../position_profiles/office/verification/restore/README.md) · [Interactive evidence](archive-20261207.html#review)

## Current position profiles

529 accepted, 7 expected refusals and 0 mismatches in 536 requests. Each heading uses its own frozen 300-step tape at X = 180 mm, seed 17. Removing the last 12 commands challenges each previously successful point independently. [Interactive page](archive-20261207.html) · [Current verification](../../../position_profiles/office/verification/restore/README.md) · [Full point ledger](../../../position_profiles/office/verification/final/points.csv) · [Evidence hashes](review-manifest.json)

![Current desktop review](../../../position_profiles/office/verification/restore/visual/desktop.png)

[Phone view](../../../position_profiles/office/verification/restore/visual/phone.png) · [Rendered native action frames](../../../position_profiles/office/verification/final/action-frames/frames.json) · [Original boundary replay player](native-review.html#replay)

## Earlier native workspace review

OpenLaptop、TypeKeys、ClickMouse。三设备共桌，分别从三个任务的原生起姿进入正式矩形。

Pair 163134 按原 R2 条件完成 Linux CUDA 工程复跑。三个任务六个 reset 方向中，未选物理状态、控制目标和相机原帧均保持一致。正式审阅待维护者回执。

[打开离线展示](native-review.html) · [媒体来源与校验](sources.json)

![共桌主相机起姿](range.jpg)

## 范围与边界

| 移动对象 | 粗筛范围 · mm | 最终范围 · mm | 面积 · cm² | 边框 / 内部 XY |
| --- | --- | --- | ---: | --- |
| 右手开盖 | X [-85, 230] / Y [-246, -135] | X [-85, 145] / Y [-246, -135] | 255.30 | 30 / 12 |
| 左手打字 | X [-240, -60] / Y [355, 777] | X [-240, -60] / Y [355, 777] | 759.60 | 42 / 24 |
| 右手点击 | X [-335, -109] / Y [-792, -575] | X [-335, -109] / Y [-792, -575] | 490.42 | 32 / 16 |

[右手开盖 XY](xy-laptop.png) · [右手开盖 偏航](yaw-laptop.png) · [左手打字 XY](xy-keyboard.png) · [左手打字 偏航](yaw-keyboard.png) · [右手点击 XY](xy-mouse.png) · [右手点击 偏航](yaw-mouse.png)

## 主相机实录

Windows PhysX CPU · seed 717 · 团队归档三条独立短任务录像。样点编号原样收录于媒体索引。

[回放及关键帧](native-review.html#replay)

## 验证与证据

Pair 163134 按原 R2 条件完成 Linux CUDA 工程复跑。三个任务六个 reset 方向中，未选物理状态、控制目标和相机原帧均保持一致。正式审阅待维护者回执。 [补测与原件](followup/README.md)

[完整逐点票表](boundary-votes.csv) · [原生成功见证](boundary-successes.csv) · [各组票数与门槛](boundary-groups.json)

| 用例与状态 | 实际受测版本和条件 | 判据与实测值 | 原始回执／原帧入口 |
| --- | --- | --- | --- |
| 三任务正式入口与代表动作 | 受测源码 3f2f6b8。Windows PhysX CPU 与同卡双 CUDA | 三个代表点首成 176／637／99 步。范围采用正式工作表。 | [原件](integration/README.md) |
| TypeKeys 绿色标记原触发条件 | Windows CUDA 修后作者原件。旧 Linux 反例作业 144137 | 两方向各四路未选行 RGB 无变化，标记到目标键帽预期点最大分量误差 5.96×10⁻⁸ m。 | [原件](review-evidence/typekeys-review/README.md) |
| TypeKeys 归档原件重新读回 | 对作者实测树 441d5bef 的八对原图重新校验哈希并逐像素比较 | 两个方向中未选键盘位姿及目标标记读数相同，选中行均移动，八对图像差均为 0。独立运行待指定审验人完成。 | [原件](typekeys-archive-recheck.json) |
| 最终提交前回归 | 正式注册入口和版本绑定的测试回执，按用例附 CPU／CUDA 后端 | Pair 163134 按原 R2 条件完成 Linux CUDA 工程复跑。三个任务六个 reset 方向中，未选物理状态、控制目标和相机原帧均保持一致。正式审阅待维护者回执。 | [原件](final-review/README.md) |

<a id="人工复核入口"></a>

### Original Office experiment archive

The historical integration receipt identifies the read-only archive at `lyg0295:/data/home/lyt/office-coarse-grid-20261203/human-review-20261204/office-desk-integration.zip`. Its recorded SHA-256 is `1114a7d7b63d895ccbb986f63b0655f561d51b73cb39136d42c1adcb0eea9767` (8,504,593 bytes). [Archive manifest and access record](integration/verification.json) · [Current public action archive](../../../position_profiles/office/actions.json)

## 人工复核与复现

先按交接包独立复核 R2 两个方向。遥操先试 TypeKeys 标称点，再试右上角 −30°；记录接近方向和中断键位。

原版材质核对会把重名渲染部件视为冲突。检查器加入三角属性哈希和逐组数目，并校验同组原版材质。修后按旧 R2 的 env1 请求和 env0 反向重试，另回归两任务。Dennis 或指定审验人独立运行待回执。人工先试标称，再试右上角 −30°。

[最小复现与遥操回执](REPLAY.md) · [证据文件校验值](review-manifest.json) · [原工作空间说明](../README.md)
