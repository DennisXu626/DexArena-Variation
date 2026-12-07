# 螺栓螺母边界接触复核

Notebook links open the source index at the referenced experiment path. [Packet and version comparisons](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md) · [Original notebook](https://github.com/DennisXu626/DexArena-Variation/blob/a87ca8614ec5b47f48dfbdc526f39ae17786a866/docs/variation/evidence/nut/inward/contact-review.md)

2026-12-04 晚。坐标均为世界 XY（mm），偏航为登记的相对角度。一点一票，F 为核准无解点，P 为已见原生成功点，U 为待判点。每个条件组的门槛为 `floor(N/2)+1`，再内探须确认失败由边界位置所致。

| 边 | 累计内探 | 当前线 | 当前票 |
|---|---:|---:|---|
| 自由螺母东边 | 10 | X = 161 | 近邻 −15° 为 F/P/U = 1/0/2，门槛 2/3。近邻 +15° 为 0/0/3，三个常规角度各为 0/0/12。待判。 |
| 躺栓南边 | 7 | Y = −566 | 近邻 ±15° 各为 F/P/U = 0/0/3，门槛 2/3。常规 −30° 为 0/1/7，0° 和 +30° 各为 0/0/8，门槛 5/8。待判。 |

东边历史线为 211 → 206 → 201 → 196 → 191 → 186 → 181 → 176 → 171 → 166 → 161 mm。211 mm 的常规 0° 为 7/12。206 至 166 的后续触发各为 2/3，196 mm 触发组采用近邻 +15°，其余采用近邻 −15°。南边历史线为 −601 → −596 → −591 → −586 → −581 → −576 → −571 → −566 mm。−601 mm 的常规 +30° 为 5/8，−596 至 −576 的近邻 +15° 各为 2/3，−571 mm 的近邻 −15° 为 2/3。其他躺栓线中，西边共内探两次，保留 X = −362 mm。北边共内探三次，Y = 1014 mm 待判。躺栓东边仍在 X = −179 mm 待判。[东边首次签票](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-7f6577646ba5 "nut-right-p206/trigger.json") · [东边最近触发及签票](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-1ebf87752575 "nut-right-p161/trigger.json") · [南边首次签票](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-f2870b752efc "bolt-bottom-m596/trigger.json") · [南边最近触发及签票](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-592b50f7db98 "bolt-bottom-m566/trigger.json") · [西边决策](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-b8ddc7ca59b6 "bolt-left-m362/decisions.json") · [北边决策](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-f1d65d894d33 "bolt-top-p1014/decisions.json")

## 自由螺母东边

近邻 −15° 固定躺栓为（−179，−272）mm、偏航 −28°。现行三个点为 060（161，−425）、065（161，−285.90909）、071（161，−119）。卡 5 作业 `156794` 对 065 和 071 的原动作及换面共跑四份双槽，种子 717 和 1917 在第 143/144 步原生锁栓。各槽从实际 PickBolt 事件状态恢复进入 SeatNut，逐段归档带来源与读回，八槽均未入座。[布局、组票和逐点回执](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-c54b6aa831a4 "nut-right-p161/decisions.json") · [同卡轨迹和 CPU 接触原件索引](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-2239ed7398fa "nut-right-p161/contact-recheck.json")

- 060 的原动作和换面各用种子 717、1917 冷启动。锁栓发生在第 144、141 步，四份随后均无手与螺母的有效冲量接触，平移不足 0.55 mm，待同址双 CUDA。
- 065 的原动作和换面都从真实锁栓接续。冷 CPU 原动作出现右中指胶垫接触，换面仍只有这一个实际接触部位。双 CUDA 换面分别平移 32.99、33.22 mm，螺母仍在桌面。按两槽实测滑后姿态分别制备重抓，保留原 SeatNut 的前 201 步控制。两条修轨均完成两种子冷 CPU，种子 1917 在其中一条接续动作新增拇指远节与中指远节接触，四份均未入座，待同址双 CUDA。
- 071 已签一张历史 F。两种冷 CPU 原动作无手接触，换面与双 CUDA 的逐段读数仍显示未入座。新增复核使已知失败可定位至自由螺母取持段。该组其余两点继续待判。[071 签票](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-2bf1ab1e8a49 "nut-right-p161/finite/inward-p161-nut-071--15-near.json")

历史线 X = 181、176 mm 的 065/071 原动作及换面共八份双槽已收全。卡 5 作业 `156956` 的 16 槽都用各自真实 PickBolt 锁栓进入 SeatNut，均无入座。对应的 16 次独立 CPU 复跑均没有手与目标螺母的有效冲量接触，065 的最大平移小于 0.19 mm、071 小于 0.04 mm。此处各回执的坐标属于各自原线。[历史双槽原件索引](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-5a8403e5e680 "audit-p181-p176/cuda-readback.json") · [176 mm 的补录逐子步接触](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-1d85861e3a39 "nut-right-p176/contact-recheck.json") · [181 mm 的补录逐子步接触](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-8e3cfd0efe52 "nut-right-p181/contact-recheck.json")

另用 065 在 161 mm 的同一换面动作做位置对照。控制数组、Y、偏航、躺栓及种子逐项对齐，仅改变自由螺母 X。161 mm 两次均由右中指胶垫接触，平移 31.79、30.54 mm。176 mm 与 181 mm 两次均由中指远节接触，分别平移 15.26、15.19 mm 和 10.13、10.04 mm。三个坐标均无实际入座。该对照测得边界位置对接触部位和滑移的影响，065 仍缺能决定无解票的同址证据。[固定动作、改变位置的逐子步原件](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-49e12642bb5b "nut-right-p161/contact-x-control.json")

## 躺栓南边

近邻 ±15° 的西南、中点、东南 X 分别为 −362、−289.28571、−179 mm，固定自由螺母为（−85，−119）mm、偏航 26°。卡 1 作业 `156957` 共 9 份双槽，包括六个登记条件的原动作、西南两个偏航的降速及西南 −15° 按双槽实测静止栓姿生成的二抓。18 槽均未触发 PickBolt 原生锁栓。[布局、组票和逐点回执](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-1a6e3dcb5330 "bolt-bottom-m566/decisions.json") · [全部双槽和逐子步接触原件索引](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-b9e3005a6620 "bolt-bottom-m566/contact-recheck.json")

西南 +15° 原动作的 1917 CUDA 槽相对控制首帧抬升 93.28 mm，到固定盘最近 437.04 mm。冷 CPU 同种子在抬升区间有拇指和中指胶垫接触，随后失持，原动作和降速均伴有邻螺母偏离 2 mm 限制。西南 −15° 冷 CPU 原动作种子 717 有胶垫夹持和短时抬升，两槽 CUDA 在原动作及降速中未有效搬运至盘。中点 +15° 的冷 CPU 以早期拇指接触、后段短时中指接触为主，栓体未有效抬离桌面。轴向修轨以独立已成功 PickBolt 的接触段为来源，在登记坐标重新起跑，逐步回到固定盘轨迹。九种备选在各自 donor 种子下均未锁栓，其中三种已完成 717、1917 的逐子步复核并列入 GPU 冻结清单。[轴向修轨输入及 CPU 来源](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-8773ea2aa822 "contact-pair-plan.json")

对西南 +15° 原动作仅改变躺栓 Y，其余布局、种子及控制数组逐值一致。相对首帧，−566 mm 的 1917 种子抬升 129.61 mm，−571 mm 的 717 种子抬升 128.83 mm 并到盘最近 125.86 mm，−576 mm 两种子均抬升不足 6 mm。六次均出现邻螺母超差，均未锁栓。位置改变了持栓和搬运表现，同一输入对照仍不足以把失效归因到边界位置。[固定动作、改变位置的逐子步原件](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-f440d1457a8b "bolt-bottom-m566/contact-y-control.json")

## Server 3 实测续跑

Server 3 `lyg0295` 使用 A800，物理卡绑定由作业内的 UUID 与 Slurm 分片双向核验。迁移沿用同一 PR #45 冻结源码和 SDK，采用与原入口相同的 v30 双环境程序。每份原始回执同时记录准确的物理卡、两个种子、实际前驱、控制与轨迹的 SHA-256。

| 作业 | 物理卡 | 双槽个案 | 原生结果 |
|---|---:|---:|---|
| `157128` | 1 | 2 | 南边西南 ±15° 轴向修轨，均无锁栓 |
| `157129` | 5 | 2 | 东边 060 原动作与换面，各槽均真实锁栓，均无入座 |
| `157130` | 6 | 2 | 东边 065 两条基于实际滑后姿态的重抓，各槽均真实锁栓，均无入座 |
| `157131` | 7 | 1 | 南边中点 +15° 轴向修轨，均无锁栓 |
| `157155` | 1 | 2 | 南边西南 +15° 第 351、357 步后直立搬运修轨，均无锁栓 |
| `157156` | 5 | 2 | 东南（−179，−566）mm 近邻 ±15°，均无锁栓 |
| `157157`、`157158` | 6、7 | 各 1 | 东北（−179，1014）mm 近邻 +15° 的两个成功来源修轨，均无锁栓 |

上表 8 个作业均 `COMPLETED / 0:0`，13 个双槽个案原件已回收。西南 +15° 前缀修轨避开邻螺母的超差，1917 槽仍失持，离固定轴最近 443.54 mm。东南 +15° 与 −15° 实测抬高均不足 0.30 mm。东北两条轴向修轨各槽均不足 1 mm。当前边界组票按已签原件读回，失败动作保留物理读数。[第一批逐槽证据](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-424171b0cdde "server3-contact-pairs-20261205/readback.json") · [第一批 Slurm](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-a9592613850b "server3-contact-pairs-20261205/slurm-accounting.txt") · [第二批逐槽证据](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-b15e66438ec5 "server3-position-frontier-20261205/readback.json") · [第二批 Slurm](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-20ab642cee29 "server3-position-frontier-20261205/slurm-accounting.txt")

对 060 使用归档中确已入座的冻结动作，保持 Y = −425 mm、偏航 −15°、固定躺栓和所有控制不变。独立冷 CPU 在 X = −85 mm 两种子均在第 318 步入座，入座前抬高 129.40–129.44 mm，最近轴 0.36–0.61 mm。仅移至 X = 161 mm，两种子仍在 PickBolt 第 258、259 步锁栓，但均无有效手指冲量，距轴最近超过 491 mm。卡 5 的 `157172` 用两个独立进程在同一卡并行，每案均有两个环境。两个坐标都在第 258、257 步实际锁栓，内侧随后在第 282、281 步入座，外侧未入座且距轴最近 492.11、494.28 mm。此结果明确了该冻结轨迹随 X 改变的接触与入座差异。卡 6 的 `157173` 扫掠使 060 两槽平移 33.92、35.46 mm，抬升不到 0.01 mm。卡 7 的 `157174` 为 065 改用另一条已实测成功的换面抓取来源，两槽均无入座。三单均为 `COMPLETED / 0:0`。060 和 065 仍缺可比较的稳定取持，维持待判。[同输入 CPU 对照及前驱](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-db9973d7df1b "nut-right-p161/matched-interior-cpu.json") · [同卡 CUDA 对照和另两条修轨](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-ef924417b5f8 "server3-seat-causality-20261205/readback.json") · [第三批 Slurm](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-82802997965d "server3-seat-causality-20261205/slurm-accounting.txt") · [060 指尖深度调整的 CPU 原件](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-4088220d9af1 "nut-right-p161/east-060-finger-depth-readback.json")

随后按两个实际停滞姿态生成的 060/065 重抓继续复核。060 的第一种 donor 两种子抬高 162.40、166.53 mm，最近轴 8.78、18.37 mm，仍未入座。第二种 donor 仅抬高 0.01 mm。065 的两个 donor 均无有效抬高，最近轴约 372 mm。四槽均在真实前驱后失败，不能将其记为位置无解票。[同址重抓四槽](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-e7651cae3f4c "server3-seat-regrasp-20261205/readback.json") · [重抓 Slurm](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-6275e02a5882 "server3-seat-regrasp-20261205/slurm-accounting.txt")

## 复现及调度

逐子步实测采用 PR #45 任务源码 `d11efb5f7b06da4cf74cc4046ffa8f5030f2851a`，本地 PhysX CPU 逐种子冷进程记录每控制步的姿态和关节读数，每步 20 个物理子步记录碰撞体和冲量。校验同表物体起姿、原始控制逐值一致、实际交接、原生事件与 SHA-256。每条 CPU 回执同时包含实际碰撞几何清单。CUDA 证据核对 A100 实体卡、独立双槽、SDK、冻结动作及真实轨迹，原 CUDA 轨迹未采集逐子步碰撞冲量。[CPU 复现入口](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-1c2c97b68c06 "../recheck_boundary_contacts.py") · [原件校验入口](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-cacf481029ed "../readback_boundary_contacts.py")

原 Pair 节点 `lyg0318` 在 Slurm 显示 `MIXED+DRAIN`，原因是 22:33:19 报告的 `Duplicate jobid`。Monica 报告卡 1、5 的显存为 `0/0 MiB`。两卡 `sbatch --test-only` 返回 `Requested node configuration is not available`。旧 ID `156794`、`156956`、`156957` 当前为恢复时重挂起，原执行分别有 4、8、9 条完成回执。续跑采用单独的 Server 3 原件目录。[Server 4 Slurm 和 Monica 回读](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-7a6c574f5d39 "current-paired-slurm-readback.json") · [分卡试提交回读](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-59d72a4a016a "current-paired-slurm-preflight.txt") · [Server 3 复现入口](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-664e082cd137 "../server3_contact_dispatch.py") · [Server 3 回收及原件校验](../../../position_profiles/nut_bolt/verification/restore/historical-sources.md#file-b119a04a2968 "../server3_contact_readback.py")
