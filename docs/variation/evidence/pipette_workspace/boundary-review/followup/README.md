# 补测与复核

Windows 西北角 105° 复现吸液第 438 步、排液本段第 727 步。 原 Linux 全链 415／573／1253 步已复验。78 份历史 Windows 回执缺逐案 SDK 版本。 Windows 吸液使用默认关节噪声，排液使用默认设置。第 597 步交接，排液累计第 1324 步。

- [public-entries.json](public-entries.json)
- [cold-replay.json](cold-replay.json)
- [archive-13-0-grip-130-0--55-tip-thumb-integral-return-0.014-prime-24-issued.npz](archive-13-0-grip-130-0--55-tip-thumb-integral-return-0.014-prime-24-issued.npz)
- [archive-13-0-grip-130-0--55-tip-thumb-integral-return-0.014-prime-24.json](archive-13-0-grip-130-0--55-tip-thumb-integral-return-0.014-prime-24.json)
- [windows-chain.json](windows-chain.json)
- [windows-contact.json](windows-contact.json)

在仓库根目录运行下列命令复验两段冻结动作。

```powershell
python docs/variation/evidence/pipette_workspace/boundary-review/followup/pipette_public_replay.py docs/variation/evidence/pipette_workspace/boundary-review/followup/archive-13-0-grip-130-0--55-tip-thumb-integral-return-0.014-prime-24.json docs/variation/evidence/pipette_workspace/boundary-review/followup/archive-13-0-grip-130-0--55-tip-thumb-integral-return-0.014-prime-24-issued.npz pipette-recheck.json
```
