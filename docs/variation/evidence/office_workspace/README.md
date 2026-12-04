# Office Desk 三物共桌位置范围

三个 Sharpa 短任务已完成原生移位检查、共桌物理粗筛和轨迹细筛。正式位置范围、主相机实录、边界票表及人工复核入口见[本轮工作展示](boundary-review/README.md)。

`position_workspace=True` 启用共桌场景。常规布局在对应设备的最终矩形内连续采样，偏航从 −30°、0°、+30° 中等概率选择。另有指定近邻坐标可定点复核 −15° 和 +15°。显式 XY 使用世界坐标，单位为米，偏航相对本型号原朝向绕 +Z 旋转。具名预设支持 `reference`、`near`、`far`、`left`、`right`，均为常规布局的 0° 位姿。两件邻物由运行时按实测布局放置。[运行参数](../../../../tasks/office_desk/shared_desk_bounds.json)

```python
import gymnasium as gym
import tasks

with gym.make("OfficeDeskTypeKeys-Sharpa-v1", position_workspace=True,
              obs_mode="state", control_mode="pd_joint_pos") as env:
    env.reset(seed=717)
    env.reset(options={"workspace_placement":{"0":{
        "keyboard_xy_m":[-0.060, 0.777], "keyboard_yaw_offset_deg":0}}})
```

普通原生初始化和已有的 `position_layout` 请求仍有独立入口。人工复核本轮范围使用上面的 `workspace_placement`。此前位置、外观联合 reset 与未选槽读回可追溯至[原始受测版本](https://github.com/DennisXu626/DexArena-Variation/tree/449eb497f4d4f8710e4310e522b89967e64c57ec/docs/variation/evidence/office_workspace)。
