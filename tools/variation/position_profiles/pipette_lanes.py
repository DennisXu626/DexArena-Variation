"""Search coupled Y intervals while varying both ends of each station independently."""
import numpy as np

from tools.variation.rectangular_audit import GAP_MM, SUPPORT_MM


def search(geometry, grip_axis_radius, cup_radius=59., grip_height=259.):
    roles = ("stand", "cup", "rack")
    models = geometry.models["collision_hulls"]
    xmin, ymin, _, ymax = geometry.table.bounds
    x0 = {k:int(np.ceil(xmin - models[k][:,0].min() + SUPPORT_MM)) for k in roles}
    ys = np.arange(np.ceil(ymin + SUPPORT_MM), np.floor(ymax - SUPPORT_MM) + 1, dtype=int)
    caps = {}
    for role in roles:
        side = "left" if role == "rack" else "right"
        root = geometry.roots[side]
        z = {"stand":grip_height, "cup":30., "rack":183.}[role]
        h = np.sqrt(900.**2 - (z-root[2])**2)
        delta = np.abs(ys-root[1])
        if role == "stand":
            delta = np.maximum(delta,np.abs(ys-geometry.roots["left"][1]))
            h -= grip_axis_radius
        if role == "rack":
            # All outer-hole directions form four arcs, each spanning +/-30 degrees.
            radius = np.hypot(35.,35.)
            ideal = np.sqrt(np.maximum(0, (h-radius)**2 - delta**2))
            angle = np.clip(np.arctan2(delta,ideal),np.pi/12,5*np.pi/12)
            cap = np.sqrt(np.maximum(0,h*h-(delta+radius*np.sin(angle))**2))-radius*np.cos(angle)
        else:
            cap = np.sqrt(np.maximum(0,h*h-delta**2))
        limits = np.floor(root[0]+cap).astype(int)
        limits[(ys + models[role][:,1].min() < ymin + SUPPORT_MM) |
               (ys + models[role][:,1].max() > ymax - SUPPORT_MM)] = x0[role]
        caps[role] = limits
    gaps = [int(np.ceil(max(models["stand"][:,1].max()-models["cup"][:,1].min(),
                          60*np.sin(np.pi/3)+55*np.cos(np.pi/3)+cup_radius) + GAP_MM)),
            int(np.ceil(models["cup"][:,1].max()-models["rack"][:,1].min()+GAP_MM))]
    def area(role, low, high):
        return ((ys[high]-ys[low])*np.maximum(0,np.minimum(caps[role][low],caps[role][high])-x0[role]))

    n = len(ys)
    all_y = np.arange(n)
    best_stand, best_rack = np.zeros(n,dtype=int), np.zeros(n,dtype=int)
    stand_area, rack_area = np.zeros(n,dtype=float), np.zeros(n,dtype=float)
    for i in range(n):
        stand = area("stand",all_y[:i+1],i)
        rack = area("rack",i,all_y[i:])
        best_stand[i], best_rack[i] = np.argmax(stand), i+np.argmax(rack)
        stand_area[i], rack_area[i] = stand.max(), rack.max()
    best, winner = 0., None
    for stand_end in np.flatnonzero(stand_area):
        cup_start = stand_end + gaps[0]
        cup_end = all_y[cup_start+1:n-gaps[1]]
        if not len(cup_end):
            continue
        rack_start = cup_end + gaps[1]
        scores = stand_area[stand_end]*area("cup",cup_start,cup_end)*rack_area[rack_start]
        i = scores.argmax()
        if scores[i] > best:
            best = scores[i]
            winner = [(best_stand[stand_end],stand_end), (cup_start,cup_end[i]),
                      (rack_start[i],best_rack[rack_start[i]])]
    if winner is None:
        raise ValueError("No solution for the original ordered Y lanes")
    rectangles = {role:[x0[role],int(ys[a]),int(min(caps[role][a],caps[role][b])),int(ys[b])]
                  for role,(a,b) in zip(roles,winner)}
    # Relax ALL pair constraints, the camera and all support overhangs. Only the
    # stationary centre and one mandatory nominal target remain. Passing this
    # relaxation is necessary even for placements with disjoint X intervals.
    bound = {}
    for role in roles:
        side = "left" if role=="rack" else "right"
        root = geometry.roots[side]
        z = {"stand":259., "cup":30., "rack":183.}[role]
        dy = np.abs(ys-root[1])
        if role == "stand":
            dy = np.maximum(dy,np.abs(ys-geometry.roots["left"][1]))
        cap = np.floor(root[0]+np.sqrt(np.maximum(0,900**2-(z-root[2])**2-dy**2)))
        left = np.ceil(xmin + SUPPORT_MM)
        bound[role] = int(max(((ys[i:]-ys[i])*np.maximum(0,np.minimum(cap[i],cap[i:])-left)).max()
                              for i in range(n)))
    return rectangles, {"lane_separations_mm":gaps,"search_scope":"all integer Y edges under separated-Y envelope",
                        "relaxed_single_area_upper_mm2":bound, "global_upper_mm6":int(np.prod(list(bound.values()),dtype=object))}
