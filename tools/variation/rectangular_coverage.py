"""Boundary completion in world mm. Every prior XY is a fixed obstacle."""
from math import ceil, dist, floor, sqrt

from .rectangular_audit import SPACING_MM, _point, _rect

SCHEMA = "rectangle-coverage-v2"
SIDES = ("xmin", "ymin", "xmax", "ymax")
MAX_GAP_MM = 1.5 * SPACING_MM
MID_MM = SPACING_MM / 4
U = 1000  # integer micrometres for new, movable positions


def _join(windows):
    out = []
    for a,b in sorted(windows):
        if a > b:
            continue
        if out and a <= out[-1][1]+1:
            out[-1] = out[-1][0], max(b, out[-1][1])
        else:
            out.append((a,b))
    return out


def _intersect(xs,ys):
    return _join((max(a,c),min(b,d)) for a,b in xs for c,d in ys)


def _available(old, axis, fixed, low, high, d):
    """Subtract open circles, preserving tangencies on the lattice."""
    keep = [(low,high)]
    for p in old:
        h = abs(p[axis]-fixed)
        if h >= d/U:
            continue
        t = p[1-axis]
        radius = sqrt(max(0., (d/U)**2-h*h))
        if (t+radius)*U < low-1 or (t-radius)*U > high+1:
            continue
        left,right = floor((t-radius)*U),ceil((t+radius)*U)
        def inside(k):
            return dist((fixed,k/U),(p[axis],t)) < d/U-1e-10
        while inside(left):
            left -= 1
        while left+1 < right and not inside(left+1):
            left += 1
        while inside(right):
            right += 1
        while right-1 > left and not inside(right-1):
            right -= 1
        keep = _intersect(keep,[(low,left),(right,high)])
        if not keep:
            break
    return keep


def _pack(old, axis, fixed, lo, hi, middle=False):
    """Maximise the local minimum, then minimise max deviation from equal steps.

    Propagate *all* reachable intervals. A leftmost greedy choice is unsafe
    when an upper bound on the distance to the next point also applies.
    """
    length = hi-lo
    count = 1 if middle else ceil(length/MAX_GAP_MM-1e-12)-1
    target = [(lo+length*(j+1)/(count+1))*U for j in range(count)]
    low,high = floor(lo*U)+1,ceil(hi*U)-1
    if middle:
        window = min(MID_MM,length/10)*U
        low,high = ceil(target[0]-window-1e-7),floor(target[0]+window+1e-7)
    maximum = round(MAX_GAP_MM*U)

    def solve(d, tolerance=None):
        available = _available(old,axis,fixed,low,high,d)
        stages = []
        for i,ideal in enumerate(target):
            band = available
            if tolerance is not None:
                band = _intersect(band,[(ceil(ideal-tolerance-1e-7),floor(ideal+tolerance+1e-7))])
            if not middle:
                reachable = ([(a+d,b+maximum) for a,b in stages[-1]] if i else
                             [(ceil(lo*U+d-1e-7),floor(lo*U+maximum+1e-7))])
                band = _intersect(band,reachable)
                if i == count-1:
                    band = _intersect(band,[(ceil(hi*U-maximum-1e-7),floor(hi*U-d+1e-7))])
            if not band:
                return []
            stages.append(band)
        result = []
        for i in reversed(range(count)):
            spans = stages[i]
            if result:
                spans = _intersect(spans,[(result[-1]-maximum,result[-1]-d)])
            ideal = target[i]
            result.append(min((max(a,min(b,round(ideal))) for a,b in spans),
                              key=lambda v:(abs(v-ideal),v)))
        return [k/U for k in reversed(result)]

    limit = round(SPACING_MM*U)
    d,stop = 0,limit+1
    if solve(limit):
        d = limit
    while d+1 < stop:
        m = (d+stop)//2
        if solve(m):
            d = m
        else:
            stop = m
    if not d:
        raise ValueError("No distinct boundary completion at 1 micrometre resolution")
    lo_tol,hi_tol = -1,ceil(length*U)
    while lo_tol+1 < hi_tol:
        m = (lo_tol+hi_tol)//2
        if solve(d,m):
            hi_tol = m
        else:
            lo_tol = m
    return solve(d,hi_tol),d/U


def _side(rect, points, i):
    axis,t = i%2,1-i%2
    lo,hi = rect[t],rect[t+2]
    row = sorted((p for p in points if p[axis] == rect[i] and lo <= p[t] <= hi),
                 key=lambda p:p[t])
    return lo,hi,row


def side_report(rect, points):
    rect = _rect(rect)
    pts = set(map(_point,points))
    out = {}
    for i,side in enumerate(SIDES):
        lo,hi,row = _side(rect,pts,i)
        coords = [p[1-i%2] for p in row]
        gaps = [b-a for a,b in zip([lo]+coords,coords+[hi])]
        off = min((abs(x-(lo+hi)/2) for x in coords),default=None)
        out[side] = dict(count=len(row),points_mm=list(map(list,row)),length_mm=hi-lo,
                         max_gap_mm=max(gaps),midpoint_offset_mm=off,
                         endpoints=int(lo in coords)+int(hi in coords),
                         middle=off is not None and off <= min(MID_MM,(hi-lo)/10)+1e-9)
    return out


def cover_rectangle(rect, used):
    """Keep prior points intact, then cover corners, middles and uncovered spans."""
    rect = list(_rect(rect))
    before = sorted(set(map(_point,used)))
    old = before.copy()
    corners = [(rect[i],rect[j]) for i in (0,2) for j in (1,3)]
    changes,pairs = [],[]

    def put(p, reason, side, threshold):
        if p in old:
            raise ValueError("Duplicate supplement")
        nearest = min((dist(p,q) for q in old),default=None)
        for q in old:
            gap = dist(p,q)
            if gap < SPACING_MM:
                pairs.append(dict(new_mm=list(p),other_mm=list(q),distance_mm=gap))
        changes.append(dict(point_mm=list(p),reason=reason,side=side,
                            threshold_mm=threshold,nearest_mm=nearest))
        old.append(p)

    for p in corners:
        if p not in old:
            d = min([SPACING_MM]+[dist(p,q) for q in old])
            put(p,"corner",None,d)
    for middle in (True,False):
        for i,side in enumerate(SIDES):
            lo,hi,row = _side(rect,old,i)
            axis,t = i%2,1-i%2
            coords = [p[t] for p in row]
            if middle:
                if min(abs(x-(lo+hi)/2) for x in coords) <= min(MID_MM,(hi-lo)/10)+1e-9:
                    continue
                spans = [(lo,hi)]
            else:
                spans = [(a,b) for a,b in zip(coords,coords[1:]) if b-a > MAX_GAP_MM+1e-9]
            for a,b in spans:
                values,d = _pack(old,axis,rect[i],a,b,middle)
                for k in values:
                    p = (k,rect[i]) if axis else (rect[i],k)
                    put(p,"middle" if middle else "gap",side,d)
    current = [p for p in old if all(rect[j] <= p[j] <= rect[j+2] for j in (0,1))]
    sides = side_report(rect,current)
    if any(v["endpoints"] != 2 or not v["middle"] or v["max_gap_mm"] > MAX_GAP_MM+1e-9
           for v in sides.values()):
        raise ValueError("Boundary completion failed")
    return dict(schema=SCHEMA,rect_mm=rect,before_mm=list(map(list,before)),
                new_mm=list(map(list,old[len(before):])),current_mm=list(map(list,current)),
                old_corners=sum(p in before for p in corners),corners_covered=4,
                before_sides=side_report(rect,before),sides=sides,changes=changes,
                relaxed_pairs=pairs,max_gap_limit_mm=MAX_GAP_MM,default_spacing_mm=SPACING_MM)
