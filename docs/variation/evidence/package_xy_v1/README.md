# Package Opening XY v1：仿真范围与复现

2026-12-03 完成本轮有限点仿真验证，状态为 `simulation_verified_pending_teleoperation`。交付包含保守简单多边形、留 5 mm 余量的内接轴对齐矩形、逐点结果及初始化接口。范围是在已探索网格内拟合的候选域，不是全局物理最大域，也不证明连续域每个位置或所有组合均成功。

机器可读入口：[PACKAGE_OPENING_XY_V1.json](PACKAGE_OPENING_XY_V1.json)，单位 **m**。下表使用 **cm**。盒和盘为世界坐标，苹果为盒根局部坐标；苹果世界 XY = 盒世界 XY + 苹果局部 XY。yaw 偏移为 0，高度沿用原任务。

| 对象 | 多边形 | 面积 cm² | 内接矩形 X / cm | 内接矩形 Y / cm | 矩形面积 cm² |
|---|---|---:|---|---|---:|
| 盒 | 8 边正交凹多边形 | 105 | [-26.5, -21.5] | [-21.5, -12.5] | 45 |
| 盘 | 5 边凸多边形 | 445.5 | [-28.5, -11.20710678] | [23.5, 40.5] | 293.9792 |
| 苹果局部 | 4 边矩形 | 18 | [-2.5, 2.5] | [0.5, 2.5] | 10 |

顶点依序连接并闭合；不能将盒域换成包围矩形或凸包：

- 盒：`(-27,-27), (-24,-27), (-24,-22), (-21,-22), (-21,-17), (-15,-17), (-15,-12), (-27,-12)`。
- 盘：`(-29,23), (-2,23), (-2,32), (-11,41), (-29,41)`。
- 苹果局部：`(-3,0), (3,0), (3,3), (-3,3)`。

原生盒参考为 `(-17.5,-14)` cm，盘为 `(-17.5,32)` cm，已包含原任务整体偏移。盒原生点在多边形内，但不在本次内接矩形内，这是对凹形域求矩形的结果。苹果原生点在外层下边，内缩矩形不包含它。

![区域与正式有限点覆盖](figures/REGIONS.png)

## 覆盖与判据

| 正式计划 | OpenPackage | ExtractApple | 连续 Long |
|---|---:|---:|---:|
| 各对象边界、内部及矩形检查 | 32/32 | 99/99 | 35/35 |
| 联合布局与最不利方向组合 | 11/11 | 28/28 | 28/28 |

表中是计划条目数，不宣称全部是互不重复的布局。Long 从原生闭盒初态连续完成开盒、双臂退让和取放。边界计划选择代表点跑 Long；联合计划 28 个布局全部跑 Long。联合计划包含 16 组盒/盘矩形角点组合并搭配苹果角点，另有中心、原生、多边形极值和长距离搬运组合，不是三对象连续笛卡尔积的穷举。

正式测试为 `physx_cpu`、`num_envs=1`、`robot_init_qpos_noise=0`，每点重建场景，从 native reset 开始，无中途状态恢复或物体搬移。Open/Long 为 `panda_dual_sharpa_hand_angled_mobile_base`，Extract 为 `panda_sharpa_hand_right_angled_mobile_base`。软件及任务/机器人/物理源码散列在报告中。CPU 四条历史示范校准成功；另有一条 GPU 开盒示范成功，未据此宣称后端一致。

汇总检查任务完成、末帧成功、初始化坐标/朝向、原生机器人初态及末帧盘内距离、正确高度、稳定和释放。原生放置判据仍为严格小于 5 cm 并稳定 40 控制步。Long 完成会锁存，进入完成阶段后原生 `apple_rest_steps` 会清零；不能要求 Long 末帧此字段大于 40。汇总额外检查末帧物理条件，避免只看锁存成功。

证据：[boundary/POINTS.csv](boundary/POINTS.csv)、[joint/POINTS.csv](joint/POINTS.csv)、[COVERAGE.json](COVERAGE.json)。两份 `VALIDATION_SUMMARY.json` 均为 `verified`。原始与修复报告随 PR 保存在 `raw/`，COVERAGE 的来源路径可在该目录下解析；实际执行的检查器版本及散列索引在 `executed/`，它们是证据快照，复现入口使用仓库 `tools/variation/`。86 个运行时 OBJ/XML/URDF 与本地几何输入散列全部一致，见 [runtime-asset-identity.json](runtime-asset-identity.json)。

## 失败与修复

原始失败保留。合并视图记录每个替换点原始/修复报告及 SHA256，要求位置、后端、软件及任务/机器人/物理源码一致。

- `plate_validation_052`：原末尾已落盘但只稳定 32/40 步，追加 20 步保持后通过。前 203 步动作逐位一致，点位不变。
- `joint_polygon_extreme_022`：原末尾稳定 39/40 步，同样追加保持后 Short/Long 通过，原 203 步前缀逐位一致。
- `joint_polygon_extreme_019`：盒 `(-15,-17)`、盘 `(-29,23)`、苹果局部 `(3,0)` cm。初始动作抓取失败；改进度参考、其他参考和两种接近转角仍未解决。按抓取姿态 IK 与关节余量筛选 100 条历史成功示范，实测前三条，第三条 `source_8abcbcf8e2f663c` 通过 Short/Long。位置和判据不变，见 Job 150164 trial 2。

盘远角 `(-2,41)` cm 虽达到原生成功，但姿态迁移误差约 2.73 cm，主动以斜边切除，是保守质量约束，不能描述成物理不可达。盒外侧与苹果负 Y 的其他探索失败也仅表示测试动作尚未解决。

## 显式初始化

[package_xy_layout.py](../../../../tools/variation/package_xy_layout.py) 只接受指定位置，不产生随机样本；在原生初始化阶段设置位置，使 evaluator 按实际布局初始化。默认读取本目录米制 JSON，检查域内归属，拒绝凹槽外点、非有限数和越界。只验证过单环境。

```python
import gymnasium as gym
import tasks
from tools.variation.package_xy_layout import install_layout, remove_layout

env = gym.make("PackageOpeningLong-Sharpa-v1", num_envs=1,
               sim_backend="physx_cpu", obs_mode="state",
               robot_init_qpos_noise=0)
install_layout(env, box_xy=(-0.24, -0.17),
               plate_xy=(-0.1985355339059327, 0.32),
               apple_local_xy=(0.0, 0.015),
               region="rectangle", case_id="rectangle_center")
obs, info = env.reset(seed=7)
# 接入既有控制器；该接口不提供控制策略。
remove_layout(env)  # 后续 reset 恢复原任务逻辑
env.close()
```

使用仓库已有资产配置。本轮服务器还设置 `ROBOCASA_ASSET_DIR`，将 package 模块 `PACKAGE_URDF_PATH`、`ROBOCASA_OBJECT_DIR` 指向实际 package_opening 资产；参考归档内 `check_package_xy_layout.py`。接口已测三任务的原生点、矩形中心和多边形角点，机器人、桌、配置不变；非法输入拒绝和原生方法恢复均通过，见 [layout-api-results-150090/report.json](layout-api-results-150090/report.json)。任务默认布局代码没有改成随机化。

## 运行与归档

依据用户 Monica 图确认 lyg0295 物理 G1，使用 Slurm `sbatch --gres=gpu:1 --export=NONE`，作业内 CUDA ordinal 0。未在作业外执行 GPU 仿真。Server 3/4 曾因 CPU 配额满排队，随后 Server 3 单 CPU 作业恢复。`sacct` 不可用，未推算费用。

关键作业：149861 校准/预检；149932 网格/拟合；149973 正式边界；150001 联合；150040 保持修复；150072 联合修复；150090 接口；150164 抓取修复。

完整原始报告、动作 NPZ、实际执行版本化脚本及计划位于工作区 `outputs/package_xy_session/package-xy-final-evidence.tar.gz`，SHA256 为 `efa637ecc92886dcf57e083b312e673d9f1e716772f454d8741ab9fe9e4ed8ad`；已解压到 `outputs/package_xy_session/final-evidence`。COVERAGE 来源路径相对此解压根解析。远端保留 `/data/home/pb/package-xy-20261203-v1`。正式计划并非每点 2 CPU + 4 GPU 重复试验，不能解释为随机种子稳健率。

重新核验汇总证据无需 GPU：

```bash
python tools/variation/validate_package_xy_evidence.py \
  --root docs/variation/evidence/package_xy_v1/boundary \
  --plan docs/variation/evidence/package_xy_v1/regions-candidate/VALIDATION_PLAN.json \
  --output /tmp/package-boundary-check.json
python tools/variation/validate_package_xy_evidence.py \
  --root docs/variation/evidence/package_xy_v1/joint \
  --plan docs/variation/evidence/package_xy_v1/JOINT_PLAN.json \
  --output /tmp/package-joint-check.json
```

## 遥操与边界

建议依次测原生点、矩形中心、矩形角点、多边形凸/凹角及最长搬运组合。按接近、接触、开盖、提取、搬运、释放记录失败阶段；孤立失败先固定点位修动作，同边多个不同点修复后仍失败再讨论内移边界。

几何设计余量为桌边 3 cm、苹果内壁 2 cm，矩形另内缩 5 mm；这些不是实机容差。真实机器人成功性、跨种子/扰动稳健率、主相机全程可见与遮挡量化、其他后端/构型和 yaw 变化均待各自验证。截图用于人工场景检查，不作为相机可见性验收。遥操后再升级版本；本轮没有实现 RL 采样策略。

## 提交范围与离线依赖

实际受测仓库基线为 `128526c9588098c940b6664372eca8b8eb52aab9`，本次新增文件不修改 Package Opening 原任务。2026-12-04 整理 PR 时已比较 `main` 的 `00cc8e0`，其中 Package Opening、`tasks/robots` 与 `tasks/config` 相对此基线均无变化；没有将该比较冒充为在新 main 上重新运行仿真。

预检几何工具复用 `design_package_regions.py` 在历史 `DOM` 定义之前的资产解析部分，及 `package_regions_v1/DESIGN.json` 中的内壁/资产散列；该历史文件是几何输入，不是本轮区域配置。离线几何重建需要另行准备 `outputs/package_position_assets` 的原始 OBJ/XML/URDF，资产不入 Git。仿真工具保留受测集群 `/mnt/ceph2/DexArena` 资产与示范路径，移到其他机器时需配置对应路径；业务初始化接口没有该集群路径依赖。报告内的历史机器路径属于不可改写的运行来源记录，不是凭据。
