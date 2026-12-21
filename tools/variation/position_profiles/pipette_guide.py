"""Measure the tube collision solid clipped to the two native rack slabs in rack coordinates."""
from itertools import product

import numpy as np
from tasks.pipette_transfer.rectangular_layout import CENTER_HOLE, hole_offset

# Same 20 micrometre position resolution used for physical handoff readback.
# Signed clearances, including small solver contact penetrations, are reported separately.
CONTACT_TOLERANCE_M = 2e-5
SIGNS = np.array(list(product((-1., 1.), repeat=3)))
EDGE_I, EDGE_J = np.where(np.triu(np.sum(SIGNS[:, None] != SIGNS[None, :], axis=2) == 1, 1))


def geometry(env, hole=CENTER_HOLE, row=0):
    pair = (env.test_tube._bodies[row], env.tube_rack._bodies[row])
    cache = getattr(env, "_measured_tube_guides", {})
    cached = cache.get((row,hole))
    if cached is not None and all(a is b for a, b in zip(cached[0], pair)):
        return cached[1:]
    boxes, spheres = [], []
    for shape in pair[0].get_collision_shapes():
        mat = shape.local_pose.to_transformation_matrix()
        if hasattr(shape, "half_size"):
            boxes.append((SIGNS * shape.half_size) @ mat[:3, :3].T + mat[:3, 3])
        elif hasattr(shape, "radius") and not hasattr(shape, "half_length"):
            spheres.append((mat[:3, 3], shape.radius))
        else:
            raise ValueError("Unmeasured test tube collision primitive")
    levels = {}
    centre = hole_offset(hole,0)
    for shape in pair[1].get_collision_shapes():
        half = np.asarray(shape.half_size)
        pos = np.asarray(shape.local_pose.p)
        # Only orthogonal bars reaching the real selected hole can bound its opening.
        along = int(np.argmax(half[:2]))
        if abs(pos[along]-centre[along]) > half[along] or half[1-along] >= half[along]:
            continue
        slab = (float(pos[2]-half[2]), float(pos[2]+half[2]))
        low, high = levels.setdefault(slab, (np.full(2, -np.inf), np.full(2, np.inf)))
        axis = 1 - along
        local = pos[axis]-centre[axis]
        if local < 0:
            low[axis] = max(low[axis], local+half[axis])
        else:
            high[axis] = min(high[axis], local-half[axis])
    if len(levels) != 2 or not boxes or any(not np.isfinite(bounds).all() for bounds in levels.values()):
        raise ValueError("Expected two bounded rack apertures and a measured tube wall")
    result = (np.asarray(boxes), spheres, sorted(levels.items()))
    cache[row,hole] = (pair, *result)
    env._measured_tube_guides = cache
    return result


def measure(env, row=0):
    f = (env.tube_rack.pose.inv() * env.test_tube.pose).to_transformation_matrix()[row].cpu().numpy()
    layout = getattr(env, "profile_records", {}).get(row, {}).get("layout", {})
    # Historic placement records always used the central hole.
    hole=layout.get("tube_hole", CENTER_HOLE)
    boxes, spheres, levels = geometry(env,hole,row)
    f[:2, 3] -= hole_offset(hole, 0)
    bottom, axis = f[:3, 3], f[:3, 2]
    world = boxes @ f[:3, :3].T + bottom
    starts, ends = world[:, EDGE_I], world[:, EDGE_J]
    delta = ends - starts
    current_axis = nominal = bool(axis[2] > 1e-6)
    margins = []
    for (lo_z, hi_z), (lo, hi) in levels:
        if axis[2] > 1e-6:
            t = (np.asarray([lo_z, hi_z]) - bottom[2]) / axis[2]
            centres = bottom[:2] + t[:, None] * axis[:2]
            current_axis &= bool((t >= 0).all() and (t <= env.cfg.tube_h).all() and
                                 (centres >= lo).all() and (centres <= hi).all())
            middle = centres.mean(axis=0)
            old_wall = env.cfg.tube_r * np.sqrt(1 + (axis[:2] / axis[2])**2)
            nominal &= bool(0 <= t.mean() <= env.cfg.tube_h and
                            (middle - old_wall >= lo).all() and (middle + old_wall <= hi).all())
        # Extrema of a box clipped by two horizontal planes are original vertices
        # in the slab or intersections of its edges with either slab face.
        pieces = [world[(world[:, :, 2] >= lo_z) & (world[:, :, 2] <= hi_z), :2]]
        for height in (lo_z, hi_z):
            t = np.divide(height - starts[:, :, 2], delta[:, :, 2], out=np.full(delta.shape[:2], -1.),
                          where=abs(delta[:, :, 2]) > 1e-12)
            valid = (t >= 0.) & (t <= 1.)
            pieces.append(starts[valid, :2] + t[valid, None] * delta[valid, :2])
        for center, radius in spheres:
            pos = f[:3, :3] @ center + bottom
            dz = max(lo_z - pos[2], pos[2] - hi_z, 0.)
            if dz <= radius:
                radius_xy = np.sqrt(radius**2 - dz**2)
                pieces.append(np.stack((pos[:2]-radius_xy, pos[:2]+radius_xy)))
        xy = np.concatenate(pieces)
        margins.append(float(min((xy-lo).min(), (hi-xy).min())) if len(xy) else None)
    wall = current_axis and all(m is not None and m >= -CONTACT_TOLERANCE_M for m in margins)
    return dict(axis_inside=current_axis, wall_inside=wall, nominal_midplane_inside=nominal,
                collision_margins_m=margins)
