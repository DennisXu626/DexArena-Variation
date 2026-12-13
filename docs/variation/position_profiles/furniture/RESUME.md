# 家具位置变化交接

> 归档说明对应首次阶段提交。当前 CPU／CUDA、双向隔离和人工审核入口见[2026-12-13 review](final/README.md).

## 已交付的阶段入口

受测代码为本地提交 `41940a4f9d0f3dfe63d0c3f9c5063e4a730500b6`。目标分支基准为 `00cc8e0469207afa03e49981fa65aa5cb2d144fe`。精简交付时以[读回文件](rectangular/stage/physx_cpu.json)中的源文件 LF 哈希核对受测内容。归档、图表和操作表更新没有改变受测入口。

| 检查 | 输入与结论 | 证据 |
|---|---|---|
| 初始范围 | 粗筛覆盖两种钉头、带板架、空板架和整块原生铺板区。粗筛最远角可达余量不足 0.005 mm。阶段版在两处远 Y 边各预留 20 mm，供遥操复核。未把该估计登记为逐边批准 | [证书](rectangular/reserved-zone-certificate.json) · [八边外扩](rectangular/reserved-zone-outward.json) · [原审批](rectangular/fine/short-edges/approved.json) |
| 单场景复位 | Windows，SAPIEN 3.0.3，PyTorch 2.6.0+cu124，PhysX CPU。四阶段各核默认、种子 717 的连续随机与重播、米和度、UV、拒绝后的固定请求。22 个负例均被拒绝。未发动作 | [实测值](rectangular/stage/physx_cpu.json) |
| 场景首帧 | 四个既有双臂 CPU 初态，按相同世界坐标请求复位。相机原图和物体姿态均已核对。每张图同目录有 `step-0000.json` 和 `trial.json` | [原图索引与哈希](rectangular/stage/stills.json) |
| 待复验 | GPU、新版双环境隔离、原生全轨迹与硬件操作待团队另行安排。优先看远角腕部限位、指尖触桌、提轨后滚转、铺板带动等待轨和实际交接 | [操作说明](README.md) |

## 本地复核

```bash
python -m tools.variation.position_profiles.furniture_stage_check --backend physx_cpu --output out/furniture-stage.json
python -m unittest discover -s tests -p test_furniture_stage.py
python -m tools.variation.position_profiles.furniture_stage_page
```

## 恢复完整验收工作

1. 由家具负责人从本地保留的完整实验分支 `codex/rectangular-pr42` 接续。保留原始回执和未完成批次。精简 PR 只含阶段入口、首帧和复位证据。
2. 核对 [原批准历史](rectangular/fine/short-edges/approved.json) 和原始登记表。两处临时 Y 余量独立定义在 `furniture_candidate.operator_rectangles`。恢复历史测试前在独立工作树使用对应受测版本的范围。旧坐标和旧计数不可自动迁入阶段矩形。
3. 在目标版锁定输入、策略和预算。优先复核原始手物接触与交接。双端分别按同组端点、中点复测。前驱未交接时保留下游未执行状态。阶段范围冻结后再验证四例双臂长任务和主相机覆盖。当前没有最终通过结论。
