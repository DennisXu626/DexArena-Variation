"""Planar reserve for the native painted area, independent of any receiving panel."""
import json
from math import cos, radians, sin

import numpy as np

from tools.variation.rectangular_audit import GAP_MM
from .furniture_joint_checks import polygon_gap


def native_zone_mm():
    from tasks.furniture_assembly import furniture_assembly_lay_flat_panel as lay
    c = np.asarray(lay.PLACE_CENTER, dtype=float) * 1000
    h = np.asarray(lay.PLACE_REGION_HALF_SIZE, dtype=float) * 1000
    return np.r_[c - h, c + h]


def corners(bounds):
    x, y, X, Y = bounds
    return np.array([[x, y], [X, y], [X, Y], [x, Y]])


def pose_gap_mm(xy, yaw_deg, half, zone):
    a = radians(yaw_deg)
    turn = np.array([[cos(a), sin(a)], [-sin(a), cos(a)]])
    outline = corners(np.r_[-np.asarray(half), half]) @ turn + xy
    return polygon_gap(outline, corners(zone))


def spans(shapes):
    """Axis supports of all real collision boxes and axial-X cylinders."""
    rows = []
    for shape in shapes:
        rot, h = np.asarray(shape['rotation']), shape['extent_mm']
        if shape['kind'] == 'box':
            extent = abs(rot) @ h
        elif shape['kind'] == 'mesh':
            extent = np.max(abs(np.asarray(h) @ rot.T), axis=0)
        elif shape['kind'] == 'cylinder':
            extent = abs(rot[:, 0]) * h[0] + np.linalg.norm(rot[:, 1:], axis=1) * h[1]
        else:
            raise ValueError('Unverified support for ' + shape['kind'])
        rows.append(abs(np.asarray(shape['xyz_mm'])) + extent)
    return np.max(rows, axis=0)


def material(root):
    """Prove identity of each XY footprint with a solid base or web at reset."""
    slot = json.loads((root/'slot-collision-shapes.json').read_bytes())
    rail = json.loads((root/'rail-collision-shapes.json').read_bytes())
    panel = spans(slot['panel'])
    # This includes the complete product of the slot limits, even mutually
    # incompatible combinations of cross-slide and lean.
    loaded = np.array([panel[0]+12, 1+panel[2]+panel[1]*sin(radians(1.5))])
    states = {'empty-rack': slot['rack'], 'loaded-rack': slot['rack']}
    for name, stage in (('wing-rail', 'LayFlatPanel'), ('cross-rail', 'InsertRail')):
        if rail[stage]['qpos'] != [0.0]:
            raise ValueError('Loose screw reset changed')
        states[name] = rail[stage]['shapes']
    result = {}
    for name, shapes in states.items():
        base = shapes[0]
        h = np.asarray(base['extent_mm'][:2])
        if (base['kind'] != 'box' or any(base['xyz_mm'][:2])
                or not np.array_equal(base['rotation'], np.eye(3))
                or np.any(spans(shapes)[:2] > h)
                or (name == 'loaded-rack' and np.any(loaded > h))):
            raise ValueError('Reset projection exceeds the supporting solid for ' + name)
        result[name] = dict(half_mm=h.tolist(), shapes=len(shapes),
                            solid='rack base' if name.endswith('rack') else 'rail web')
        if name == 'loaded-rack':
            result[name].update(panel_shapes=len(slot['panel']), panel_max_abs_mm=loaded.tolist())
    if result['wing-rail']['half_mm'] != result['cross-rail']['half_mm']:
        raise ValueError('Loose rail web changed')
    return result


def extreme(half):
    """Maximum Y support, and |X| of a material witness at that support."""
    hx, hy = half
    c, s = cos(radians(30)), sin(radians(30))
    if hx*c-hy*s <= 0:
        raise ValueError('Maximum Y support is no longer attained at 30 degrees')
    return hx*s+hy*c, hx*c-hy*s


def cutoff(role, half, zone):
    radius, _ = extreme(half)
    return zone[3]+GAP_MM+radius if role == 'rack' else zone[1]-GAP_MM-radius


def witness(role, box, half, zone):
    """On these rectangles the Y support bound is attained over the face of the zone."""
    radius, offset = extreme(half)
    sign = -1 if role == 'rack' else 1
    y = box[1] if sign == -1 else box[3]
    x = (box[0]+box[2])/2
    point = np.array([x+sign*offset, y+sign*radius])
    near = np.clip(point, zone[:2], zone[2:])
    gap = float(np.linalg.norm(point-near))
    if point[0] != near[0] or abs(pose_gap_mm([x,y], 30, half, zone)-gap) > 1e-9:
        raise ValueError('No nearest face witness for this candidate')
    return dict(centre_mm=[x,y], yaw_deg=30, local_corner_mm=(sign*np.asarray(half)).tolist(),
                solid_point_mm=point.tolist(), zone_point_mm=near.tolist(), distance_mm=gap,
                over_required_mm=gap-GAP_MM, continuous_y_support_mm=radius)


def reserve_bound(role, half, zone, bounds, grid, table):
    """Upper bound over all integer edge choices, including X translations avoiding the zone."""
    lo, hi = bounds
    left = role == 'rack'
    side = grid >= 0 if left else grid <= 0
    possible = (np.ceil(lo)<np.floor(hi)) & side
    edge = cutoff(role, half, zone)
    clear = grid>=edge if left else grid<=edge
    xs = np.arange(int(np.ceil(lo[possible].min())), int(np.floor(hi[possible].max()))+1)
    # At every covered X, one of the two real extreme corners (+/-30) excludes
    # every nearer integer Y. Euclidean point-to-rectangle distance also counts
    # circular portions of the offset. A strict violation alone discards a centre.
    radius, offset = extreme(half)
    dx = np.minimum.reduce([abs(x-np.clip(x, zone[0], zone[2])) for x in (xs+offset, xs-offset)])
    y = grid[side & ~clear] + (-radius if left else radius)
    dy = abs(y-np.clip(y, zone[1], zone[3]))
    exclude = np.hypot(dx, max(dy)) < GAP_MM-1e-8
    # An interval intersecting a covered integer X must respect the full cutoff.
    # Otherwise both its integer edges are in the same consecutive residual run.
    main = max(table((np.where(side & clear, lo, 1e6), hi))[0].values())
    residual = []
    remaining = xs[~exclude]
    for run in np.split(remaining, np.flatnonzero(np.diff(remaining)>1)+1):
        if not len(run):
            continue
        a, b = int(run[0]), int(run[-1])
        rows = table((np.where(side, np.maximum(lo,a), 1e6), np.minimum(hi,b)))[0]
        residual.append(dict(x_mm=[a,b], upper=max(rows.values(), default=(0,None))))
    best = max([main]+[r['upper'] for r in residual])
    return dict(integer_x_mm=[int(min(xs)), int(max(xs))], support_cutoff_mm=edge,
                covered_x_mm=[int(min(xs[exclude])), int(max(xs[exclude]))],
                max_excluded_corner_distance_mm=float(np.hypot(dx[exclude], max(dy)).max()),
                main=main, residual=residual, upper=best)
