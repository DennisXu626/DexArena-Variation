# 最小复现与遥操记录

168 组保边。已验证 SDK 的 Linux CPU 西北角链在 415／573／1253 步复现。Windows 在同点的冻结吸液动作未完成。171 个历史排液原生正例中 139 个满足额外物理条件。

遥操以 Linux 样点为复现入口，试西北 105° 时回传取枪、压头、退手及试管留架状态。以第 64 步接触前后为 Windows 下轮入口。

## 标称和困难样点

从工作树根目录运行。逐任务启动，seed 717。

```python
import gymnasium as gym
from tasks.pipette_transfer import pipette_transfer_aspirate_liquid
from tasks.pipette_transfer import pipette_transfer_dispense_liquid

cases = [
    ('PipetteTransferAspirateLiquid-Sharpa-v1', 'shared_table', 'reference', 'rack_northwest'),
    ('PipetteTransferDispenseLiquid-Sharpa-v1', 'shared_table', 'reference', 'rack_northwest'),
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

Linux 与 Windows 采用同一输入逐指对照。第 64 步关节首次分歧前，两侧已出现枪尖与枪架的接触冲量差。首次记录到的食指近节与枪身接触为 Windows 第 65 步、Linux 第 66 步。一次放缓手指目标的对照未恢复 Windows 吸液。此证据支持运行范围差异，接触差的单一因果仍未验证。78 项历史回执缺逐项 SDK 身份，当前 SDK 连续动作结论采用另行实跑的 Linux 样点。
