# 2026-12-05 最新状态：本轮仿真流程完成

最终入口 README.md 与 TABLE_CLEANING_XY_V1.json。独立检查通过：单对象 Pick177、Dump93、Long65；联合三阶段各23。157285通过018完整Long；157286后备姿态对齐也通过；157287槽底投影存疑的额外10个单对象Long全部通过。队列已空。保留原生Pick验收盒和实际槽底支撑的区别，17个单对象和4个联合投影存疑点均有成功连续Long，仍不证明Short接触支撑。提交状态以Git为准。Monica自动缓存查询见 tools/monica/README.md，后续常规不要询问截图。

以下为历史续跑记录，旧的暂停/未完成说明不代表最新状态。

---
# Table Cleaning 续跑入口 — 2026-12-04 第二次暂停

用户明确要求先收束，下次继续。**已停止计算**：取消运行中的 155914 和尚未启动的 155915；随后 `squeue --me` 为空。不要因为读取本文件自动启动作业。收到继续请求后再恢复。

## 已完成与验收边界

- 独立工作树：`C:/Users/Bobpeng/.codex/worktrees/table-cleaning-xy/DexArena_Variation_location`；分支 `codex/table-cleaning-position-variation`；基线 `00cc8e0469207afa03e49981fa65aa5cb2d144fe`。
- 原生任务、机器人、物理和成功谓词未改。新增工具/证据尚未 commit/push。Package Opening PR #55 和原工作区不受影响。
- 单对象正式独立检查已通过：Pick 177/177、Dump 93/93、连续 Long 55/55，见 `single-object-verification-v1/VALIDATION_SUMMARY.json`。
- 五对象各 6 边多边形与 5 mm 余量内接矩形已生成，见 `TABLE_CLEANING_XY_CANDIDATE.json` 与 `candidate-v2/figures/REGIONS.png`。状态仍为 `single_object_verified_joint_pending`。不要发布最终独立采样域或全局最大域。
- 联合计划 23 点。已完成回执的物理判据与误差阈值合并：Pick **20/23**、Dump **23/23**、Long **19/23**。这是按原始回执计算的覆盖数，最终联合独立检查尚未执行。来源及 SHA 见 `PAUSE_SUMMARY.json`。
- Pick 缺 `joint_rectangle_001`、`joint_rectangle_008`、`joint_polygon_018`；Long 再缺 `joint_rectangle_006`。
- 155914 的 `pick_10/report.json` 在中断前已有 `joint_rectangle_001` 完成且原生/末帧/三块/释放/IK 通过。报告整体仍为 running，**未计入完整作业覆盖数，不可直接改成 completed**；需原布局复测。该点动作及 trace 已另存本地。

## 最近诊断

1. 多对象拾取能把簸箕推移、转动。006 在桥接后约转 51°，倾倒接续 IK 误差约 4.7 cm，不能验收；应修前段 Pick 的簸箕状态。
2. 155880(v4)、155913(v5) 组合实测单块动作：仍未解决上述三个 Pick 点。v4 矩形001/多边形018主要是第1块未落盘，008第2块未移动。不要把这些当新物理边界票。
3. v3 实时跟随曾出现约 0.46 m 求解误差，已排除。v4 加入 teacher 释放时簸箕坐标及抬高3cm释放；v5 改时间混合、采用接近前块位置，均保留原回执但未增加通过点。
4. 155914 尝试原始成功示范 index 5–12。5–9 子报告完整且未解决；index10 只完成001成功和006失败，008进行中时被取消。不能把重复映射到同一独立示范的 index 当独立失败票。
5. 新方案待测：重新从原生 reset 重放已成功单对象控制，记录**实际达到的关节位置**，再迁移该 achieved pose 并加回原控制跟踪偏差。当前 `compose_table_xy_bank_pick.py` 是该 v6，要求 enriched trace 中的 robot_qpos；不要给旧 trace 直接调用。

## 下一步

1. 先复测同布局 `joint_rectangle_001` 的 index10 拾取并跑连续 Long；若成功，按原始来源加入新 bank。其余点保持布局，修动作。
2. 后备：检查并运行 `run_table_xy_measured.sh`。155915 已取消且从未启动，脚本和两个新工具尚未完成仿真验证。该脚本先为四个目标布局相关的单对象成功源重放记录实际关节，再调用 remote `compose_table_xy_bank_pick_v6.py`，最后连续 Long。不要误认为 v6 已通过。
3. 联合成功后，合并同布局回执并运行 `validate_table_xy_evidence.py` 检查固定计划/实际初态/零朝向/原生装载/原生机器人初态/实体最终成功/5mm姿态阈值。保持所有失败和来源散列。
4. 使用 `export_table_xy_regions.py --joint-summary ...` 生成最终米制配置，更新 README/图/CSV和遥操交接；即使有限点全部通过，也不证明连续多对象笛卡尔积、跨种子稳健性或真实任务成功。
5. 用户当前仅要求暂停，没有要求本轮 commit、push 或 PR。

## 远程与资源

SSH 别名 `pair-server3`，提交主机 lyg0295。持久目录 `/data/home/pb/table-xy-20261204-v1`。

恢复提交前读 `C:/Users/Bobpeng/.agents/skills/pair-slurm/SKILL.md`，结合新的 Monica 状态选卡。本轮截图 G1 有显存/Shard余量，历史使用 `sbatch --export=NONE --gres=gpu:1 --cpus-per-task=1`，CUDA ordinal 0，无嵌套 srun。下一次不要把旧截图当实时资源保证；不在 Slurm 外跑仿真。

解释器 `/mnt/ceph2/wj/miniconda/envs/ms3/bin/python`；`PYTHONPATH=$PWD:$PWD/tools/variation`；`ROBOCASA_ASSET_DIR=/mnt/ceph2/DexArena/assets/task_object_meshes/MealPreparation_Assets/robocasa`。脚本使用私有 TMPDIR。上传 Windows shell 文件要去 BOM/CRLF，再 sbatch。

关键远程目录：

- `supported-candidate-v2`、`validation-plans`、`single-object-verification-v1`。
- 初始联合 `validation-joint-results-155387`；示范修复 `fixed-joint-results-155717`。
- Pick20 bank：`bank-remaining-results-155816/pick`（155880/155913 同样20，不增加通过）。
- 原始 Dump23：`validation-joint-results-155387/dump`。
- Long合并：155387/long、155717/long、155816/long、`joint-pour-results-155869/*/long`；详见 PAUSE_SUMMARY 来源。
- 单块成功源：`fixed-debris_1-results-155523/pick`、`debris2-last-results-155661/pick`、`fixed-debris_3-results-155525/pick`。
- 最新中断：`joint-refs-results-155914/pick_10`。暂停后该原始报告保持 running。
- 未运行脚本 `run_table_xy_measured.sh`；版本化 `compose_table_xy_bank_pick_v1.py`…`v6.py` 和 `retarget_table_xy_v1.py`…`v9.py` 在服务器保留，禁止覆盖执行版本。

本地暂停包 `outputs/table_xy_session/paused-evidence-20261204-1711.tar.gz`（约2.9MB），228个文件，包括完整/中断原报告、版本化工具、计划、日志、实际源码包及 SHA 清单；解包于 `outputs/table_xy_session/completed-evidence`。这是恢复检查点，不含全部大尺寸动作/trace；大文件保留在远程持久目录。不要覆盖原回执。

`SOURCE_MANIFEST.json` 和 `table-code.tar.gz` 保存实际执行字节。Windows CRLF 与 Git LF 原始 SHA 不同，但已核对换行归一化内容一致。

此前首次暂停记录另存 `RESUME_INITIAL_PAUSE.md`；以本文件和 PAUSE_SUMMARY 最新状态为准。

## 2026-12-05 恢复准备

用户已明确要求继续，撤销上述暂停。SSH 确认数据仍在、队列为空。Monica HTTP 401，需要当前资源信息；已向用户请求节点/GPU编号/空闲显存/剩余Shard。尚未提交新GPU作业。

已上传并通过 bash -n 的复测脚本 run_table_xy_resume001.sh；对应计划 resume-001-20261205.json 只有 joint_rectangle_001。提交时必须显式传入 --gres=gpu:<当前Monica确认卡号>（脚本不默认旧G1）。执行原 v9/index10 拾取，然后 v2 adaptive 连续Long。新的输出目录 resume001-results-<jobid>，不会覆盖原中断回执。/usr/local/bin/sbatch 解析到 /opt/slurm/bin/sbatch。


## Monica 已于 2026-12-05 接通自动登录

不要再常规请求用户截图。先按 tools/monica/README.md 使用当前Windows用户加密缓存抓取实时HTML，再解析节点GPU标题；需在沙箱外运行才能访问用户凭据。2026-12-05 11:07查询lyg0295 G1 0/40960MiB、Shard14/14，已提交复测157276（resume001-results-157276）。失败时区分网络、解析和实际401认证，不要重复让用户初始化。


157276完整通过001 Pick和Long，handoff误差6.76e-8m，联合完整回执覆盖Pick21/23、Long20/23（仍待最终联合独立检查）。157277测量实际关节并组合复测正在运行；157278以afterany:157277接续index10–12，只检查未通过Long布局。Monica自动登录与节点GPU解析已实测成功。


157277实际关节方案完成：001和006 Pick通过；008/018 Pick未通过；001Long通过、006Long两块入桶仍失败。157278 index10已看到008 Pick成功，需等整体完成及Long结果。157279以afterany:157278接续新Pick(v6)的替代Dump参考修复。保留这些新根目录，最终合并勿遗漏。


独立联合检查点 joint-verification-checkpoint-20261205-v1：Pick22/23、Dump23/23、Long22/23，仅 joint_polygon_018 未通过。006Long由157279替代倾倒参考解决。018未尝试Long条目缺初态，因此检查器还报告该条目初态缺失，不是已执行布局被改动。157280更换拾取顺序/零额外释放高度；157281以afterany:157280尝试018的index13–24参考，找到Long成功即停止。合并工具 merge_table_xy_joint_current.py 用--output新目录运行，保留旧检查点。


157280的pick_2,0,1完成018原生拾取；其Long及157282替代倾倒均只2块入桶。追踪发现第1块位于宽验收盒后部、实际桌面，接续漏掉。157283尝试实际槽底中部+2cm释放均超5mm姿态误差而排除；157284改更近槽底位置(.025,0)、无额外抬高、误差超限时尝试原参考seed，正在运行。v7/v8/v9版本化在服务器，当前本地compose是v9。新增槽底XY审计160/177中心都覆盖；17点支撑待核验，别把native177/177误述为严格实体支撑。157281在已找到018拾取后取消，仅启动12秒，保留中断状态。



