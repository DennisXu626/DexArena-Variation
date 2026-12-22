"""Plot the published v2/v3 CSV corners without changing their results."""
import csv
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Polygon

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / 'docs/variation/evidence'
OUT = EVIDENCE / 'meal_vr_rectangle_v3'


def read(version):
    with (EVIDENCE / f'meal_vr_rectangle_v{version}/VR_CORNERS.csv').open() as handle:
        return {r['id']: r for r in csv.DictReader(handle)}


def point(row):
    return tuple(float(row[f"{row['changed_object']}_{axis}_cm"]) for axis in 'xy')


def corners(rows, name):
    return [point(rows[f'{name}_corner_{i}']) for i in range(1, 5)]


def outline(ax, pts, color, style='-', fill=False):
    # Operator view has +X forward (up) and +Y to the left.
    mapped = [(y, x) for x, y in pts]
    if fill:
        ax.add_patch(Polygon(mapped, facecolor=color, alpha=.10, edgecolor='none'))
    seq = mapped + [mapped[0]]
    ax.plot([p[0] for p in seq], [p[1] for p in seq], style,
            color=color, linewidth=2, zorder=3)
    if fill:
        ax.scatter([p[0] for p in mapped], [p[1] for p in mapped],
                   s=35, color=color, edgecolor='white', zorder=5)


def limits(points, axis):
    values = [p[axis] for p in points]
    return f'{min(values):g} to {max(values):g}'


def main():
    old, new = read(2), read(3)
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 11, 'svg.hashsalt': 'meal-v3'})
    fig = plt.figure(figsize=(15, 12), facecolor='white')
    gs = fig.add_gridspec(2, 2, height_ratios=[2.2, 1], width_ratios=[2.15, 1],
                          left=.07, right=.96, top=.84, bottom=.08, hspace=.34, wspace=.23)
    ax = fig.add_subplot(gs[0, :])
    colors = {'box': '#1764a0', 'bread': '#b3630b', 'bread_N0': '#b3630b',
              'spoon': '#7645a5', 'plate': '#097a71', 'ball_local': '#bd3048'}
    labels = {'box': 'Lunch box', 'bread': 'Bread (T1)', 'spoon': 'Spoon', 'plate': 'Plate'}
    for name in labels:
        outline(ax, corners(new, name), colors[name], fill=True)
        if corners(old, name) != corners(new, name):
            outline(ax, corners(old, name), '#526375', '--')
        p = corners(new, name)
        middle = sum(x[1] for x in p) / 4
        ax.text(middle, 12.5, labels[name], ha='center', color=colors[name], weight='bold')
    pts = [point(old[f'box_corner_{i}_new']) for i in range(1, 5)]
    ax.scatter([y for x, y in pts], [x for x, y in pts], marker='D', s=42,
               facecolor='white', edgecolor='#18744d', linewidth=1.6, zorder=6)
    for i, (x, y) in enumerate(corners(new, 'box'), 1):
        ax.annotate(str(i), (y, x), xytext=(8 if i < 3 else -12, 4), textcoords='offset points',
                    color=colors['box'], weight='bold')
    x, y = point(old['spoon_corner_2_new'])
    ax.scatter([y], [x], marker='x', color='#526375', s=50)
    ax.annotate('Extra trial X=10', (y, x), xytext=(9, 8), textcoords='offset points', fontsize=9)
    ax.text(-11.5, 2, 'X +20 cm', ha='center', color=colors['bread'])
    ax.text(-28.5, 3, 'X +8 cm', ha='center', color=colors['spoon'])
    ax.annotate('', xy=(10.5, -5), xytext=(7.5, -5), arrowprops={'arrowstyle': '->', 'color': colors['box']})
    ax.text(9, -8, 'Y +3', ha='center', color=colors['box'], fontsize=9)
    ax.annotate('', xy=(23.5, -5), xytext=(35, -5), arrowprops={'arrowstyle': '->', 'color': colors['box']})
    ax.text(29.25, -8, 'Y -11.5', ha='center', color=colors['box'], fontsize=9)
    ax.set(xlim=(40, -75), ylim=(-40, 17), xlabel='World Y (cm)  /  positive is operator left',
           ylabel='World X (cm)  /  positive is forward')
    ax.set_aspect('equal'); ax.grid(alpha=.2)
    ax.spines[['top', 'right']].set_visible(False)
    fig.suptitle('Meal Preparation Long | VR corner review', fontsize=23, weight='bold', y=.97)
    fig.text(.5, .93, 'Operator-reported testing informs v3. Each region retains its own reference layout.', ha='center')
    legend = [Line2D([], [], ls='--', color='#526375', label='Original v2 bounds'),
              Line2D([], [], color='#1764a0', marker='o', label='Revised v3 bounds'),
              Line2D([], [], ls='', marker='D', markerfacecolor='white', markeredgecolor='#18744d', label='Added box points marked success')]
    fig.legend(handles=legend, loc='upper center', bbox_to_anchor=(.5, .91), ncol=3, frameon=False)
    tableax = fig.add_subplot(gs[1, 0]); tableax.axis('off')
    names = [('box','Box (N0)'),('bread','Bread (T1)'),('bread_N0','Bread (N0 alt.)'),('spoon','Spoon'),('plate','Plate')]
    rows = [[label, limits(corners(old,k),0), limits(corners(new,k),0), limits(corners(new,k),1)] for k,label in names]
    tableax.set_title('World-coordinate bounds (cm)', loc='left', weight='bold', pad=15)
    tab = tableax.table(cellText=rows, colLabels=['Object', 'v2 X', 'v3 X', 'v3 Y'],
                        colWidths=[.28,.23,.23,.26], cellLoc='left', colLoc='left', bbox=[0,.20,1,.80])
    tab.auto_set_font_size(False); tab.set_fontsize(10)
    for (r,c), cell in tab.get_celld().items():
        cell.set_edgecolor('#d9e2ec'); cell.set_linewidth(.5)
        if r==0: cell.set_facecolor('#edf3f8'); cell.set_text_props(weight='bold')
    tableax.text(0,.08,'Box v2 Y 7.5 to 22; added box trials Y 7.5 to 35.', fontsize=10)
    tableax.text(0,-.03,'Box v3 uses the nominal 23 cm side; outer wall span is 24.15 cm.', fontsize=10)
    local = fig.add_subplot(gs[1,1])
    outline(local,corners(old,'ball_local'),'#526375','--')
    outline(local,corners(new,'ball_local'),colors['ball_local'],fill=True)
    local.set(xlim=(8,-8),ylim=(-8,8),xlabel='Local Y (cm)',ylabel='Local X (cm)')
    local.set_title('Tomato in box | +/-6 to +/-3 cm', fontsize=11, weight='bold')
    local.set_aspect('equal');local.grid(alpha=.2)
    local.text(0,0,'Half width\nQuarter area',ha='center',va='center',color=colors['ball_local'],fontsize=9)
    fig.text(.07,.025,'Changed CSV rows retain not_tested. Corner feedback and CPU reset checks do not certify interior or combined layouts.',fontsize=10)
    for suffix in ('png','svg'):
        fig.savefig(OUT / f'REGIONS_COMPARISON.{suffix}',dpi=170,metadata={'Date':None} if suffix=='svg' else None)
    svg = OUT / 'REGIONS_COMPARISON.svg'
    svg.write_text('\n'.join(line.rstrip() for line in svg.read_text().splitlines()) + '\n')
    plt.close(fig)
    print(OUT / 'REGIONS_COMPARISON.png')


if __name__ == '__main__':
    main()
