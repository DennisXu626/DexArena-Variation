# Juice Preparation：加入角度后的联合候选范围

本页在 [PR #60 的 XY 位置方案与反馈记录](JUICE_VR_RECTANGLE_V2.md) 之后新增**位置＋角度 variation 候选**。旧图和历史结果保留；下表的旧范围取该 PR 最终的[修正后四角](evidence/juice_vr_rectangle_v2/CONFIRMED_RANGES_20261214.json)，不回退到较早的提议矩形。[原 XY／反馈图](evidence/juice_vr_rectangle_v2/VR_FEEDBACK_20261214.png)也继续保留。单位为物体根中心 cm、绕世界 +Z 的 yaw 度数。

| 对象 | PR #60 最终 XY 范围；附加 yaw | 本轮位置＋角度候选 |
| --- | --- | --- |
| 冰箱 | world X[-4,28.5], Y[12,38]；0° | world **X[-4,28.5], Y[18,38]**；yaw **[-5°,5°]** |
| 搅拌机 | world X[-32,2], Y[-32,-16]；保留原生 -90° | world **X[-30.5,2], Y[-32,-20]**；原生 -90° 加 **[-10°,10°]** |
| 独立桌上盖 | world X[-35,-7], Y[-85.7,-53] | world **X[-31,-7], Y[-85.7,-53]**；保留原生可采 **[-180°,180°]** yaw |
| 苹果 | 冰箱 local X[-12,-1], Y[-3.5,3.5]；原生相对 18° | 冰箱 local **X[-10,-1], Y[-3.5,3.5]**；相对冰箱原生 18° 加 **[-30°,30°]** |

图中旧版的“附加 yaw 0°”表示 PR #60 的 XY 审查口径；搅拌机与独立盖本身的原生姿态／随机量单列于上表。Open/CloseFridge 只加载冰箱；PlaceLid 的盖独立放桌上；PressButton 的盖已安装并随搅拌机转动，不能再抽取独立桌上盖位置。

![加入角度后的单独范围](evidence/angle_range_v1/ANGLE_ONLY.png)

![原 XY 与角度版范围对比](evidence/angle_range_v1/XY_VS_ANGLE.png)

## 计算口径与适用边界

以 PR #60 冻结的冰箱门全行程、冰箱本体、搅拌机、独立盖及苹果 local XY 包络求完整 yaw 区间极值。独立物体及桌边目标至少 3 cm、冰箱内壁至少 2 cm。最坏平面余量约为搅拌机至桌左边 3.246 cm、独立盖至桌左边 3.433 cm、冰箱门投影至搅拌机 6.417 cm、搅拌机至独立盖 3.840 cm、苹果至冰箱底板内界 2.099 cm。47 个锚点及端点请求的冻结几何预筛均未低于目标，见[本任务证据](evidence/angle_range_v1/GEOMETRY_CHECK.json)。冰箱门投影越桌边沿用旧 PR 的悬空门口径；不能据此推断门与其他设施的 3D 间隙。

苹果中心必须按 `apple_world_xy = fridge_world_xy + Rz(fridge_yaw) @ apple_local_xy` 转换，世界 yaw 为冰箱 yaw 加 18° 加苹果增量。当前 PR #60 的苹果世界坐标和 inside 判据仅处理平移；真正启用冰箱 yaw 前须同步改成局部逆变换。桌上独立盖仍需按世界目标 XY 正确反算当前的相对偏移，以免随搅拌机重复移动。本页不修改任务源码或宣称新增动作成功。
