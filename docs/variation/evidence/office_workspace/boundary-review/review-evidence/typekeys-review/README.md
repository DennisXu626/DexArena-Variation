# TypeKeys 绿色标记复核

[构造参数与版本](input.json) · [旧复核原件入口](reviewer-server-read.json) · [作者回执](author-verification.json) · [逐次标记轨迹](marker-trace.json)

从 seed 717 起步，两槽先设为 near，保留两行不同的活动控制目标。复跑原 R2 时仅 reset env1，请求 far、设备 `variant_1` 和键帽 `variant_2`。反向作者回归仅 reset env0，保存了标称位置请求。请记录实际 head、base、SDK、实际请求、两行位姿、四机位原帧及标记到目标键帽的误差。作者的 Windows 结果见 [env0](environment_0.json) 和 [env1](environment_1.json)。

逐像素重算见[本轮回读](../../typekeys-archive-recheck.json)。在证据目录可运行以下命令重算八对图像。

```powershell
python check_office_typekeys_evidence.py . typekeys-recheck-local.json
```

Dennis 或指定审验人的独立运行回执待回传。
