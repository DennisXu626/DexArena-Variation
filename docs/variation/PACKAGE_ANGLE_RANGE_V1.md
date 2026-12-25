# Package Opening：加入角度后的联合候选范围

本页是 [PR #58 的 XY 位置范围及记录](PACKAGE_VR_VALIDATED_V3.md) 之后新增的**角度 variation 候选**。旧 XY 方案、操作记录和[旧 XY 图](evidence/package_vr_validated_v3/01_RANGES_ZH.png)均保留；本页不回写或改名旧结果。单位为物体根中心 cm、绕世界 +Z 的 yaw 度数。新增范围来自冻结几何的初态预筛，不是新的 VR 或 Long 成功记录。

| 对象 | PR #58 XY 范围；附加 yaw | 本轮位置＋角度候选 |
| --- | --- | --- |
| 盒 | world X[-27,-7], Y[-32,-11]；0° | world **X[-23,-7], Y[-32,-11]**；yaw **[-15°,15°]** |
| 盘 | world X[-29,-5], Y[23,39] 的内接矩形；0° | world **X[-29,-5], Y[25,39]**；yaw **0°** |
| 苹果 | 盒 local X[-3.5,4.5], Y[-4.5,4.5]；相对附加 0° | 盒 local **X[-3.4,4.5], Y[-4,3.9]**；相对盒 yaw **[-30°,30°]** |

PR #58 还保存了盘的较大 VR 支持多边形；上表使用该 PR 报告的最大内接 XY 矩形，未将多边形的角落误作可独立采样矩形。原 N0 的 ±30° 盒角度和苹果相对角度为各自单点快测，不能推论为整个新 XY 域与 Long 的联合结果。

![加入角度后的单独范围](evidence/angle_range_v1/ANGLE_ONLY.png)

![原 XY 与角度版范围对比](evidence/angle_range_v1/XY_VS_ANGLE.png)

## 计算口径与适用边界

对 PR #58 冻结几何中的盒盖全行程平面包络、盘及苹果局部包络做 yaw 区间旋转，再与桌边、独立物体和盒内壁相交。目标是独立物体及桌边至少 3 cm、内壁至少 2 cm 的保守 XY 净空。整段角度的静态下界约为盒至桌边 4.30 cm、盘至桌边 4.20 cm、盒至盘 3.33 cm、苹果至内壁 2.55 cm。22 个锚点及端点请求的冻结几何预筛均未低于目标，详见[本任务证据](evidence/angle_range_v1/GEOMETRY_CHECK.json)。

苹果中心应按 `apple_world_xy = box_world_xy + Rz(box_yaw) @ apple_local_xy` 生成；世界 yaw 为盒 yaw 加苹果相对 yaw。角度图画的是**根中心采样域**，扇形仅表示 yaw，不能当作实体占地。既有 reset/录制恢复路径尚未为任意非零盒 yaw 取得联合回读；启用运行时采样前还需单独核对。旧任务源码、资产和成功判据未在此版本修改。
