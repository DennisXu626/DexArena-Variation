# Furniture Assembly · 最终位置范围

已完成人工审核。

本轮核对固定单环境的原生种子、关节与物体碰撞轮廓，40 份 CPU 状态与独立重采结果一致。Long 沿用原生单环境限制。短任务仍按两个环境分别复位。 [交叉核对与实测](final/current/audit/README.md#本轮交叉核对) · [前后反例](final/current/audit/association_controls.json)

[三维姿态及支撑](final/current/audit/README.md#三维姿态及支撑) · [CPU 支撑读数](final/current/audit/support.json) · [新旧反例](final/current/audit/spatial_controls.json)

[逐物体图与验证方法](final/current/audit/README.md) · [复算结果](final/current/audit/summary.json) · [偏航及关节读数](final/current/audit/angles.json)

[当前验证及高清实景](final/current/README.md) · [双端逐点读数](final/current/audit/points.csv) · [复位回执](final/current/pairs.json) · [展示页](rectangular/index.html)

[桌面坐标图与操作步骤](final/README.md) · [运行参数](../../../../tools/variation/position_profiles/furniture_rectangles.json) · [操作点表](operator_points.csv)

| 物体 | X（mm） | Y（mm） | 尺寸（mm） |
|---|---:|---:|---:|
| 板架 | [-196, 95] | [265, 670] | 291 × 405 |
| 散轨 | [-274, 27] | [-701, -298] | 301 × 403 |

板架和散轨的相对偏航范围均为 −30° 至 +30°。XY 为物体根的世界坐标。两者初始投影与整块铺板区至少相隔 20 mm。

[范围图与当前主相机首帧](rectangular/index.html) · [复核与恢复](RESUME.md)

`rectangular` 在铺板、插轨、拧紧和 Long 复位时启用位置变化。直接使用原生任务 ID 仍进入原生任务。

## 预览与复位

在仓库根目录、已配置任务与资产的 Python 环境中运行。用空格切换布局。加入 `--headless` 可仅获取复位读数。

```bash
python -m tools.variation.position_profiles furniture rectangular Long --seed 717
python -m tools.variation.position_profiles furniture rectangular Long --headless --seed 717 --case rack-far-lean
python -m tools.variation.position_profiles furniture rectangular Long --headless --seed 717 --point '{"rack_xy_m":[0,0.49],"rack_yaw_deg":15,"rail_xy_m":[-0.13,-0.354],"rail_yaw_deg":-15,"panel_slot_along_m":0,"panel_slot_cross_m":0,"panel_slot_lean_deg":0}'
```

位置用世界坐标米，偏航用度。可将 `rack_xy_m`、`rail_xy_m` 分别替换为 `rack_uv`、`rail_uv`，范围为 [0,1]。缺省参数按种子采样。每次查看 `info["profile_layout"]["0"]` 的 `request`、`layout` 与 `poses_xyz_wxyz`。复现旧范围的布局请使用[对应版本](RESUME.md)和记录中的世界坐标。

- 铺板和双臂任务可设槽内沿板偏移 ±12 mm、横向偏移 ±1 mm 和倾斜 ±1.5°。横向偏移和倾斜还须满足原生槽壁约束。
- 插轨可独立设置 `panel_xy_m` 和 `panel_yaw_deg`。平板全部投影必须留在原生铺板区。拧紧时轨已入座，不能另外指定散轨。
- 同设备、单场景的真实交接可在原生成功后调用 `lay.unwrapped.transfer_to(insert)`、`insert.unwrapped.transfer_to(fasten)`，接收端先完成同布局复位，交接后不再复位。独立入口用于检查起姿。

## 短任务遥操

在已安装 MANUS 操作端和 VR 镜像的 SoftHandGrasping 环境中，把环境变量 `teleop_root` 指向该项目根目录。以下两条命令分别在镜像端和操作端运行。两端使用同一阶段和用例。插轨改用 `InsertRail --case stage-rail`，拧紧改用 `FastenScrew --case stage-screw`。省略 `--case` 后可逐次随机复位。

```bash
python -m tools.variation.position_profiles.operator furniture rectangular LayFlatPanel --case stage-panel --teleop-root "$teleop_root" --mirror -- --wrist-pose-source controller --listen-port 31878 --ctrl-port 31876
python -m tools.variation.position_profiles.operator furniture rectangular LayFlatPanel --case stage-panel --teleop-root "$teleop_root" -- --sharpa-source sdk --sharpa-sdk-address tcp://127.0.0.1:6668 --wrist-control --wrist-pose-source controller --wrist-port 31876 --vr-project --vr-project-port 31878 --vr-project-qpos --reset-on-place
```

F1 用左手取板，F2 用右手提轨，F3 观察铺板时等待轨的位置。
