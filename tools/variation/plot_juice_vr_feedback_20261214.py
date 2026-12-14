"""Plot the user-confirmed PR60 coordinate corrections; no new VR tests."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Rectangle

OUT = Path(__file__).resolve().parents[2] / 'docs/variation/evidence/juice_vr_rectangle_v2'
from matplotlib import font_manager
fonts = {f.name for f in font_manager.fontManager.ttflist}
plt.rcParams['font.family'] = next((f for f in ['Microsoft YaHei', 'Noto Sans CJK SC', 'SimHei'] if f in fonts), 'DejaVu Sans')
plt.rcParams['axes.unicode_minus'] = False
OLD, NEW, HULL = '#9b5565', '#087e8b', '#d59132'
fig, axes = plt.subplots(2, 2, figsize=(14, 11), layout='constrained')

def poly(ax, points, color, label, style='-'):
    ax.add_patch(Polygon(points, closed=True, fill=False, edgecolor=color,
                         linewidth=2, linestyle=style, label=label))
    ax.scatter(*zip(*points), color=color, s=28)

def rectangle(ax, bounds, label):
    x0,x1,y0,y1=bounds
    ax.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,facecolor=NEW,
                          alpha=.13,edgecolor='none'))
    pts=[(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
    poly(ax,pts,NEW,label)
    for i,p in enumerate(pts,1):
        ax.annotate(f'C{i} ({p[0]:g}, {p[1]:g})',p,xytext=(5,7),
                    textcoords='offset points',fontsize=9,color=NEW)
    return pts

def style(ax,title,limits,local=False):
    ax.set_title(title,loc='left',fontsize=13,pad=14)
    ax.set_xlabel('冰箱局部 X / cm' if local else '世界 X / cm')
    ax.set_ylabel('冰箱局部 Y / cm' if local else '世界 Y / cm')
    ax.set_xlim(*limits[0]); ax.set_ylim(*limits[1])
    ax.set_aspect('equal',adjustable='box'); ax.grid(alpha=.18)
    ax.legend(loc='lower center',bbox_to_anchor=(.5,-.27),fontsize=9,frameon=False)
    if not local:
        ax.text(.01,1.01,'机器人在图左侧；朝 +X →',transform=ax.transAxes,
                fontsize=9,color='#535c69')

ax=axes[0,0]
poly(ax,[(-4,12),(16,-.5),(16,50.5),(-4,38)],OLD,'PR60 原记录（方向误读）','--')
fridge=rectangle(ax,[-4,28.5,12,38],'修正：C2 / C3 各沿 +X 外扩 12.5 cm')
for y in (12,38):
    ax.annotate('',xy=(28.5,y),xytext=(16,y),arrowprops=dict(arrowstyle='->',color=HULL,lw=2))
style(ax,'冰箱 · OpenFridge｜将远离机器人改为 +X',((-12,45),(-6,57)))

ax=axes[0,1]
poly(ax,[(-32,-37),(2,-37),(2,-16),(-32,-16)],OLD,'原候选 Y 下界 −37','--')
blender=rectangle(ax,[-32,2,-32,-16],'修正：C1 / C2 的 Y 均为 −32')
style(ax,'搅拌机 · AppleToBlender｜两下角同步调整',((-41,14),(-41,-8)))

ax=axes[1,0]
lidpoly=[(-35,-85.7),(-7,-85.7),(-1.3,-53),(-35,-53)]
poly(ax,lidpoly,HULL,'PR60 四点构成的外层多边形','--')
lid=rectangle(ax,[-35,-7,-85.7,-53],'最大面积轴对齐内接矩形：28 × 32.7 cm')
style(ax,'独立盖子 · PlaceLid｜面积 915.6 cm²',((-44,12),(-91,-44)))

ax=axes[1,1]
apple=rectangle(ax,[-12,-1,-3.5,3.5],'沿用 PR60 苹果局部范围，本次未改')
style(ax,'苹果 · AppleToBlender｜相对冰箱根坐标',((-16,5),(-8,9)),local=True)

fig.suptitle('Juice Preparation · PR60 已确认修正范围\n'
             'XY 根位置域，单位 cm；冰箱外扩量沿用约 12.5 cm；非新增实测结果',fontsize=17)
fig.savefig(OUT/'VR_FEEDBACK_20261214.png',dpi=170,bbox_inches='tight')
fig.savefig(OUT/'VR_FEEDBACK_20261214.svg',bbox_inches='tight')
