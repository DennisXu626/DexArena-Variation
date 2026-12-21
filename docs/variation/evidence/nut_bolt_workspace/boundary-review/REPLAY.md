# 最小复现与遥操记录

60 组保边。真实三段链 142／310／92 步。套母困难点公开起姿短动作未完成，同点螺母完整交接状态可复现第 685 步原生成功。

先复现三个任务的 reference，再试 boundary。记录套母接近手势、啮合、旋紧方向和释放。

## 标称和困难样点

从工作树根目录运行。逐任务启动，seed 717。

```python
import gymnasium as gym
from tasks.nut_bolt import nut_bolt_pick_bolt
from tasks.nut_bolt import nut_bolt_seat_nut
from tasks.nut_bolt import nut_bolt_turn_nut

cases = [
    ('NutBoltPickBolt-Sharpa-v1', 'shared_table', 'reference', 'boundary'),
    ('NutBoltSeatNut-Sharpa-v1', 'shared_table', 'reference', 'boundary'),
    ('NutBoltTurnNut-Sharpa-v1', 'shared_table', 'reference', 'boundary'),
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

对同点冻结动作分别置入归档螺母的平移、转角、速度、整姿和完整刚体状态。只有完整刚体状态成功，公开起姿保持静置、离桌面 1 mm 的原有初始化。请在合法困难点遥操记录抓起、对轴、释放和考核步骤。
