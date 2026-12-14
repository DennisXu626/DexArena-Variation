# 新边界接入复核

把最新 `main@00cc8e0` 纳入原 PR 分支后，直接从 `gym.make(..., position_workspace=True)` 调用正式短任务。实测生产代码为 [3f2f6b8](https://github.com/DennisXu626/DexArena-Variation/commit/3f2f6b89cd1961f0a8edbf290f9846ba31f77638)。归档同时核对了最终提交中任务源文件的 Git blob。后续旧表清理只涉及停用的三张地图和历史建图器。自动化覆盖三个指定回放和局部 reset，人工作业继续使用[最终位置范围](../README.md)。

| 任务与正常入口的实际请求 | CPU 717 的首次成功步 | 同卡 CUDA 717 / 1917 | 两行数据与原生事件 |
|---|---:|---:|---|
| 开盖 · (145, −135) mm，0° | 176 | 176 / 176 | [CPU](physx_cpu-OfficeDeskOpenLaptop-Sharpa-v1.json) · [CUDA](physx_cuda-OfficeDeskOpenLaptop-Sharpa-v1.json) |
| 打字 · (−60, 777) mm，0° | 637 | 637 / 637 | [CPU](physx_cpu-OfficeDeskTypeKeys-Sharpa-v1.json) · [CUDA](physx_cuda-OfficeDeskTypeKeys-Sharpa-v1.json) |
| 点击 · (−109, −575) mm，+15° 近邻 | 99 | 99 / 99 | [CPU](physx_cpu-OfficeDeskClickMouse-Sharpa-v1.json) · [CUDA](physx_cuda-OfficeDeskClickMouse-Sharpa-v1.json) |

运行在 Windows 私有 SAPIEN `3.0.3+dexarena.gpu1.wininterop5`、ManiSkill `3.0.0b22`、PyTorch `2.6.0+cu124`。CUDA 为本机 RTX 4070 Laptop GPU。每个原件记录构造参数、种子、命令轨迹 SHA-256、三件设备的请求与实际世界位姿、首次原生成功及任务进度。两槽回放还分别记录了只 reset env0 与只 reset env1 的前后位姿，未选环境的三件设备根位姿逐值相等。此次接入回归未提交 Slurm 作业。

### 主相机、外观与局部 reset

沿用上次 R2 的外观请求，先只重置 env1 至 `far`，再只重置 env0 至原显式位置。每项保存两行源 PNG、SHA-256、实际方案、三件实物分割像素数以及主相机内外参。六次重置中，未选环境主相机均为 0 个 RGB 像素改变。TypeKeys 两行标记对目标键帽的最大分量误差为 7.46 × 10⁻⁸ m 以内。[开盖读回](OpenLaptop-camera.json) · [打字读回](TypeKeys-camera.json) · [点击读回](ClickMouse-camera.json)

首次只重置 env1 至 `far` 后，可以直接打开选中环境的 768 × 768 原始 PNG。[开盖主相机](OpenLaptop-main.png) · [打字主相机](TypeKeys-main.png) · [点击主相机](ClickMouse-main.png)

原始 PNG、运行输入与检查脚本位于 `lyg0295:/data/home/lyt/office-coarse-grid-20261203/human-review-20261204/office-desk-integration.zip`，读取账号 `lyt`。包内的相机 JSON 以各自任务目录为基准引用 PNG。团队服务器回读、每个文件的哈希和逐例验证见[验收记录](verification.json)。更早的多机位回执见[原 R2 记录](https://github.com/DennisXu626/DexArena-Variation/blob/449eb497f4d4f8710e4310e522b89967e64c57ec/docs/variation/evidence/office_workspace/paired-reset-20261127.json)。

### 复现

在已安装项目依赖、Office 原资产及对应 SDK 的检出中，解压[实验归档](../README.md#人工复核入口)，从仓库根目录执行下列命令。`--data` 指向解压后含 `rows/` 和 `tapes/` 的目录。将后端改为 `physx_cuda` 可复查固定双槽。其他两个动作的完整 ID 见上表回执。

```shell
python tools/variation/office_workspace/audit_map.py
python tools/variation/office_workspace/review_shared_desk.py --data coarse-grid-20261203 --row laptop_145d1_-135d1_regular_0__v18 --backend physx_cpu --output open-laptop.json
```
