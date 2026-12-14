# pb · Table Cleaning VR 遥操首轮计划

操作者 **pb**（GitHub `jaychou6266-wq`）。本轮采用 PR #59 的固定朝向 XY 候选矩形，源码版本为 `414e7eb1aaaebdd1a3557bbc031b1f40eb210342`。首轮测试 **24 个布局、34 个任务点**，其中 Pick 20 项、Dump 11 项、Long 3 项。清单中的 `not_tested` 表示编排时的真人测试状态。[逐项排程与完整坐标](TASK_SCHEDULE.csv) · [PR #59 原始方案](../../TABLE_VR_RECTANGLE_V2.md)

2026-12-08 在采集机用 CPU 对 34 项分别做了两次 reset。68 次初态回读与请求相符，相同任务点的两次读数一致。桌面碎屑实际最小中心距为 3.5000026 cm，11 个 Dump 初态均在簸箕内装有三块。Pick 的 N0 镜像和带录制遥操、Dump 的近距镜像、Long 的远距带录制遥操均已完成软件干跑。真人 VR 尝试数为 0。[核对结果与原始记录索引](RESET_CHECK.json)

## 单物体四角

以下为物体根节点的绝对世界 XY，单位 cm。同一行四角按 PR 的编号依次为左下、右下、右上、左上（图上 X 向右、Y 向上）。每次只移动一件物体，其余物体用 N0 参考位。Dump 的三块碎屑始终使用原生簸箕内装载。

| 点位 ID 前缀（后接 1、2、3、4） | 1 | 2 | 3 | 4 | 首轮任务 |
|---|---|---|---|---|---|
| `pan_corner_` 簸箕 | (−26.5, −70) | (3.5, −70) | (3.5, −47) | (−26.5, −47) | Pick、Dump |
| `bin_corner_` 垃圾桶 | (−27.5, 2) | (5, 2) | (5, 30) | (−27.5, 30) | Dump |
| `debris_1_corner_` 碎屑 1 | (−35, −38) | (−10.6, −38) | (−10.6, −32) | (−35, −32) | Pick |
| `debris_2_corner_` 碎屑 2 | (−7.5, −36) | (7.5, −36) | (7.5, −12) | (−7.5, −12) | Pick |
| `debris_3_corner_` 碎屑 3 | (−26, −29) | (−12, −29) | (−12, −15) | (−26, −15) | Pick |

例如 `debris_2_corner_3` 把碎屑 2 放到 (7.5, −12)。`N0` 的簸箕约 (−12, −52)，桶约 (−12, 4)，三块碎屑依次约 (−13.3344, −33.0559)、(−7.1500, −27.8917)、(−13.6133, −28.5346)。运行使用 PR 原精度。种子固定为 7，初始 yaw 偏移为 0°，高度沿用任务原值。簸箕模型内置的 90° 朝向已包含在资产中。[原始米制范围](../table_vr_rectangle_v2/VR_RECTANGLES.json) · [PR 的范围对照图](../table_vr_rectangle_v2/REGIONS_COMPARISON.png)

## 三组联合布局

| ID | 簸箕 | 桶 | 碎屑 1 | 碎屑 2 | 碎屑 3 | 首轮任务 |
|---|---|---|---|---|---|---|
| `J_GAP` | N0 | N0 | (−12, −32.3) | (−7.5, −31) | (−12, −28.8) | Pick |
| `J_NEAR` | (−12, −47) | (−12, 2) | (−12, −38) | (−7.5, −36) | (−12, −29) | Pick、Dump、Long |
| `J_FAR` | (−26.5, −70) | (5, 30) | (−35, −38) | (7.5, −12) | (−12, −15) | Pick、Dump、Long |

| ID | 碎屑 1 / 2 / 3 各自到簸箕（cm） | 簸箕到桶（cm） | 碎屑两两间距（cm） | 观察重点 |
|---|---|---:|---|---|
| `N0` | 18.99 / 24.59 / 23.52 | 56.00 | 4.53–8.06 | 基线拾取、入槽、倾倒 |
| `J_GAP` | 19.70 / 21.48 / 23.20 | 56.00 | **3.50**–5.01 | 碎屑 1 和 3 在允许的最近间距，观察手指是否带动邻块 |
| `J_NEAR` | 9.00 / 11.88 / **18.00** | **49.00** | 4.92–9.00 | 三次投放都很近，检查松手、退手和短距离转运 |
| `J_FAR` | 33.11 / **67.23** / 56.88 | **104.84** | 19.73–**49.82** | 抓最远的碎屑 2，再跨到桶侧，观察越沿和途中掉落 |

距离取初始根节点之间的 XY 直线。实际手腕轨迹还包含抓柄、抬升和绕过桶沿的移动。最近摆位让簸箕和桶在 X 上对齐，两者 Y 至少相隔 49 cm。碎屑 3 与簸箕的 Y 至少相隔 18 cm，因此三次拾取里最长的一次最少也要 18 cm。`J_FAR` 使用相反端点，同时达到簸箕到桶、最远碎屑到簸箕、两块碎屑之间这三项最大距离。每个桌面布局均逐对检查了 3.5 cm 间距。[联合布局俯视图](JOINT_LAYOUTS.png)

## 任务与顺序

每个任务点首轮安排一次有效操作。遇到困难时可保持相同点位复测，并在新的尝试序号下记录改变的接近方向或动作。

1. **基线**。先在 `pick/N0`、`dump/N0` 确认操控、装载及原生成功读数。
2. **单物体四角**。Pick 跑簸箕和三块碎屑的 16 个角点，Dump 跑簸箕和垃圾桶的 8 个角点。记录具体摆位和受阻动作。
3. **短程组合**。先跑 `pick/J_GAP`，再在 Pick、Dump 各跑 `J_NEAR`、`J_FAR`。Dump 行的桌面碎屑坐标为空，三块会随簸箕就位。
4. **连续长程**。按 `long/N0`、`long/J_NEAR`、`long/J_FAR` 依次测试。从桌面初态连续做完拾取和倾倒，中间保持同一回合。原 46 点中的边中点和中心留作定位问题时补测。

| 阶段 | 完整环境 ID | 操作与记录 |
|---|---|---|
| Pick | `TableCleaningPickDebris-Sharpa-v1` | 右手逐块拾取并释放入簸箕。记录 `n_in_pan`、`picked`、`success`，并观察三块是否实际落槽、松手后是否滑出。 |
| Dump | `TableCleaningDumpDustpan-Sharpa-v1` | 原生预装三块，抓柄抬起、转运、越桶沿倾倒。记录 `n_on_bin_floor` 和 `success`。原生成功要求三块在桶底连续 10 步。放回簸箕另记为操作质量。 |
| Long | `TableCleaningLong-Sharpa-v1` | 右手从桌面拾取三块，接着抓柄倒入桶。记录拾取锁存、接续时仍在簸箕内的数量、桶底计数、最终 `success` 和受阻阶段。 |

## 在采集机使用

本机工作区是 `/home/pair/SoftHandGrasping/data/diagnostics/table_cleaning_position_dev`，分支是 `pb/table-cleaning-vr-pr59`。两个主控终端都在此目录操作。清单中的 `task_id` 对应 PR 源环境，启动日志里的 `…PB_<点位>-v1` 对应该任务的固定布局。入口复用采集机的右手 MANUS 指姿、Quest 手柄腕位、Sharpa 校准和原遥操录制器。机器配置位于 `.local/teleop/workstation.env`。

```bash
cd /home/pair/SoftHandGrasping/data/diagnostics/table_cleaning_position_dev
tools/variation/table_vr_pb/run.sh list --stage pick
tools/variation/table_vr_pb/run.sh show --stage dump --point J_FAR
tools/variation/table_vr_pb/run.sh check --stage pick --point N0
```

沿用 package_opening 的 MANUS 输入及重定向服务（手指端口 6668）和已连接的 SteamVR/ALVR 会话。已有输入进程可直接复用。新开机时，在两个终端分别启动输入与重定向。

```bash
cd /home/pair/sharpa-manus-sdk/client
./SharpaManusClient.out
```

```bash
cd /home/pair/sharpa-manus-sdk/retargeting_alg_release_V4.0
/home/pair/miniconda/envs/sharpa_retarget/bin/python -B -u retargeting_manus_demo_multiprocess.py -hand_action_address tcp://127.0.0.1:6668
```

镜像和遥操使用相同的 `--stage` 和 `--point`。在开发区的镜像终端先执行第一条，戴稳头显、自然朝前、按 Enter 并等到 `READY`。遥操终端再执行第二条。

```bash
tools/variation/table_vr_pb/run.sh mirror --stage pick --point N0
tools/variation/table_vr_pb/run.sh teleop --stage pick --point N0 --record
```

在遥操终端的 `place` 状态按 `r`，看到录制已就绪后按空格进入 `follow`。每次 reset 会重用所选布局和 seed 7。切换布局时先在 `place` 处理当前录制并退出两个终端里的进程，再使用新点位重启。单独检查完整清单用 `tools/variation/table_vr_pb/run.sh check --all`。

## 每次尝试留什么

真实镜像与遥操分别写入 `outputs/table_vr_trials/<stage>/<point_id>/<role>_<时间>_<唯一后缀>/`。每个目录有米制请求 `request.json` 及历次 `reset_*.json`，包括 PR、点位、seed、机器人、世界 XYZ 和四元数 wxyz、初态误差、原生计数。Dump 还保存三块碎屑的簸箕局部 XYZ。录制器将实际保存的回合放在遥操目录的 `session_*/episode_*/` 下。

遥操目录中有 `ATTEMPTS.csv`。每次尝试加一行，填写任务、点位、尝试序号、对应 reset、原生 success、人工观察、失败阶段、接近方向、是否高抛或滑出、回合或录像位置。失败尝试也保留。中断或跟踪异常可记 `aborted`，没有原生结果时该列留空。软件自检独立存入 `outputs/table_vr_trials/_checks/`。计划与回传按 `stage + point_id` 对齐。[回传表头](ATTEMPTS_TEMPLATE.csv) · [Package Opening 的点位回传做法](https://github.com/DennisXu626/DexArena-Variation/pull/58)

## VR 反馈与快速调点

2026-12-11 的首轮及后续 Pick/Dump VR 反馈记录在 [VR_FEEDBACK_20261211.md](VR_FEEDBACK_20261211.md)，历史点位状态见 [VR_FEEDBACK_MAP.png](VR_FEEDBACK_MAP.png)。2026-12-14 提出的正式范围四角和综合长程点见 [FEASIBLE_RANGES_20261214.md](FEASIBLE_RANGES_20261214.md) 与 [VR_FEASIBLE_RANGES_20261214.png](VR_FEASIBLE_RANGES_20261214.png)。`long/feasible_boundary_long` 已由操作者确认通过，本轮整体范围记录为综合 Long 边界测试通过。范围图使用 `python3 tools/variation/table_vr_pb/plot_feasible_ranges.py` 重新生成。后续临时坐标写入 `TUNING_POINTS.csv`，单位为厘米，使用绝对世界 XY。原始 `TASK_SCHEDULE.csv` 继续保留为 PR 点位基线。

候选方向使用机器人视角映射：机器人从世界 X 负侧朝 +X 工作，因此视野上方/远离机器人是 +X，下方/靠近机器人是 −X，右方是 −Y。候选点已按此映射生成。反馈中提到的物体自身尺寸没有实测时，候选位移按 5 cm 小步先行验证，可在 CSV 中直接微调。

每行提供 `stage`、唯一 `point_id`、对应任务的 `base_point_id`，以及簸箕、桶和桌面碎屑坐标。点位载入时会从基础点复制该任务的定义，再覆盖 CSV 中填写的坐标。Dump 的碎屑坐标列留空，任务仍按原生逻辑将三块碎屑预装在簸箕里。保存 CSV 后，直接使用相同入口启动：

```bash
tools/variation/table_vr_pb/run.sh show --stage pick --point pan_c2_down
tools/variation/table_vr_pb/run.sh check --stage pick --point pan_c2_down
tools/variation/table_vr_pb/run.sh mirror --stage pick --point pan_c2_down
tools/variation/table_vr_pb/run.sh teleop --stage pick --point pan_c2_down --record
```

`show` 会显示米制实际请求，`check` 会做一次模拟器初态回读，`mirror` 和 `teleop` 可直接使用编辑后的点位。`--all` 也会包括 `TUNING_POINTS.csv` 中的条目。新的坐标值和表格文件散列会写入每次尝试的 `request.json`、`reset_*.json` 和运行指纹。

可以直接编辑某行坐标后重复运行同一 `point_id`。如果要并列保留两个不同坐标版本，请复制一行并使用新的 `point_id`。不要求每次改坐标都新增点位 ID。碎屑之间仍必须至少间隔 3.5 cm，seed 字段和朝向偏移字段也保留在表中。
