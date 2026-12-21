"""Shared position screening in world millimetres. No simulator imports."""
from itertools import combinations, product
from math import ceil, dist, floor, isfinite, prod

GAP_MM = 20.0
SUPPORT_MM = 5.0
SPACING_MM = 60.0
EDGE_STEP_MM = 5.0
BACKENDS = ("physx_cpu", "physx_cuda")


def _point(p):
    x, y = map(float, p)
    if not (isfinite(x) and isfinite(y)):
        raise ValueError("Non-finite coordinate")
    return (x, y)


def fill_sparse_side(rect, side, used):
    """Supplement one edge. Greedy leftmost packing is exact on the 1 µm lattice.

    At a trial spacing each old centre cuts an open interval from the edge.
    Moving a new point left to the first available coordinate can only free
    space for later points. Binary search retains the largest common spacing
    up to the ordinary 60 mm rule. No other point or pair is altered.
    """
    rect = list(_rect(rect))
    j = ("xmin", "ymin", "xmax", "ymax").index(side)
    a, t = j % 2, 1 - j % 2
    fixed, lo, hi = rect[j], rect[t], rect[t+2]
    before = sorted(set(map(_point, used)))
    count = sum(q[a] == fixed and lo <= q[t] <= hi for q in before)
    target = min(3, 1 + floor((hi-lo)/SPACING_MM))
    need = max(0, target-count)

    def pack(units):
        new = []
        k = ceil(lo*1000)
        while len(new) < need and k <= floor(hi*1000):
            pt = (k/1000, fixed) if a else (fixed, k/1000)
            gap = units/1000
            blocked = [q for q in before+new if dist(pt,q) < gap]
            if not blocked:
                new.append(pt)
                k += units
            else:
                right = max(q[t]+max(0.,gap**2-(q[a]-fixed)**2)**.5 for q in blocked)
                # Recheck the neighbouring lattice point with the original
                # coordinates, even when the interval endpoint is integral.
                k = max(k+1, floor(right*1000))
        return new

    low, high = 0, round(SPACING_MM*1000)+1
    while low+1 < high:
        mid = (low+high)//2
        if len(pack(mid)) == need:
            low = mid
        else:
            high = mid
    if low == 0:
        raise ValueError("No distinct lattice positions available")
    new = pack(low)
    nearest = min(((dist(x,y), x, y) for i,x in enumerate(new) for y in before+new[:i]),
                  default=None)
    return dict(rect_mm=rect, side=side, before_mm=list(map(list,before)), old_count=count,
                target_count=target, new_mm=list(map(list,new)), threshold_mm=low/1000,
                next_threshold_count=None if low==round(SPACING_MM*1000) else len(pack(high)),
                nearest_pair_mm=[list(q) for q in nearest[1:]] if nearest else None,
                minimum_mm=nearest[0] if nearest else None)


def validate_points(points, exceptions=(), *, diagnostic_pairs=()):
    """Replay each supplement. Callers separately verify archival diagnostic pairs."""
    unique = sorted(set(map(_point, points)))
    allowed = {tuple(sorted((_point(a),_point(b)))) for a,b in diagnostic_pairs}
    for record in exceptions:
        if record.get("schema") == "rectangle-coverage-v2":
            from .rectangular_coverage import cover_rectangle
            check = cover_rectangle(record["rect_mm"], record["before_mm"])
        else:
            check = fill_sparse_side(record["rect_mm"], record["side"], record["before_mm"])
        if check != record:
            raise ValueError("Inconsistent sparse-side evidence")
        old = list(map(_point,check["before_mm"]))
        for new in map(_point,check["new_mm"]):
            for prev in old:
                if dist(prev,new) < SPACING_MM:
                    allowed.add(tuple(sorted((prev,new))))
            old.append(new)
    minimum = None
    for a,b in combinations(unique,2):
        d = dist(a,b)
        if d < SPACING_MM and (a,b) not in allowed:
            raise ValueError(f"Test positions {a}, {b} separated by {d:g} mm")
        minimum = min(d,minimum) if minimum is not None else d
    return minimum


def _rect(rect):
    a, b, c, d = rect
    if not all(map(isfinite, rect)) or not (a < c and b < d):
        raise ValueError("Expected a positive area [xmin, ymin, xmax, ymax]")
    return a, b, c, d


def sample_points(rect, priority=(), used=()):
    """Keep previous positions as obstacles even after moving a side.

    Try regular and staggered rows in both directions. Score distinct covered
    sides, corners, presence of interior coverage, then number of positions.
    Priority is resolved in caller order before trying the alternative grids.
    """
    a, b, c, d = _rect(rect)
    prior = sorted(set(map(_point, used)))
    validate_points(prior)

    def inside(p):
        return a <= p[0] <= c and b <= p[1] <= d

    def add(points, p):
        if inside(p) and all(dist(q, p) >= SPACING_MM for q in points):
            points.append(p)

    corners = [(a,b), (c,d), (a,d), (c,b)]
    for p in map(_point, priority):
        if not inside(p):
            raise ValueError(f"Priority point {p} outside rectangle")
        add(prior, p)
    for p in corners:
        add(prior, p)

    def axis(x, y, n):
        return [x + (y-x)*i/n for i in range(n)] + [y]

    def score(points):
        sides = {j for p in points for j, t in enumerate(rect) if p[j % 2] == t}
        return len(sides), sum(p in corners for p in points), any(
            a < x < c and b < y < d for x,y in points), len(points)

    best = []
    for flip in (False, True):
        x, y, X, Y = (b,a,d,c) if flip else (a,b,c,d)
        count = max(1, floor((X-x)/SPACING_MM))
        rows = max(1, floor((Y-y)/SPACING_MM))
        for n in sorted({count, max(1,count-1)}, reverse=True):
            xs, ys = axis(x,X,n), axis(y,Y,rows)
            m = [(u+v)/2 for u,v in zip(xs,xs[1:])]
            h = [(u+v)/2 for u,v in zip(ys,ys[1:])]
            pts = prior.copy()
            for u,v in [*product(xs,ys), *product(m,h), *product(m,ys), *product(xs,h)]:
                add(pts, (v,u) if flip else (u,v))
            subset = [p for p in pts if inside(p)]
            if score(subset) > score(best):
                best = subset
    return sorted(best)


def area_product(rects):
    return prod((x1-x0)*(y1-y0) for x0,y0,x1,y1 in map(_rect,rects.values()))


def outward(rects, name, side, delta=1):
    trial = {k:list(r) for k,r in rects.items()}
    trial[name][side] += (-delta if side < 2 else delta)
    return trial


def joint_expand(rects, check, steps=(10,5,1)):
    """Greedy feasible lower bound. Not by itself a global optimum proof."""
    cur = {k:list(_rect(r)) for k,r in rects.items()}
    if not cur or not check(cur):
        raise ValueError("Invalid joint seed")
    for step in steps:
        if not isfinite(step) or step <= 0:
            raise ValueError("Invalid increment")
        while True:
            candidates = (outward(cur, name, side, step)
                          for name, side in product(cur, range(4)))
            winner = max((r for r in candidates if check(r)), key=area_product, default=None)
            if winner is None:
                break
            cur = winner
    return cur


def judge(rows):
    """One P/F/U per planned distinct case on ONE backend; only the vote gate."""
    rows = list(rows)
    if any(x not in ("P","F","U") for x in rows):
        raise ValueError("Unknown vote")
    p, f, u = (rows.count(x) for x in "PFU")
    n = len(rows)
    return dict(N=n, P=p, F=f, U=u, threshold=n, passed=bool(n and p==n and not f and not u))


def historical_judge(rows):
    """Reproduce archived tallies only. Never authorizes a new boundary."""
    counts = judge(rows)
    n = counts["N"]
    threshold = (2*n+2)//3
    return dict(counts, threshold=threshold, passed=bool(n and not counts["U"] and counts["P"]>=threshold))


def paired_report(groups, cases, receipts, spacing_exceptions=None, *, historical=False):
    """Validate a frozen manifest. Missing, stale or unpaired evidence never passes.

    cases maps case ID to a digest binding layout, predecessor, policy and budget.
    Each group maps IDs to the active object's distinct XY coordinates (mm).
    A row is {case, digest, backend, native_success, hard_ok, handoff_ok, valid}.
    """
    by_id = {}
    union = set()
    for gid,group in groups.items():
        if historical:
            from .rectangular_extension import validate_extension
            validate_extension(group.values(), (spacing_exceptions or {}).get(gid, ()))
        if not group:
            raise ValueError("Empty group")
        if len(set(map(_point, group.values()))) != len(group):
            raise ValueError("Repeated XY in a group")
        union.update(group)
    if union != set(cases) or not all(cases.values()):
        raise ValueError("Cases and group references disagree")
    for row in receipts:
        cid, backend = row["case"], row["backend"]
        key = cid, backend
        if key in by_id or cid not in cases or backend not in BACKENDS:
            raise ValueError(f"Duplicate or unregistered row {key}")
        if row.get("digest") != cases[cid]:
            raise ValueError(f"Stale row {key}")
        by_id[key] = row

    def vote(cid, backend):
        r = by_id.get((cid,backend), {})
        if r.get("valid") is not True or any(type(r.get(k)) is not bool for k in
                                              ("native_success","hard_ok","handoff_ok")):
            return "U"
        return "P" if r["native_success"] and r["hard_ok"] else "F"

    report = {}
    for name, group in groups.items():
        votes = {b:[vote(cid,b) for cid in group] for b in BACKENDS}
        pairs = list(zip(*votes.values()))
        stats = {b:(historical_judge if historical else judge)(v) for b,v in votes.items()}
        blocked = sorted((cid,b) for cid in group for b in BACKENDS
                         if (cid,b) in by_id and (by_id[cid,b].get("hard_ok") is False
                         or by_id[cid,b].get("handoff_ok") is False))
        report[name] = dict(**stats, both=pairs.count(("P","P")), cpu_only=pairs.count(("P","F")),
                            cuda_only=pairs.count(("F","P")), both_failed=pairs.count(("F","F")),
                            blocked=blocked, passed=all(s["passed"] for s in stats.values()) and not blocked)
    return dict(groups=report, passed=bool(report) and all(s["passed"] for s in report.values()))
