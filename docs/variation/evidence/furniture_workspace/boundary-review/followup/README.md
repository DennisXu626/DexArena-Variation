# 补测与复核

公开 reference 和 far 的十字槽插轨冷启动分别在第 484 和 511 步成功。通过正常 reset 初始化，随后仅回放冻结机器人动作。

- [public-entries.json](public-entries.json)
- [cold-replay.json](cold-replay.json)
- [reference-grip173-0-seat-center.npy](reference-grip173-0-seat-center.npy)
- [far-grip173-0-seat-grid.npy](far-grip173-0-seat-grid.npy)

在仓库根目录运行，末尾文件名用于保存新回执。

```powershell
python docs/variation/evidence/furniture_workspace/boundary-review/followup/furniture_cold_replay.py insert-recheck.json
```
