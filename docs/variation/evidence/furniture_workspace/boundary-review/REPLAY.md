# 最小复现与遥操记录

282 组保边。铺板第 323 步。十字槽在测得初态第 537 步成功，翼钉从独立 reference 第 194 步成功。两个公开插轨预设均完成真实初态和隔离验证，动作复演在抓持环节受阻。

铺板先试 reference 和 boundary。十字槽复演抬高进给的冻结动作，记录槽口、到挡、释放和静稳。紧钉试独立原生翼钉 reference，回传到角度门槛的结果。

## 标称和困难样点

从工作树根目录运行。逐任务启动，seed 717。

```python
import gymnasium as gym
from tasks.furniture_assembly import furniture_assembly_lay_flat_panel
from tasks.furniture_assembly import furniture_assembly_insert_rail
from tasks.furniture_assembly import furniture_assembly_fasten_screw

cases = [
    ('FurnitureAssemblyLayFlatPanel-Sharpa-v1', 'shared_table', 'reference', 'boundary'),
    ('FurnitureAssemblyInsertRail-Sharpa-v1', True, 'reference', 'far'),
    ('FurnitureAssemblyFastenScrew-Sharpa-v1', True, 'reference', 'far'),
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

从正式 reference 和 far 分别复验十字槽。两种抓持后立即提升的改轨首次抓持在第 46／45 步，均未达到任务抬起门槛。归档测得板轨初态仍可复现静稳入槽，紧钉独立采用翼钉实体。遥操记录首次失持及从哪侧进入。
