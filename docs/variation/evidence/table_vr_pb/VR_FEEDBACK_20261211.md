# Table Cleaning VR feedback · first round

操作者：pb
记录日期：2026-12-11
基线：PR #59，seed 7，世界 XY，单位 cm

## PickDebris

| 点位 | 结果 | 现场反馈 | 下一步 |
|---|---|---|---|
| `N0` | ✅ | 基线通过 | 保留 |
| `pan_corner_1` | ✅ | 通过，右侧还有余量 | 测 `pan_c1_right` |
| `pan_corner_2` | ❌ | 失败。簸箕需要向下约一个铲子底部长度，长度不含连柄 | 测 `pan_c2_down` |
| `pan_corner_3` | ❌ | 仍然太靠上，离簸箕本体太远 | 测 `pan_c3_down` |
| `pan_corner_4` | ✅ | 通过，还可以继续向下 | 测 `pan_c4_down` |
| `debris_1_corner_1` | ✅ | 通过 | 保留 |
| `debris_1_corner_2` | ✅ | 通过，但最右侧容易碰到簸箕 | 测 `debris_1_c2_inward` |
| `debris_1_corner_3` | ✅ | 通过 | 保留 |
| `debris_1_corner_4` | ✅ | 通过 | 保留 |
| `debris_2_corner_1` | ✅ | 通过 | 保留 |
| `debris_2_corner_2` | ⚠️ | 位置太极限。2 号碎屑最高位置不应超过 N0 簸箕远侧上沿 | 测 `debris_2_c2_lower` |
| `debris_2_corner_3` | ⚠️ | 与 corner 2 相同 | 测 `debris_2_c3_lower` |
| `debris_2_corner_4` | ✅ | 通过 | 保留 |
| `debris_3_corner_1` | ✅ | 通过，还可以继续向下 | 测 `debris_3_c1_lower` |
| `debris_3_corner_2` | ✅ | 通过 | 保留 |
| `debris_3_corner_3` | ✅ | 通过 | 保留 |
| `debris_3_corner_4` | ✅ | 通过，还可以继续向下 | 测 `debris_3_c4_lower` |

## DumpDustpan

| 点位 | 结果 | 现场反馈 | 下一步 |
|---|---|---|---|
| `N0` | ✅ | 基线通过 | 保留 |
| `pan_corner_1` | ✅ | 可以向右半个铲子，向下余量较大 | 与 `pan_c1_right` 对照 |
| `pan_corner_2` | ⚠️ | 比较极限，与 Pick 的 corner 2 是同一个位置问题 | 与 `pan_c2_down` 对照 |
| `pan_corner_3` | ✅ | 通过 | 保留 |
| `pan_corner_4` | ✅ | 通过 | 保留 |
| `bin_corner_1` | ✅ | 通过 | 保留 |
| `bin_corner_2` | ✅ | 通过 | 保留 |
| `bin_corner_3` | ⚠️ | 不太行。向右半个桶或一个桶后重新测试 | 测 `bin_c3_right` |
| `bin_corner_4` | ⚠️ | 极限，向右后预计会改善 | 测 `bin_c4_right` |

## 解释与边界结论

- Pick 和 Dump 对 pan 的 corner 2 给出了相同方向的失败信号。下一轮使用相同的 `pan_c2_down` 坐标分别跑两个 stage，验证这是位置边界而非任务阶段差异。
- `debris_2_corner_2` 和 `debris_2_corner_3` 的共同约束是上侧边界。下一轮把 Y 坐标降低，并保持其他物体在 N0。
- 反馈中的“半个铲子”“一个铲子底部长度”“半个桶”没有在模型尺寸表中给出可复用的厘米值。本轮 `TUNING_POINTS.csv` 先放入可直接运行的候选坐标，备注保留了现场意图。若现场测量值不同，直接改对应行即可。

## 本轮候选点

候选点保存在 [`TUNING_POINTS.csv`](TUNING_POINTS.csv)。每行是绝对世界 XY 坐标，不覆盖原始 `TASK_SCHEDULE.csv`。候选点只允许使用新的 `point_id`，并通过基础点的任务阶段继承任务定义。

可视化见 [`VR_FEEDBACK_MAP.png`](VR_FEEDBACK_MAP.png)。绿色表示已通过的原始点，红色表示失败或接近边界的原始点，橙色表示下一轮候选点。

## 坐标方向复核

2026-12-11 发现首版候选点把操作者描述的“上/下/右”误映射到常规世界 XY 图的方向。根据 `workspace_rig.py`，机器人位于桌子世界 X 负侧并朝 +X 工作；因此从机器人面向桌面的视角看，远离机器人/上方是 +X，靠近机器人/下方是 −X，右方是 −Y。`TUNING_POINTS.csv` 和点位图已按该映射修正。首版候选没有执行真人测试。

反馈中的“铲子底长”和“半个桶”仍没有实体测量值。修订后先用 5 cm 小步验证方向，垃圾桶右移候选沿世界 −Y 移动 16.25 cm（PR 桶矩形宽度的一半）。这些仍是下一轮候选值，可按实物尺寸或现场观察调整。

## 后续边界测试

| 点位/区域 | 任务 | 结果 | 反馈与边界判断 |
|---|---|---|---|
| `pan_c2_down` | Pick、Dump | ✅ | 位置合适，基本达到 corner 2 的可用极限 |
| `pan_c3_down` | Pick | ✅ | 位置合适，基本达到 corner 3 的可用极限 |
| `pan_c1_rightdown` | Pick | ✅ | 新确认的合理极限位置。参数表记录为世界 XY `(-30, -75) cm` |
| `pan_c4_leftdown` | Pick | ✅ | 新确认的合理极限位置。参数表当前记录为 `(-30, -47) cm`；相对原 corner 4 `(-26.5, -47) cm` 只改变 X，未体现点位名中的 left 位移，先保留实测输入并标记此差异 |
| `bin_c3_right`、`bin_c4_right` | Dump | ✅ | 两个右移位置都能完成倾倒 |
| `debris_2_c2_lower`、`debris_2_c3_lower` | Pick | ✅ | 两个下移位置均可完成拾取 |
| 三块碎屑的较小 X 区域 | Pick | ✅ | 三块碎屑都可沿机器人视角向下（世界 −X）继续靠近桌边，已测试到桌边仍可操作 |

这轮结果说明，pan 的 corner 2、3 下移点可作为当前可用边界参考；bin 的 corner 3、4 右移点通过；碎屑 2 两个 lower 点通过。桌面碎屑的 X 方向范围可继续向较小 X 扩展至桌边。此处记为现场 VR 可操作结果，不等同于对所有 XY 组合的验证。

参数表中已将明确通过的点更新为 `vr_pass` 备注。桌面近边缘的实际世界 X 约为 −42.5 cm，来自工作台中心 X=18 cm、深度 121 cm；详细几何定义见 `tasks/config/workspace_rig.py`。
