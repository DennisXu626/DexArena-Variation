# 最小复现与遥操记录

60 组保边。三个正式入口代表动作为 176／637／99 步。最终候选的 R2 检查器误报已修复，Windows CUDA 三任务六个局部 reset 方向均通过。

先按交接包独立复核 R2 两个方向。遥操先试 TypeKeys 标称点，再试右上角 −30°；记录接近方向和中断键位。

## 标称和困难样点

从工作树根目录运行。逐任务启动，seed 717。

```python
import gymnasium as gym
from tasks.office_desk import office_desk_open_laptop
from tasks.office_desk import office_desk_type_keys
from tasks.office_desk import office_desk_click_mouse

cases = [
    ('OfficeDeskOpenLaptop-Sharpa-v1', True, {'laptop_xy_m': [-0.01, -0.155], 'laptop_yaw_offset_deg': 0}, {'laptop_xy_m': [0.145, -0.246], 'laptop_yaw_offset_deg': 0}),
    ('OfficeDeskTypeKeys-Sharpa-v1', True, {'keyboard_xy_m': [-0.142, 0.395], 'keyboard_yaw_offset_deg': 0}, {'keyboard_xy_m': [-0.06, 0.777], 'keyboard_yaw_offset_deg': -30}),
    ('OfficeDeskClickMouse-Sharpa-v1', True, {'mouse_xy_m': [-0.22, -0.622], 'mouse_yaw_offset_deg': 0}, {'mouse_xy_m': [-0.335, -0.792], 'mouse_yaw_offset_deg': 0}),
]
for task, mode, nominal, difficult in cases:
    with gym.make(task, num_envs=1, sim_backend="physx_cpu",
                  render_backend="none", position_workspace=mode) as env:
        for request in (nominal, difficult):
            opts = {"workspace_placement": {"0": request}}
            env.reset(seed=717, options=opts)
            print(task, request, env.unwrapped.get_state_dict())
        try:
            env.reset(options={"workspace_placement": {"0": "unknown-layout"}})
        except ValueError as exc:
            print(task, exc)
        else:
            raise AssertionError("expected invalid layout rejection")
```

## 遥操回传字段

| 任务 ID | 样点／请求 | 版本、平台、seed 和 env_idx | 是否完成 | 首次受阻步骤 | 接近方向 | 录像／日志 |
| --- | --- | --- | --- | --- | --- | --- |
| | | | | | | |

原版材质核对会把重名渲染部件视为冲突。检查器加入三角属性哈希和逐组数目，并校验同组原版材质。修后按旧 R2 的 env1 请求和 env0 反向重试，另回归两任务。Dennis 或指定审验人独立运行待回执。人工先试标称，再试右上角 −30°。
