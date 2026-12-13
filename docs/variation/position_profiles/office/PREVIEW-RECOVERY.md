# Office Desk 恢复说明

> 归档说明对应首次阶段提交。当前 CPU／CUDA、双向隔离和人工审核入口见[2026-12-13 review](final/README.md).

## 版本与证据范围

PR #43 以 main `00cc8e0469207afa03e49981fa65aa5cb2d144fe` 为基线，原 PR 头为 `f9600757056320c1709cf8728107c96c1fc0aaef`。以下提交号用于检索本地完整实验分支 `codex/rectangular-pr43`。发布分支只需携带运行源码、重置回执和原帧。重排提交后，可用[核验摘要](../../evidence/office_workspace/boundary-review/preview/review.json)比对输入字节。

| 本次结论 | 实际版本与条件 | 结果 | 原件 |
|---|---|---|---|
| 原生与注册入口 | `a3cd615e35ae0c6fb18e8381927f461540005e13`，Windows，PhysX CPU，单环境，种子 31217 | 两入口各四任务均通过，最大 XY 误差 2.80 × 10⁻⁸ m，四元数误差不超过 1.19 × 10⁻⁷。每路拒绝三个非法请求 | [原始 JSON 压缩包](../../evidence/office_workspace/boundary-review/preview/entry-cpu.zip) |
| 共用场景主机位 | `0c9f11df5cdf22631e6f2d72ee0b02e09d492eee`，Long，PhysX CPU 和 SAPIEN CPU，单环境 | 中点、随机和角点的三份 1024 × 1024 第零步原帧与物理根姿态相符 | [逐图索引](../../evidence/office_workspace/boundary-review/preview/resets.json)及同目录 PNG、相机 JSON |

[命令及输入格式](README.md)对应原任务资产，未变更物体碰撞体、关节、指定手、成功条件或外观选项。实测环境为 ManiSkill 3.0.0b22、SAPIEN 3.0.3、Torch 2.6.0+cu124。本轮无新调度作业。两批之后的变化为归档、检查器、测试和展示文档。检查器可重算两路回执，使用 `--write` 可从原生几何与历史任务标定重绘包络示意图。后续正式验收由 Office Desk 维护者和四家族协调人共同复核。

## 两套范围

1. 当前[运行配置](../../../../tools/variation/position_profiles/office_rectangles.json)仅用于遥操。按 5 mm 粒度选取朝向最不利时不再明显违反刚体必要条件的范围。键盘参考 A 键及指腹联合约束，鼠标参考指心入区与左键接触，笔记本参考开至 90° 时的边缘支撑。开盖惯性仍可能改变实际结果。旧粗筛的三维净距及初始占位检查适用于其子集。既有初态检查覆盖固定原生根、实测关节初值和三件设备碰撞体，未发现初始穿透，未外推到任意外加噪声。
2. 最后一次物理候选为 `mt05`，完整分支 `16fff08b` 中的 `docs/variation/position_profiles/office/rectangular/ordered/` 保存其历史。键盘 Y 上界 750、笔记本 X 上界 204、鼠标 X 上界 −20 mm。[批准记录](../../../../tools/variation/position_profiles/office_approved.json)对应 2、3、5 次。每端 168 条各有 146 通过、22 失败、0 未决，共有 55/84 组通过。全部数字只描述该历史候选，遥操估计没有继承这些票。

## 恢复物理复核

- 从本地完整分支历史提交打开独立工作树，按原 `candidates/mt05/office_rectangles.json` 和原批准链还原物理候选。先核对下表三个文件的 SHA-256，再检查 `active/recovery/job-map.json`、`active/candidate-controls.json` 和每份原件。保留阶段运行配置和现有批准记录各自的身份。
- 查阅 `diagnostics/mt05-five-locations.json`、`diagnostics/mt05-initial-geometry.json` 及其同名压缩包、`reach/mt05-rigid.json`。优先核实负偏航下 A 键、鼠标和远端开盖的首个失效事件。历史未决的桌面监测与已派回执单列。按复核时有效规则先核实全部已到原件，再确定缺项。鼠标 X 上界的下一次调整将触发第六次加强审核。
- 本次只完成布局与重置。阶段估计仍需独立的双端短任务、局部重置和连续双臂验证。外观联合、动作成功、长任务视频和远程结果均未用本次位置重新验收。

| 历史文件，相对 ordered | SHA-256 |
|---|---|
| `active/fine-conditions.json` | `6b743c7d0b5b4d6d1d8e6c05ef433f9ae161478bb1354ecd5da415e951980407` |
| `active/coverage-observed.json` | `6e2ece711c35a8013a4468644c58a53ca32b692f44bb4bd94f8a95f5a494e0bc` |
| `active/current-review.json` | `1137865652f3e8b9b1ce385d48acbccbbe0f6bc8d52469f9c70e0e4e616224a7` |
