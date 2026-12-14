# Juice Preparation VR 点位工作区

本工作区从 Juice Preparation 位置候选 PR 60 开始，供固定布局的镜像、遥操和初态回读使用。PR 60 的 42 个候选布局保存在 [`../juice_vr_rectangle_v2/VR_POINTS.csv`](../juice_vr_rectangle_v2/VR_POINTS.csv)，作为点位基线。真人遥操结果需单独记录。

## CSV 点位

编辑 [`TUNING_POINTS.csv`](TUNING_POINTS.csv) 来修改候选点或增加点位。每一行通过 `base_point_id` 继承已有布局，留空的坐标沿用基点。用相同 `id` 和相同 `base_point_id` 可覆盖源计划中的一个布局。添加新角点时使用新 `id`，并在 `tasks` 中写适用任务名，任务名以竖线分隔。

四组坐标单位是厘米。冰箱、搅拌机和独立盖子使用 world XY，苹果使用冰箱根节点局部 XY。高度与物体朝向保持原生值。`extra_yaw_deg` 目前只接受 0。

在 `TUNING_POINTS.csv` 添加新行即可修改或增加点位。新行的数据列按文件表头顺序填写，`base_point_id` 指向一个已有布局。例如，下面一行从 `fridge_corner_1` 派生冰箱的额外角点：

```csv
fridge_corner_extra,fridge_corner_1,open_fridge,-4,25,,,,,,0,额外冰箱角点,not_tested
```

下面的命令会验证表格、显示可用点位，并展开选定点的米制请求：

```bash
tools/variation/juice_vr_pb/run.sh list --task open_fridge
tools/variation/juice_vr_pb/run.sh show --task open_fridge --point fridge_corner_1
```

`list --write-csv PATH` 会把源计划和 `TUNING_POINTS.csv` 合并后写成完整 CSV，可用于另存本轮点位快照：

```bash
tools/variation/juice_vr_pb/run.sh list --write-csv outputs/juice_vr_trials/POINTS_REVIEW.csv
```

## 运行

复制本机配置样例并填写已经验证过的仿真 Python 路径：

```bash
mkdir -p .local/teleop
cp examples/variation/juice_preparation/workstation.env.example .local/teleop/workstation.env
```

运行器读取 `/home/pair/SoftHandGrasping/task/assets/task_object_meshes/juice` 中的现有资产，并在工作区 `.local/juice_vr_runtime` 创建独立可写副本。可通过 `JUICE_COLLECTION` 指定另一个含 `task/assets/task_object_meshes/juice` 的采集仓库。

```bash
tools/variation/juice_vr_pb/run.sh check --task open_fridge --point N0
tools/variation/juice_vr_pb/run.sh mirror --task open_fridge --point N0
tools/variation/juice_vr_pb/run.sh teleop --task open_fridge --point N0 --record
```

支持的任务名为 `open_fridge`、`apple_to_blender`、`close_fridge`、`place_lid`、`press_button` 和 `long`。开门和关门使用左手单臂入口，苹果、盖子和按钮使用右手单臂入口，Long 使用双臂入口。镜像和遥操按同一任务、点位和端口配对。

每次运行保存到 `outputs/juice_vr_trials/<task>/<point_id>/`，包含米制 `request.json` 和 `reset_*.json` 初态回读。遥操结果按 [`ATTEMPTS_TEMPLATE.csv`](ATTEMPTS_TEMPLATE.csv) 记录，失败与中断也保留。批量初态回读可用 `tools/variation/juice_vr_pb/run.sh check --all`。

该运行器仅固定位置并回读初态。几何候选与初态检查都不代表机器人可达或任务成功。最终范围需按真实遥操结果记录和调整。
