# 三个 VR 场景的位置范围 Demo

完整 Long 场景：Package Opening、Table Cleaning、Juice Preparation。浏览器选择固定布局，观察真实场景与物体位置范围；鼠标拖动旋转，按钮切换俯视，滑块打开盒盖或冰箱门。

## 本次部署

- Server 3 / `lyg0295`，SSH 别名 `pair-server3`。
- 服务路径：`/data/home/pb/vr-range-demo-20261214/run`。
- 页面：[http://127.0.0.1:18773/](http://127.0.0.1:18773/)，通过 SSH 隧道连接。
- 已安装私有依赖：`/data/home/pb/vr-range-demo-20261214/deps/coacd`（1.0.14）。
- Python：`/mnt/ceph2/wj/miniconda/envs/ms3/bin/python`。

## 开会时连接

在仓库根目录打开 PowerShell：

```powershell
python demo/vr_ranges/meeting.py
```

启动器会查找你已经运行的 `vr-range-demo` 作业并连接。也可指定 `--job 作业号`。保持终端打开，Ctrl+C 只断开本地隧道。

若没有运行作业，先查看 Monica 的 **Server 3 物理卡号**，然后启动一张空闲卡。下面以刚确认空闲的物理 G0 为例：

```powershell
python demo/vr_ranges/meeting.py --start --gpu 0 --minutes 60
```

首次点击每个家族需要加载场景，之后切换固定布局会复用已经创建的环境。作业到时自动结束。若当前已有单独的 18773 隧道，不要再打开第二个；直接访问页面。

## 建议演示顺序（约 5 分钟）

1. **拆包与放盘**：参考布局 → 纸箱 C2 → 餐盘 C3 → VR Long 样点。打开盒盖，展示苹果的局部范围随盒移动。
2. **桌面清理**：选择“03 · 已完成的 Long 边界布局”。三块碎屑位于桌边，簸箕、桶同时位于对应边界；右侧查看 Pick 与 Dump 的范围差异。
3. **果汁制作**：冰箱 C2/C3 展示沿 +X 扩展；Blender C1/C2 展示共同的 Y 边；盖子展示内接矩形。打开冰箱门，展示苹果局部区。

右侧白点标记当前物体位置。单位 cm；前三类外部物体用世界 XY，苹果用容器局部 XY。固定布局保存编号、seed 7、来源提交及实际坐标。页面聚焦范围成果；详细记录收在“复现信息”中。

## 版本与数据

来源冻结在 `sources/lock.json`。`ranges.json` 是当前 Demo 的唯一布局与范围清单：

- Package：[PR58](https://github.com/DennisXu626/DexArena-Variation/pull/58) 的人工反馈范围和四个 Long 通过记录；原始朝向随记录保留。
- Table：[PR59](https://github.com/DennisXu626/DexArena-Variation/pull/59) 2026-12-14 的最终范围及综合 Long 布局。三块碎屑共用区域，中心间距至少 3.5 cm。
- Juice：[PR60](https://github.com/DennisXu626/DexArena-Variation/pull/60) 提交 `c82b2ad` 的最新确认范围：冰箱 X=[−4,28.5]、Y=[12,38]；Blender X=[−32,2]、Y=[−32,−16]；盖子 X=[−35,−7]、Y=[−85.7,−53]；苹果局部 X=[−12,−1]、Y=[−3.5,3.5]。

这是 Long 场景的固定初态展示，没有执行控制策略或修改生产任务成功判据。Blender 两个修正角点的复测状态及盖子派生角保留在源文件，不在展示页反复提示。

## 单文件离线版

`DexArena_VR_Ranges_Offline.html` 双击即可在浏览器中打开，不需要 Python、SSH、网络或服务器。内置 51 个固定布局、6 个预渲染视角，以及范围线显示和开门/开盒盖状态；右侧范围图与当前坐标随布局切换。拖动画面切换已导出的视角，也可以使用视角菜单。

在在线演示运行时导出：

```powershell
python demo/vr_ranges/export_offline.py
```

输出为 `outputs/vr-range-demo/offline/DexArena_VR_Ranges_Offline.html`。导出过程保存逐帧缓存，可在中断后重新执行；最终 HTML 内嵌所有图片、样式、脚本和数据，没有外部资源请求。

## 在线复现与检查

```powershell
python demo/vr_ranges/build_manifest.py
python demo/vr_ranges/check_demo.py
```

检查 51 个固定布局的实测 XY、苹果局部坐标转换、重复图像一致性、相机切换和门/盒盖控制。检查输出位于 `outputs/vr-range-demo/checks/`。服务运行在一张已分配 GPU 的 `cuda:0` 渲染器上，物理后端为 `physx_cpu`，展示时不推进物理。

本地 `package_runtime.py` 生成代码包；部署时将代码解压到专用目录，复制所需机器人模型及 `package_opening`、`TableClean`、`juice` 三套模型，再使用 `job.sh` 提交。任务包在会议副本中按需注册；其他工作副本不改动。日志为 `/data/home/pb/vr-range-demo-20261214/job-作业号.out`。
