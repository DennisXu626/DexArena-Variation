"""Review-only Meal XY rectangles from frozen historical cooked geometry.

No simulation, native-task edits, trajectory success claims, or RL sampling.
"""
import csv
import hashlib
import itertools
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Rectangle
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'docs/variation/evidence/meal_vr_rectangle_v2'
SOURCE = OUT / 'SOURCE_SNAPSHOT.json'
source = json.loads(SOURCE.read_text(encoding='utf-8'))
old = source['prior_regions']['objects']
native = {k: np.array(v['nominal_xy']) * 100 for k, v in old.items()}
t1 = {k: v.copy() for k, v in native.items()}
t1['box'] = np.array([-21., 16.])
t1['spoon'] = np.array([-8.8, -30.5])
bounds = {
    'box': ([-25., -8.], [7.5, 22.]),
    'plate': ([-24., 2.], [-70., -52.]),
    'bread': ([-35., -14.], [-17., -6.]),
    'spoon': ([-22., 0.], [-32.5, -24.5]),
    'ball_local': ([-6., 6.], [-6., 6.]),
}
bread_n0 = ([-35., -14.], [-13.5, -11.])
names = {'box': 'Lunch box', 'plate': 'Plate', 'bread': 'Bread',
         'spoon': 'Spoon', 'ball_local': 'Tomato (box-local)'}


def rect(x, y):
    return np.array([[x[0], y[0]], [x[1], y[0]],
                     [x[1], y[1]], [x[0], y[1]]])


def sha(path):
    # Normalize checkout line endings for portable text-input identity.
    return hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def root(name):
    state = source['native']['initial']
    return np.array(state['box']['root'][:3] if name == 'box'
                    else state['actors'][name][:3]) * 100


def aabb(row):
    return np.array([row['min'], row['max']]) * 100


initial = source['native']
table = aabb(initial['cooked_bounds']['table'])[:, :2]
local = {k: aabb(initial['cooked_bounds'][k]) - root(k)
         for k in ('plate', 'bread', 'spoon', 'ball_food')}
box_links = initial['box_geometry_sweep'][0]['links']
local['box'] = {k: aabb(v) - root('box') for k, v in box_links.items()}


def geometry(layout, shapes_override=None):
    shapes = {}
    for k in ('plate', 'bread', 'spoon'):
        shapes[k] = [local[k] + np.r_[layout[k], root(k)[2]]]
    shapes['box'] = [v + np.r_[layout['box'], root('box')[2]]
                     for v in local['box'].values()]
    shapes['ball_food'] = [local['ball_food'] + np.r_[
        layout['box'] + layout['ball_local'], root('ball_food')[2]]]
    if shapes_override is not None:
        shapes = shapes_override
    margin = min(float(np.min(np.r_[v[0, :2] - table[0], table[1] - v[1, :2]]))
                 for items in shapes.values() for v in items)
    pairs = []
    for a, b in itertools.combinations(shapes, 2):
        if {a, b} == {'box', 'ball_food'}:
            continue  # Intentional nested tomato, checked separately below.
        gap = min(float(np.linalg.norm(np.maximum(
            0, np.maximum(v[0] - w[1], w[0] - v[1]))))
            for v in shapes[a] for w in shapes[b])
        pairs.append({'a': a, 'b': b, 'aabb_distance_cm': gap})
    return {'table_margin_cm': margin,
            'minimum_external_3d_aabb_distance_cm': min(v['aabb_distance_cm'] for v in pairs),
            'pairs': pairs, 'shapes': shapes}


def audit_domain(k, domain, anchor):
    checks = []
    # Take the union envelope of EACH component over all translations. Merely
    # checking pair distances at corner placements could miss an interior hit.
    for point in rect(*domain):
        layout = {n: p.copy() for n, p in anchor.items()}
        layout[k] = point
        checks.append(geometry(layout))
    merged = {name: [np.array([
        np.min([c['shapes'][name][i][0] for c in checks], axis=0),
        np.max([c['shapes'][name][i][1] for c in checks], axis=0)])
        for i in range(len(items))]
        for name, items in checks[0]['shapes'].items()}
    diagnostic = geometry(anchor, shapes_override=merged)
    report = {key: diagnostic[key] for key in (
        'table_margin_cm', 'minimum_external_3d_aabb_distance_cm')}
    assert report['table_margin_cm'] >= 1.5, (k, report)
    assert report['minimum_external_3d_aabb_distance_cm'] >= 1., (k, report)
    return report


result = {
    'version': 'meal_preparation_vr_rectangle_v2', 'date_local': '2026-12-11',
    'status': 'approved_candidate_pending_vr_validation', 'units': 'm',
    'extra_initial_yaw_rad': 0, 'objects': {},
    'native_reference_xy_m': {k: (p / 100).tolist() for k, p in native.items()},
    'bread_T1_anchor_xy_m': {k: (p / 100).tolist() for k, p in t1.items()},
    'composition': 'Conditional domains, NOT an independent Cartesian product. Bread uses T1; other domains use N0.',
    'source_sha256_lf': sha(SOURCE), 'generator_sha256_lf': sha(Path(__file__)),
    'prior_finite_replay_counts': source['prior_replay_counts'],
    'limits': source['limits'] + [
        'New rectangles and T1 have no new replay or VR evidence.',
        'Old bread evidence uses N0, not T1; inclusion of XY coordinates does not transfer that evidence.',
        'Checks cover translated INITIAL cooked AABBs, not closed-lid tomato 3D clearance, lid sweep, robot collision or success.',
        'Tomato wall check is an XY diagnostic at nominal height, not settled containment or the native predicate.',
    ],
}
for k, domain in bounds.items():
    v = rect(*domain)
    prior = np.array(old[k]['polygon']) * 100
    assert np.all(prior >= v.min(0) - 1e-7) and np.all(prior <= v.max(0) + 1e-7)
    area = float(np.prod(v.max(0) - v.min(0)))
    result['objects'][k] = {
        'frame': old[k]['frame'], 'condition': 'T1' if k == 'bread' else 'N0',
        'rectangle': {'x': (np.array(domain[0]) / 100).tolist(),
                      'y': (np.array(domain[1]) / 100).tolist(),
                      'vertices': (v / 100).tolist()},
        'area_cm2': area, 'area_ratio_to_v1_polygon': area / (old[k]['polygon_area_m2'] * 10000),
        'initial_geometry_diagnostic': audit_domain(k, domain, t1 if k == 'bread' else native),
    }
result['bread_N0_alternative_m'] = {'x': [-.35, -.14], 'y': [-.135, -.11],
    'condition': 'N0', 'initial_geometry_diagnostic': audit_domain('bread', bread_n0, native)}
tomato = local['ball_food'][:, :2] + np.array(bounds['ball_local']).T
inner = source['box_inner_half_width_m'] * 100
wall = float(np.min(np.r_[tomato[0] + inner, inner - tomato[1]]))
assert wall >= 1. and np.max(np.abs(bounds['ball_local'])) / 100 <= source['legacy_layout_hook_local_limit_m']
result['tomato_minimum_xy_wall_margin_cm'] = wall
(OUT / 'VR_RECTANGLES.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8', newline='\n')

stages = {'box': 'OpenLunchBox|PlaceBread|ScoopTomato|Long',
          'plate': 'PlaceBread|ScoopTomato|Long', 'bread': 'PlaceBread|Long',
          'spoon': 'ScoopTomato|Long', 'ball_local': 'ScoopTomato|Long'}
rows = []


def add(ident, anchor, condition, k=None, xy=None):
    layout = {n: p.copy() for n, p in anchor.items()}
    if k:
        layout[k] = np.array(xy)
    rows.append({'id': ident, 'changed_object': k or 'reference', 'condition': condition,
        'tasks': stages.get(k, 'all applicable tasks'),
        **{n + '_' + a + '_cm': float(p[i]) for n, p in layout.items()
           for i, a in enumerate(('x', 'y'))},
        'extra_initial_yaw_deg': 0, 'vr_result': 'not_tested'})


add('N0', native, 'N0')
add('T1', t1, 'T1')
for k, domain in bounds.items():
    anchor = t1 if k == 'bread' else native
    condition = 'T1' if k == 'bread' else 'N0'
    v = rect(*domain)
    points = [(f'corner_{i+1}', p) for i, p in enumerate(v)]
    points += [(f'edge_{i+1}', (a+b)/2) for i, (a, b) in enumerate(zip(v, np.roll(v, -1, axis=0)))]
    points.append(('centre', v.mean(0)))
    for label, point in points:
        add(k + '_' + label, anchor, condition, k, point)
for i, point in enumerate(rect(*bread_n0)):
    add(f'bread_N0_corner_{i+1}', native, 'N0_bread_alternative', 'bread', point)
with (OUT / 'VR_POINTS.csv').open('w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(rows)

plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False})
fig, axes = plt.subplots(2, 3, figsize=(16, 10), layout='constrained')
for ax, (k, domain) in zip(axes.flat, bounds.items()):
    v = rect(*domain)
    ax.add_patch(Polygon(v, fc='#f1b35c', alpha=.22))
    p = np.array(old[k]['polygon']) * 100
    ax.add_patch(Polygon(p, fc='#9ac6e4', ec='#3274a1', alpha=.65, label='v1 conditional simulation polygon'))
    r = np.array(old[k]['rectangle']['vertices']) * 100
    ax.plot(*np.vstack([r, r[0]]).T, c='#427367', lw=1, ls=':', label='v1 inset rectangle')
    points = np.array(source['prior_short_points_cm'][k])
    ax.scatter(*points.T, c='#256c91', s=10, label='v1 Short points (N0 condition)')
    ax.plot(*np.vstack([v, v[0]]).T, c='#b56814', lw=2, ls='--', label='v2 VR candidate, untested')
    ax.scatter(*native[k], c='#bd3541', marker='*', s=90, zorder=5, label='Native reference')
    if k == 'bread':
        r = rect(*bread_n0)
        ax.add_patch(Polygon(r, fc='none', ec='#555', hatch='///', lw=.8, label='N0 bread alternative'))
    for i, point in enumerate(v):
        right = i in (1, 2)
        ax.annotate(f'({point[0]:g}, {point[1]:g})', point,
            xytext=(-4 if right else 4, 6 if i < 2 else -14), textcoords='offset points',
            ha='right' if right else 'left', fontsize=8)
    if k == 'ball_local':
        ax.add_patch(Rectangle((-inner, -inner), 2*inner, 2*inner, fc='none', ec='#81735a'))
    condition = 'T1: box/spoon moved' if k == 'bread' else 'N0: others native'
    ax.set_title(f"{names[k]} | {np.ptp(v[:,0]):g} x {np.ptp(v[:,1]):g} cm\n{condition}", fontsize=11, fontweight='bold')
    ax.set(xlabel=('Box-local' if k == 'ball_local' else 'World') + ' X (cm)', ylabel='Y (cm)')
    ax.set_aspect('equal')
    ax.grid(alpha=.18)
    ax.margins(.23)
ax = axes.flat[-1]
ax.axis('off')
handles, labels = axes.flat[0].get_legend_handles_labels()
extra_handles, extra_labels = axes.flat[2].get_legend_handles_labels()
handles.append(extra_handles[-1])
labels.append(extra_labels[-1])
ax.legend(handles, labels, loc='upper left', fontsize=9)
ax.text(.03, .5, 'Fixed native orientations and heights\nOld finite checks: 201 Short + 52 Long\nNew regions: geometry only, VR pending\n\nBread T1: box (-21, 16) cm\n                 spoon (-8.8, -30.5) cm\nOther domains: N0 reference\n\nNOT independently composable.\nOld joint Long: only 2 / 9 verified.\nOld bread evidence does not validate T1.', transform=ax.transAxes, va='top', linespacing=1.6)
fig.suptitle('Meal Preparation | enlarged XY rectangles for VR review\nConditional domains; orange region has no new task-success evidence', fontsize=15, fontweight='bold')
fig.savefig(OUT / 'REGIONS_COMPARISON.png', dpi=170, bbox_inches='tight')
fig.savefig(OUT / 'REGIONS_COMPARISON.svg', bbox_inches='tight')
plt.close(fig)
p = OUT / 'REGIONS_COMPARISON.svg'
p.write_bytes(b'\n'.join(line.rstrip() for line in p.read_bytes().splitlines()) + b'\n')

fig, axes = plt.subplots(1, 2, figsize=(12, 8), layout='constrained')
for ax, anchor, title in zip(axes, (native, t1), ('N0: wide bread envelope overlaps nearby AABBs', 'T1: clear space for wider bread exploration')):
    for k, color in (('box', '#4588ad'), ('spoon', '#8368a3'), ('plate', '#3a9277')):
        b = (local['box']['box_base'] if k == 'box' else local[k])[:, :2] + anchor[k]
        ax.add_patch(Rectangle(b[0], *(b[1]-b[0]), fc=color, ec=color, alpha=.3, label=k+' initial AABB'))
        ax.scatter(*anchor[k], c=color, marker='x', s=40)
    v = rect(*bounds['bread'])
    b = local['bread'][:, :2] + np.array([v.min(0), v.max(0)])
    ax.add_patch(Rectangle(b[0], *(b[1]-b[0]), fc='#e5aa57', ec='#b56814', alpha=.25, label='bread full candidate XY envelope'))
    ax.plot(*np.vstack([v, v[0]]).T, c='#b56814', ls='--', label='bread root-position rectangle')
    ax.scatter(*native['bread'], c='#bd3541', marker='*', s=70)
    ax.set(xlim=(-45, 15), ylim=(-76, 33), xlabel='World X (cm)', ylabel='World Y (cm)', title=title)
    ax.set_aspect('equal')
    ax.grid(alpha=.18)
    ax.legend(fontsize=8, loc='lower left')
fig.suptitle('Bread layout condition | initial XY AABB illustration, not robot reach or dynamic success', fontsize=12)
fig.savefig(OUT / 'BREAD_LAYOUT_CONDITION.png', dpi=160)
plt.close(fig)
print(json.dumps({'points': len(rows), 'tomato_wall_margin_cm': wall,
    'domains': {k: v['initial_geometry_diagnostic'] for k, v in result['objects'].items()}}, indent=2))
