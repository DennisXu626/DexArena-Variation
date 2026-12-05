# Table Cleaning XY v1 — 有限仿真验证完成，待遥操

2026-12-05，本轮固定初始朝向的 XY 流程已完成。最终交付为 [米制配置](TABLE_CLEANING_XY_V1.json)：五个对象各一个 6 边简单多边形，以及留 5 mm 余量的内接轴对齐矩形。没有实现 RL 随机采样策略。

## 验证结果

| 范围 | Pick | Dump | 连续 Long |
|---|---:|---:|---:|
| 单对象：其他对象固定于参考布局 | 177/177 | 93/93 | 65/65 |
| 多对象联合：固定 23 个组合 | 23/23 | 23/23 | 23/23 |

以上均通过独立检查器：核对固定计划、实际初始化、固定初始 actor 朝向、原生机器人初态、原生任务与末帧判据，以及不超过 5 mm 的迁移/接续姿态误差。每点从原生 reset 开始，连续 Long 在同一环境接续动作，不恢复中间物体或任务状态。不同点允许使用不同成功动作；这些计数表示存在成功回执，不是统一策略的成功率。

- [单对象最终汇总](single-object-verification-v2/VALIDATION_SUMMARY.json)、[逐点 CSV](single-object-verification-v2/POINTS.csv)
- [联合最终汇总](joint-verification-v1/VALIDATION_SUMMARY.json)、[逐点 CSV](joint-verification-v1/POINTS.csv)
- [扩展 Long 固定计划](SUPPORT_LONG_VALIDATION_PLAN.json)
- [多边形/矩形图](figures/REGIONS.png)

联合计划的 16 个 GF(4) 正交组合覆盖任意两对象的全部 16 种矩形角点配对，另有 1 个中心和 6 个多边形极值组合。不是五对象所有角点穷举，有限点成功不证明连续笛卡尔积可独立采样。

## 区域

坐标为世界 actor-root XY，单位 m，固定初始 yaw 偏移 0，高度沿用原任务。完整多边形顶点在米制配置中。

| 对象 | 多边形面积 cm² | 内接矩形 X | 内接矩形 Y |
|---|---:|---|---|
| 簸箕 | 200 | [-0.198964, -0.131036] | [-0.578964, -0.511036] |
| 桶 | 475 | [-0.265, -0.075] | [0.025, 0.215] |
| 碎屑 1 | 87.5 | [-0.261, -0.121] | [-0.365, -0.325] |
| 碎屑 2 | 175 | [-0.070, 0.020] | [-0.275, -0.135] |
| 碎屑 3 | 75 | [-0.225, -0.135] | [-0.275, -0.235] |

矩形表中坐标有舍入，程序使用 JSON 原精度。多边形来自数据支持的连通单元，没有用凸包跨越失败/未测槽；“最大矩形”仅针对拟合域及指定余量，不是全局最大可达域。

## 槽底审计与动作修复

原生 Pick 验收盒比实际槽底投影宽。额外 [单对象 XY 槽底投影审计](single-object-verification-v1/PICK_FLOOR_FOOTPRINT_AUDIT.json) 中 160/177 点的三块中心均覆盖槽底，其余 17 点全部有成功连续 Long 回执；其中 10 点是发现问题后额外补测，使 Long 从 55 增至 65 点。[联合审计](joint-verification-v1/PICK_FLOOR_FOOTPRINT_AUDIT.json) 中 19/23 覆盖槽底，4 个存疑布局也全部有成功 Long。投影检查是几何代理，不是接触力或 Short 末态真实支撑证明；此局限保留在最终 JSON 中。

最初最短 Pick 示范同时搬运两块，按三个独立动作分段会出错；扫描后选用独立搬运参考。Long 按桥接后实际簸箕姿态迁移倾倒动作。联合 018 曾出现第1块落在宽验收盒后部、接续留桌的情况；通过实际关节轨迹、拾取顺序与槽底放置目标修复，最终连续 Long 三块全部入桶。IK 超限尝试未计入通过，原布局不变，全部原失败保留。

## 适用条件与遥操交接

- 基线 main `00cc8e0469207afa03e49981fa65aa5cb2d144fe`；单右臂 Sharpa、单环境 `physx_cpu`、seed 7、机器人初态噪声 0。任务、机器人、物理和成功判据源码未改。
- Dump 三块按原生簸箕局部坐标装载；桌面碎屑位置域只用于 Pick/Long。静态桶在构建时设置位置。
- 实际 cooked 碰撞形状下，所有候选初始组合最小桌边余量 0.0315067 m、实体间隙 0.0205677 m，仅支持初态几何检查。
- 尚未证明跨种子/多环境/其他后端稳健性，未量化完整相机可见性，也未完成真实机器人遥操。优先复核边界、联合018、槽底投影存疑点，以及远距离抓柄/倾倒。遥操失败先固定点位区分动作与物理限制，再决定是否收边。
- 状态为 `finite_simulation_verified_pending_teleoperation`，不能推广为真实任务成功、全局最大范围或连续独立采样保证。

## 复现与保存

[工作流](../../TABLE_XY_WORKFLOW.md)。远程持久目录 `/data/home/pb/table-xy-20261204-v1`；全部计算通过 pair-slurm，未在作业外跑 GPU 仿真。Monica 已实现当前 Windows 用户加密缓存自动登录与实时占用解析，入口 `tools/monica/README.md`，常规运行无需用户截图。

最终视图保留原始来源报告 SHA-256；失败、中断、版本化脚本、动作 NPZ、逐步 trace 均保留。本地完整压缩包位于 `outputs/table_xy_session/table-xy-evidence-final-20261205.tar.gz`，大文件不进入 Git。Windows CRLF 与 Git LF 字节 SHA 不同，实际源码包和 SOURCE_MANIFEST 保存执行字节，已核对归一化内容与基线一致。

当前 Slurm 队列为空；提交内容包含新工具与证据。本工作树独立于 Package Opening PR #55 和其他任务工作区。早期候选配置、v1单对象汇总、PAUSE_SUMMARY和检查点均是历史证据，以本 README、最终 JSON、v2单对象汇总及联合v1汇总为准。


PR内附 RAW_REPORTS_AND_EXECUTED_TOOLS.tar.gz（原始回执、执行工具版本、计划、日志和源码包，不含大型动作NPZ/逐步trace）；RAW_ARCHIVE_MANIFEST.json 记录包内逐文件散列及外部完整包SHA。历史作业脚本的版本化依赖从此包读取，详见 tools/variation/TABLE_XY_README.md。


为控制PR体积，完整 report.json 已收入上述元数据压缩包，未作为展开文件重复提交。需要运行独立检查器时，将压缩包解到临时目录即可得到 single-object-verification-v2 和 joint-verification-v1 的完整报告；仓库直接提供汇总和逐点CSV。


