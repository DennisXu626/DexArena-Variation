# VR 验证与数据回传

候选范围已由用户确认，仍待遥操验证。输入点位见 VR_POINTS.csv，机器可读范围见 VR_RECTANGLES.json。图上橙色范围不代表任务已成功或可任意联合。

先做 N0 原生参考对照，再测苹果负 Y 递进点、盒/盘四角；边中点与中心补查，最后考虑 J1–J3 联合压力点。失败先保持布局尝试其他接近动作。每个任务、每次尝试分开记录，不把一次失败视为物理不可达。

## 设置与核对

- CSV 单位为 cm；JSON 为 m。盒、盘是绝对世界坐标，苹果是盒根局部坐标。初始 yaw 偏移固定 0，苹果世界 XY = 盒 XY + 苹果局部 XY。
- 已包含原生整体布局偏移，不再叠加 MOBILE_LAYOUT_OFFSET_XY。保留原生高度、尺寸、机器人、物理和成功条件。
- 现有 v1 布局校验器不会放行 v1 外的点。遥操机器需通过显式初始化设置候选点，并读取实际物体位姿核对；只改界面显示值或忽略越界错误不算成功设置。
- OpenPackage 使用原生闭盒场景；ExtractApple 使用原生开盒前序状态；Long 从闭盒开始真实连续完成，不能用中间恢复代替接续。

## 每次尝试的记录

复制下面字段到文本即可，也可以用已有采集系统导出。一个 point_id 的不同任务和多次尝试分别记录。

```text
point_id: （CSV 中的完整 ID，例如 apple_negative_y_2.0）
task: （完整环境 ID）
attempt: 1
git_commit:
robot_uid:
sim_backend:
seed: （若有）
requested_box_xy_cm:
requested_plate_xy_cm:
requested_apple_local_xy_cm:
actual_initial_box_pose: （注明坐标系、单位和四元数顺序）
actual_initial_plate_pose:
actual_initial_apple_pose:
native_success: true / false
operator_outcome: success / failed / blocked
failure_phase: none / approach / grasp / open / extract / transfer / release / settling
observation: （接近方向、哪只手、碰到什么、是否可换动作解决）
recording_path:
```

优先回传采集系统的动作、实际状态、原生任务判据和录像；至少保留上述记录与截图/录像。单独标注未执行、初态设置失败和任务动作失败。若 N0 就无法完成，先排查环境版本和初始化，不直接收缩候选矩形。

回传后先对齐源码/资产/后端及实际初态，区分动作问题与几何限制，再按点汇总。未经实测的点继续标为 not_tested，不用邻点或一次联合成功代替整片区域的结论。
