# DexArena 七场景会议 Demo

Linux 单卡运行仿真和渲染，演示者在 Windows 或 Linux 浏览器中操作。先确认同事是否已经启动服务。**有作业号就直接连接，无需再申请 GPU。** 本页的命令均从仓库根目录执行，除非命令中已经切换目录。

```bash
git clone --branch demo --single-branch https://github.com/DennisXu626/DexArena-Variation.git
cd DexArena-Variation
```

## 连接已经运行的演示

向启动者要**运行节点**和 **Slurm 作业号**。确保本机 OpenSSH 已配置该节点的别名和已核验的主机密钥，可免交互登录。若经跳板机访问，在个人 SSH 配置里设置 ProxyJump，最终目标仍为运行节点。

在本机 PowerShell 中，把示例的别名和作业号换成实际值。

```powershell
$env:DEMO_SSH = "my-compute-node"
python -B demo/pairpc_overview/meeting.py connect --job 123456
```

启动器建立 SSH 隧道，核对作业号后打开 [本机页面](http://127.0.0.1:18772/)。保持窗口开启。连接已有作业时，Ctrl+C 只断开本地连接。页面上的「结束会话」会结束整个演示。所有观看者共用一套场景和操作状态，会议中建议由一人操作并共享浏览器窗口。

本机也可以只用 OpenSSH，执行下面一行后手动打开本机页面。这种方式不核对作业号。

```bash
ssh -o ExitOnForwardFailure=yes -N -L 127.0.0.1:18772:127.0.0.1:18772 my-compute-node
```

## 会议操作

| 入口 | 演示内容 |
| --- | --- |
| 柜子与倾倒 | 柜、层板瓶、两只桌面瓶、独立瓶盖和碗的初始化范围。拖动柜门滑块，或按 O / C 开关柜门。重新摆放时机械臂与手指姿态保持固定。 |
| 打开纸箱、取苹果放盘、长程拆包与放盘 | 分别提供 8、19、4 条人工通过记录。可在菜单中指定编号，例如 O07 和 O08 比较同位置下的正负 30°。 |
| 打开笔记本、键盘打字、点击鼠标 | 三件设备同桌，按同事确认的矩形核心区采样。未启用笔记本额外外沿。 |

拖动画面转视角，拖动中显示 480 × 300 预览，停止后回到 960 × 600。点选物体可透视遮挡，重新摆放后保留选中状态，点击空白取消。页面预热完成后，切换场景会先显示该场景上一次的画面。

柜子蓝色区域表示柜根候选范围，紫色样点随当前柜位变化，绿色和青色表示两只桌面瓶共用的瓶心范围，橙色表示独立盖，粉色表示碗。这里展示初始化和已有遥操样点，不能据此推断区域内每个组合都能完成全程任务。

## 自行部署到 Linux

只连接已有服务的同事可以跳过本节。使用独立克隆和自己的运行目录。不要在多人共用的工作副本中运行准备脚本。

1. 按[仓库环境说明](../../docs/variation/SETUP.md)准备 Linux、NVIDIA 驱动、Vulkan、Python 3.10、PyTorch、ManiSkill 3.0.0b22、SAPIEN 3.0.3、Gymnasium 0.29.1、NumPy、SciPy 和 Pillow。还需 Pinocchio 4.0.0（导入名 `pinocchio`）和 `coacd`。用已包含这些依赖的 Python 环境执行准备和检查。要求节点允许 `/usr/bin/bwrap`、GNU timeout 和目录软链接，Slurm 作业可调用 `/usr/bin/python3`。
2. 从组内模型目录或 [DexArena 数据集](https://huggingface.co/datasets/SIPAIR/DexArena/tree/b197a198fe50f41d70f563cfa7c88d3cc9f528b6/assets/task_object_meshes) 取得下表目录，放到克隆的 `tasks/assets/task_object_meshes/` 下，保留目录结构。请使用真实目录作为 `cabinet_pour` 的挂载点。机器人模型随仓库提供，桌面来自 ManiSkill。如需自定义 `MS_ASSET_DIR`，在准备前设置为服务器绝对路径。
3. 在能访问上述模型及环境的计算节点上准备并预检。准备脚本复制选定的模型，按[文件清单](sources.lock.json)装配两套独立的任务模块，预检在隐藏 CUDA 设备的子进程中检查导入和注册。这两步不会提交作业。

| 路径 | 需要的内容 |
| --- | --- |
| `cabinet_pour/` | 完整目录，按 [627 个文件及哈希](models.json) 核对，包括 `bottle/`、`bottle_4403/`、`cabinet/` 和 `bowl/` |
| `office/` | `101408/`、`10211/`、`13106/` |
| `package_opening/` | `package/`、`robocasa/` |

```bash
cd demo/pairpc_overview
python -B remote_run.py prepare
python -B remote_run.py probe
```

确认出现 `.runtime/probe_ok.json` 后再开会。预检不会渲染七个场景。入口代码、依赖或模型变更后，先在新的私有工作副本中重新准备。模型、环境、个人 SSH 设置和作业日志均不随 Git 提交。

### 启动一场会议

以下两种方式任选其一。先取得团队 GPU 和存储使用许可，并确认目标节点 18772 端口空闲。每次只提交一个作业，使用一张空闲整卡，建议至少 32 GiB 可用显存，申请 32 GiB 主存。服务只监听节点本机回环地址。

**已有自己的 Slurm 提交方式**时，直接使用 [job.sh](job.sh)。将工作目录设为服务器克隆的 `demo/pairpc_overview/`。按集群规则配置分区和单卡申请参数。下面的示例仅适用于标准 `gpu:1` 代表一张卡的集群，组内按物理卡号申请的节点请使用本组的提交规则。

```bash
# 在上一步的 demo/pairpc_overview 目录内运行
sbatch --parsable --no-requeue --time=00:33:00 --cpus-per-task=2 --mem=32G \
  --gres=gpu:1 --chdir="$PWD" --output=/dev/null --error=/dev/null job.sh
```

取得实际运行节点和作业号后，从本机按上文连接。若连接中断，先查原作业状态。作业仍在运行时可用同一编号重新连接。

**使用组内 Windows 一键启动器**时，还需要个人已配置好的只读显卡查询工具。它须支持 `query --node` 和组内的显卡状态 JSON 格式。该工具、凭据和集群接入配置独立管理。此模式沿用组内 `a100` 分区、按物理卡号申请的 GRES 语义和 `/opt/slurm/bin`，仅用于匹配的集群。示例值均需替换。

```powershell
$env:DEMO_SSH = "my-compute-node"
$env:DEMO_NODE = "my-slurm-node"
$env:DEMO_REMOTE = "/path/to/DexArena-Variation/demo/pairpc_overview"
$env:DEMO_MONITOR = "D:\tools\monica_readonly.py"
python -B demo/pairpc_overview/meeting.py meeting
```

`DEMO_SSH` 与 `DEMO_NODE` 必须指向同一台计算节点。此模式会申请一次新作业、建立隧道并自动打开浏览器，退出启动器时会尝试关闭自己新建的作业。未取得作业号时先检查终端给出的提交记录，避免重复申请。

### 时间与日志

- 七个场景共用一张卡，预热最多另计 120 秒，展示计时 30 分钟，应用上限 1,920 秒，作业上限 33 分钟。手动提交的排队时间由本集群管理。
- 运行数据位于服务器的 `.runtime/`。监督器每秒检查一次，达到 768 MiB 或分区剩余低于 20 GiB 时停止。采样可能短时越限。单次应用日志限 8 MiB，单个文件限 64 MiB。请留意历史会话的累计占用。
- 预检失败看 `.runtime/probe_*/logs/application.log`，会话异常看 `.runtime/session_<作业号>/logs/application.log` 和同目录下的 `guard_receipt.json`。网页提示某场景预热失败时，可查 [预热状态](http://127.0.0.1:18772/api/warm)。

## 版本依据

柜子沿用 PairPC 的 [demo.py](demo.py) 与 [布局参数](layout.json)，保留 [7bed7d2](https://github.com/DennisXu626/DexArena-Variation/commit/7bed7d20532cdd4606867b6cedcc1034124e0b42) 的 48 次采样上限。[办公桌 PR #43](https://github.com/DennisXu626/DexArena-Variation/pull/43) 和[拆包 PR #58](https://github.com/DennisXu626/DexArena-Variation/pull/58) 的精确提交记录在 [sources.lock.json](sources.lock.json)。与分支基线相同的文件从仓库复用，其余在 [sources](sources/) 中保留。无需额外切换这两个 PR。

原部署已在 Linux GPU 和 Windows Chrome 上做过七场景实景短测。本分支把个人部署路径改为相对路径和本机配置，发布时只做静态及离线检查，尚未在另一台机器上做 GPU 端到端复测。
