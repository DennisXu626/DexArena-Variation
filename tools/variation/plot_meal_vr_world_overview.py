"""One shared world XY view of the review-only Meal domains."""
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Polygon, Patch
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'docs/variation/evidence/meal_vr_rectangle_v2'
data = json.loads((OUT / 'VR_RECTANGLES.json').read_text())
source = json.loads((OUT / 'SOURCE_SNAPSHOT.json').read_text())
plt.rcParams.update({'font.size': 11, 'axes.unicode_minus': False})
colors = {'box': '#397fb0', 'plate': '#8b62b0', 'bread': '#d79320',
          'spoon': '#c45353', 'ball_local': '#258c62'}
names = {'box': 'Lunch box', 'plate': 'Plate', 'bread': 'Bread (T1)',
         'spoon': 'Spoon', 'ball_local': 'Tomato (box-local)'}
native = {k: np.array(v) * 100 for k, v in data['native_reference_xy_m'].items()}
t1 = {k: np.array(v) * 100 for k, v in data['bread_T1_anchor_xy_m'].items()}
fig, ax = plt.subplots(figsize=(11, 13))
fig.subplots_adjust(left=.1, right=.97, top=.87, bottom=.19)
table_left = source['native']['cooked_bounds']['table']['min'][0] * 100
ax.axvspan(-48, table_left, fc='#f1f1f1')
ax.axvline(table_left, c='#777', lw=1.5, ls='--')
ax.text(table_left-1.1, 28, 'Table edge X ~ -42.45 cm', rotation=90,
        va='top', ha='right', color='#666', fontsize=9)
for k in ('box', 'plate', 'bread', 'spoon', 'ball_local'):
    color = colors[k]
    shift = native['box'] if k == 'ball_local' else np.zeros(2)
    v = np.array(data['objects'][k]['rectangle']['vertices']) * 100 + shift
    old = np.array(source['prior_regions']['objects'][k]['polygon']) * 100 + shift
    ax.add_patch(Polygon(v, fc=color, ec=color, alpha=.17, lw=2,
                         hatch='///' if k == 'ball_local' else None, zorder=2))
    ax.plot(*np.vstack([v, v[0]]).T, c=color, lw=1.8)
    ax.plot(*np.vstack([old, old[0]]).T, c=color, ls=':', lw=1.5)
    center = native['box'] + native[k] if k == 'ball_local' else native[k]
    ax.scatter(*center, c=color, marker='o', s=42, edgecolor='white', linewidth=.7, zorder=6)

for k in ('box', 'spoon'):
    ax.annotate('', xy=t1[k], xytext=native[k],
                arrowprops={'arrowstyle': '->', 'color': colors[k], 'lw': 1.8}, zorder=7)
    ax.scatter(*t1[k], c=colors[k], marker='D', s=45, edgecolor='white', zorder=8)
    offset = (9, 1) if k == 'box' else (9, -14)
    ax.annotate('T1', t1[k], xytext=offset, textcoords='offset points',
                color=colors[k], fontsize=10, fontweight='bold')

labels = [
    ('box', (-8, 22), (6, 26), 'Lunch box world\nX -25 to -8\nY 7.5 to 22'),
    ('ball_local', (-15, 3), (6, 9), 'Tomato local X/Y -6 to 6\nAt the N0 box anchor\nworld X -27 to -15, Y 2 to 14'),
    ('bread', (-14, -6), (6, -5), 'Bread world (T1)\nX -35 to -14\nY -17 to -6'),
    ('spoon', (0, -24.5), (6, -25), 'Spoon world\nX -22 to 0\nY -32.5 to -24.5'),
    ('plate', (2, -52), (6, -53), 'Plate world\nX -24 to 2\nY -70 to -52'),
]
for k, target, pos, text in labels:
    ax.annotate(text, target, xytext=pos, color=colors[k], fontsize=10,
        va='top', linespacing=1.5, arrowprops={'arrowstyle': '-', 'color': colors[k], 'lw': 1},
        bbox={'boxstyle': 'round,pad=.35', 'fc': 'white', 'ec': 'none', 'alpha': .92})
ax.set(xlim=(-48, 39), ylim=(-78, 37), xlabel='World X (cm)', ylabel='World Y (cm)')
ax.set_aspect('equal')
ax.set_xticks(np.arange(-40, 40, 10))
ax.set_yticks(np.arange(-70, 40, 10))
ax.grid(alpha=.18)
ax.spines[['top', 'right']].set_visible(False)
fig.suptitle('Meal Preparation | Historical v2 world domains', fontsize=19, fontweight='bold', y=.98)
fig.text(.5, .943, 'Solid fill shows v2 candidates; dotted lines show prior conditional polygons.\nObject root domains in a partial table view.',
         ha='center', va='top', fontsize=11, linespacing=1.6)
handles = [Line2D([], [], marker='o', color='none', markerfacecolor='#444', label='N0 reference'),
           Line2D([], [], marker='D', color='none', markerfacecolor='#444', label='T1 bread reference'),
           Patch(facecolor='none', edgecolor=colors['ball_local'], hatch='///', label='Tomato local at N0 world anchor')]
fig.legend(handles=handles, loc='lower center', bbox_to_anchor=(.5, .105), ncol=3, fontsize=10, frameon=False)
fig.text(.5, .067,
    'Bread uses T1 with box (-21, 16) and spoon (-8.8, -30.5) cm. Other domains use N0.\n'
    'Tomato moves with the box; its world domain here uses the N0 box anchor.\n'
    'Historical v2 candidates were pending VR review. See the v3 report for subsequent feedback.',
    ha='center', va='top', fontsize=10, linespacing=1.7)
fig.savefig(OUT / 'WORLD_OVERVIEW.png', dpi=180, bbox_inches='tight')
fig.savefig(OUT / 'WORLD_OVERVIEW.svg', bbox_inches='tight')
plt.close(fig)
p = OUT / 'WORLD_OVERVIEW.svg'
p.write_bytes(b'\n'.join(line.rstrip() for line in p.read_bytes().splitlines()) + b'\n')
print(OUT / 'WORLD_OVERVIEW.png')
