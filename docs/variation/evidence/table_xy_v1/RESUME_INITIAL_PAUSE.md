# 暂停接续记录：2026-12-04

用户明确请求暂停，待到公司后再继续。暂停时 Slurm `squeue --me` 为空，没有遗留作业；没有继续拟合或提交新试验。远端动作、回执和代码仍在持久目录，本地已下载 `outputs/table_xy_session/paused-reports-20261204.tar.gz`。

## 工作目录与范围

- 当前工作树：`C:/Users/Bobpeng/.codex/worktrees/table-cleaning-xy/DexArena_Variation_location`。
- 分支：`codex/table-cleaning-position-variation`，基线 main `00cc8e0469207afa03e49981fa65aa5cb2d144fe`。Table 本轮尚无 commit/push/PR；Package PR #55 保持原状。
- 远端：`pair-server3` / lyg0295，`/data/home/pb/table-xy-20261204-v1`。
- Python：`/mnt/ceph2/wj/miniconda/envs/ms3/bin/python`。
- GPU：用户本轮 Monica 图已确认 G1 空闲显存多、Shard 13/14；通过 sbatch、--gres=gpu:1、--export=NONE、单 CPU 执行。恢复时先看资源是否变化。
- 模型资产：`/mnt/ceph2/DexArena/assets/task_object_meshes/TableClean`；机器人资产只读复用 Package 工作目录 `tasks/assets`。默认外观，Sharpa 右臂，num_envs=1，physx_cpu，robot noise0，固定初始 built orientation（根四元数 identity），只做 XY。
- 不修改任务默认 reset、成功判据、物理、机器人；不做 RL 随机采样策略。外层少边保守多边形与内接矩形还未正式发布。

## 重要诊断

1. 154582 六条 frame-zero 回放 6/6 成功。原生静置/初始化 154660 全部完成；runtime collision geometry 完整。真实桌面 XY 为 X[-0.424499989,0.784500003]、Y[-1.208999991,1.208999991] m。
2. `coarse-geometry.json` 核验五个原候选网格的任意初始组合：桌边 >=3.15067 cm，实体间隙 >=2.05677 cm。只是初态几何证明。
3. 最短 Pick 示范 `source_65b01d5526fe658`（300 步）把第 1、3 块一起带走，原迁移算法错误地按三次独立拾取分段。旧失败不能用来收缩物理边界。100 条成功示范中 93 条有分开的三次 XY 搬运。`source_9564eb031ed2393`（327 步）是最短独立搬运模板。
4. 完整同点位复测：154800 第 1 块 13/15；154801 第 3 块 8/16。结合旧的真实成功点，第 1 块应达到 14/15。第 2 块原 13/15，加同点修复达到 14/15。
5. Dump 参考 `source_d1c14dfb9aa5f92` 有约 74°、53 帧高位充分倾倒。154806 桶原网格 30/30 成功；154805 簸箕原网格 19/25 成功（与旧 dump 结果取同点位成功并集）。簸箕原 Pick 为 23/25。
6. 原生点和簸箕/桶 X±3 cm 共五点，Short 都已有成功动作，连续 Long 通过多个同点位动作的并集覆盖五点；没有统一策略稳健率结论。部分点依赖额外倾倒角版本，最终要检查其 Short IK 质量是否满足 5 mm guard，不能只引用 Long 成功。
7. 一些 Dump 记录的全局最大倾角来自成功后的回落/侧翻，不是倾倒段。**本地当前 `retarget_table_xy.py` 已修为在桶附近且 root 高于桶沿 2.5 cm 的片段选峰值**，尚未上传此最新版本；远端 v8 仍使用全局峰值。选 `d1c14...` 的全局峰值正好是高位倾倒，因此其既有有效结果不受影响。
8. 方块转角修复 154819：12/12 未通过，不用于收边。组合单块拾取和减速等试验大多失败，结果保留，不需要继续重复；优先使用独立搬运参考及真实成功动作银行。

## 工具和当前结果

- `table_xy_common.py`：路径、源码/工具散列、运行状态；`table_xy_layout.py`：显式单环境布局。静态桶在 `_bin_layout_xy` 构建时放置，pan/debris 在原生 `_place_scene_start` 后、Dump 原生 `_place_in_pan` 前设置；Loaded 碎屑保留原生局部放置。
- `retarget_table_xy.py`：当前本地最新修复。远端保留 v1（plain）、v2…v8 实际执行版本。FK/Jacobian、tracking compensation 及姿态/物体进度迁移。`inspect_table_xy_transport.py` 用 XY 运输确认是否独立，自动跳过多物体共同运输模板。
- `check_table_xy_long.py`：连续 Pick → 10 步手释放 → 50 步回 rest → 10 步保持 → Dump；无中途物体搬移、状态恢复。现有模板时间预算在原生 Long 1200 步内。
- `summarize_table_xy.py`：末帧 physical predicates 的成功摘要；Pick 要 n_in_pan=3、手已放开，Dump/Long 要 n_on_bin_floor=3、all_in_bin，且任务和末帧成功。
- `table_xy_supported_regions.py`、`fit_table_xy_regions.py`：来自 Package 纯几何算法的独立函数；仅四角均有真实成功证据的网格单元可用于拟合，最多八边，比较凸多边形与正交凹形，矩形内缩 0.5 cm。要求整个输入报告 completed，repair 的请求布局、task/robot/physics source 相同；retarget max pose error <=5 mm。
- `build_table_xy_action_bank.py`：按同布局实际通过记录拷贝 NPZ/trace、保留来源 SHA256，可混合不同源示范。不删除原失败；未解决点保留未解决状态。
- `validate_table_xy_evidence.py`：独立验证正式 plan 与报告请求/实际初态、固定四元数、原生 robot qpos、Dump 原生 pan-local 载荷以及末帧物理成功。尚未对正式计划执行（正式计划还未生成完整冻结）。
- `plot_table_xy_regions.py`：阶段性科学图，明确候选/未解决；还未生成最新五对象图。
- 本地源码包实际是 Windows checkout CRLF，Git blob 是 LF；已验证去除 CRLF 差异后相同。运行字节在 SOURCE_MANIFEST 和回执中有散列。最终交付不要错误宣称 raw byte 与 Git LF 相同，需要保留源码包或规范化身份说明。

原粗计划 `coarse-plans/`（local: outputs/table_xy_session/coarse-plans）有 pan25、bin30、debris1=15、debris2=15、debris3=16；pan/bin 两个 Short 都测，总 156 条。

## 下一步（用户恢复后再执行）

1. 解压本地暂停 JSON，或直接从持久远端读取最新完成回执。尤其读取 154830（三条参考对 pan_x_+3 的逐点 Long 修复）最终状态，不假定结果。
2. 在远端重新运行 fitter，纳入完整的同点位修复。示例输入：

```bash
python tools/variation/fit_table_xy_regions.py --root . --plans coarse-plans \
  --repair pick-repair-results-154715 \
  --repair separate-pick-results-154764 \
  --repair separate-debris_1-results-154800 \
  --repair separate-debris_3-results-154801 \
  --repair robust-dump-pan-results-154805 \
  --repair robust-dump-bin-results-154806 \
  --output supported-candidate-v2
```

3. 原 `supported-candidate-v1` 只含早期稀疏修复，bin/d1/d3 无域，**不是最终结果**。新完整修复应能给五对象候选；如果仍为空，先看 required_point/支持网格与动作失败，不能强行凸包填洞。
4. 对候选边界约 3 cm、内部约 5 cm、矩形角点生成并执行正式 Short；用动作银行或同点位参考修复保留证据；连续 Long 复核代表点。初始碎屑空间分区保持分离。
5. 完成多对象独立组合的有限 joint 测试，尤其非原生散布、簸箕极值/长距离搬运。还未做这些，不能把单对象域发布为可独立随机采样的任务保证。
6. 生成最终米制 JSON、图、逐点 CSV、原始/修复来源散列、明确有限覆盖及遥操待验证。用户尚未要求 Table 的 commit/push/PR，不自动向 Package PR #55 加任何内容。
