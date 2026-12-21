"""Continue a campaign without moving any reserved or measured point."""
from math import ceil, floor, dist

from .rectangular_audit import _point, validate_points
from .rectangular_coverage import (
    SIDES, MAX_GAP_MM, SPACING_MM, U, _available, _intersect, _join, _side,
    cover_rectangle, side_report,
)

SCHEMA = "rectangle-coverage-v3"


def fill_gap(points,axis,fixed,a,b):
    """Maximise separation over every insertion count. Equal spacing breaks ties.

    For each test radius, propagate reachable positions from the low end.
    A layer is one contact with the edge grid. Stop at the first layer that
    reaches the opposite end. Thus the number of added points is minimised
    only after the largest possible radius is fixed.
    """
    cap=round(SPACING_MM*U)
    maxstep=round(MAX_GAP_MM*U)
    if b-a<=MAX_GAP_MM+1e-9:
        return [],SPACING_MM
    left,right=a*U,b*U
    def feasible(d,n=None,error=None):
        free=_available(points,axis,fixed,floor(left)+1,ceil(right)-1,d)
        last=[(ceil(right-maxstep-1e-7),floor(right-d+1e-7))]
        band=[(ceil(left+d-1e-7),floor(left+maxstep+1e-7))]
        path=[]
        while band:
            row=_intersect(free,band)
            if n is not None:
                target=left+(right-left)*(len(path)+1)/(n+1)
                row=_intersect(row,[(ceil(target-error-1e-7),floor(target+error+1e-7))])
            if not row:
                return []
            path.append(row)
            if n is None or len(path)==n:
                finish=_intersect(row,last)
                if finish:
                    path[-1]=finish
                    return path
                if n is not None:
                    return []
            band=_join([(x+d,y+maxstep) for x,y in row if x+d<right])
        return []

    low,upper=0,cap+1
    if feasible(cap):
        low=cap
    while low+1<upper:
        mid=(low+upper)//2
        if feasible(mid):
            low=mid
        else:
            upper=mid
    if not low:
        raise ValueError("Distinct lattice positions unavailable")
    n=len(feasible(low))
    bad,good=-1,ceil(right-left)
    while bad+1<good:
        m=(bad+good)//2
        if feasible(low,n,m):
            good=m
        else:
            bad=m
    path=feasible(low,n,good)
    chosen=[]
    for j in reversed(range(n)):
        region=path[j]
        if chosen:
            region=_intersect(region,[(chosen[-1]-maxstep,chosen[-1]-low)])
        ideal=left+(right-left)*(j+1)/(n+1)
        chosen.append(min((max(x,min(y,round(ideal))) for x,y in region),
                          key=lambda k:(abs(k-ideal),k)))
    return [v/U for v in reversed(chosen)],low/U


def extend_rectangle(rect,used):
    """Place corners, then middles. Solve every remaining span with free count."""
    base=cover_rectangle(rect,used)
    changes=[r for r in base["changes"] if r["reason"]!="gap"]
    old=list(map(_point,base["before_mm"]))
    for r in changes:
        old.append(_point(r["point_mm"]))
    spans=[]
    for i,side in enumerate(SIDES):
        axis,t=i%2,1-i%2
        coords=[p[t] for p in _side(rect,old,i)[2]]
        for a,b in zip(coords,coords[1:]):
            values,d=fill_gap(old,axis,rect[i],a,b)
            if not values:
                continue
            spans.append(dict(side=side,ends_mm=[a,b],count=len(values),threshold_mm=d,
                              next_infeasible_mm=round(d+.001,3) if d<SPACING_MM else None))
            for k in values:
                p=(k,rect[i]) if axis else (rect[i],k)
                nearest=min(dist(p,q) for q in old)
                if nearest<d-1e-9:
                    raise ValueError("Unreproducible local spacing")
                changes.append(dict(point_mm=list(p),reason="gap",side=side,threshold_mm=d,
                                    nearest_mm=nearest))
                old.append(p)
    start=len(base["before_mm"])
    pairs=[dict(new_mm=list(p),other_mm=list(q),distance_mm=dist(p,q))
           for j,p in enumerate(old[start:],start) for q in old[:j] if dist(p,q)<SPACING_MM]
    current=[list(p) for p in old if all(rect[k]<=p[k]<=rect[k+2] for k in (0,1))]
    sides=side_report(rect,current)
    if any(v["endpoints"]!=2 or not v["middle"] or v["max_gap_mm"]>MAX_GAP_MM+1e-9
           for v in sides.values()):
        raise ValueError("Empty corner, middle or span")
    return dict(base,schema=SCHEMA,changes=changes,spans=spans,relaxed_pairs=pairs,
                current_mm=current,new_mm=list(map(list,old[start:])),sides=sides)


def validate_extension(points, exceptions=(), *, diagnostic_pairs=()):
    old=[]
    pairs=list(diagnostic_pairs)
    for record in exceptions:
        if record.get("schema")!=SCHEMA:
            old.append(record)
            continue
        checked=extend_rectangle(record["rect_mm"],record["before_mm"])
        if checked!=record:
            raise ValueError("Changed extension certificate")
        pairs.extend((r["new_mm"],r["other_mm"]) for r in checked["relaxed_pairs"])
    return validate_points(points,old,diagnostic_pairs=pairs)


def boundary_evidence(rect, registered, matched):
    """Gate geometry only. A paired failure covers XY but stays a failed vote."""
    planned=set(map(_point,registered))
    actual=planned & set(map(_point,matched))
    sides=side_report(rect,actual)
    corners=sum(v["endpoints"] for v in sides.values())//2
    complete=all(v["middle"] and v["endpoints"]==2 and v["max_gap_mm"]<=MAX_GAP_MM+1e-9
                 for v in sides.values())
    return dict(paired_xy=len(actual),missing_mm=list(map(list,sorted(planned-actual))),
                sides=sides,corners=corners,complete=complete and actual==planned)


def paired_report(groups,cases,receipts,spacing_exceptions=None):
    """Validate mixed generations of spacing records and score per backend."""
    from .rectangular_audit import BACKENDS, judge, paired_report as earlier
    exceptions=spacing_exceptions or {}
    if not any(r.get("schema")==SCHEMA for rows in exceptions.values() for r in rows):
        return earlier(groups,cases,receipts,exceptions)
    if not all(cases.values()) or set(cases)!=set().union(*(set(g) for g in groups.values())):
        raise ValueError("Unregistered or missing group members")
    readings={}
    for row in receipts:
        cid,b=row["case"],row["backend"]
        if (cid,b) in readings or b not in BACKENDS or cid not in cases or row.get("digest")!=cases[cid]:
            raise ValueError("Duplicate, stale or unknown receipt")
        readings[cid,b]=row
    def vote(cid,b):
        r=readings.get((cid,b),{})
        if r.get("valid") is not True or any(type(r.get(k)) is not bool
                for k in ("native_success","hard_ok","handoff_ok")):
            return "U"
        return "P" if r["native_success"] and r["hard_ok"] and r["handoff_ok"] else "F"
    answer={}
    for name,group in groups.items():
        validate_extension(group.values(),exceptions.get(name,()))
        if not group or len(set(map(_point,group.values())))!=len(group):
            raise ValueError("Missing or repeated group coordinate")
        rows={b:[vote(c,b) for c in group] for b in BACKENDS}
        pairs=list(zip(*rows.values()))
        stats={b:judge(v) for b,v in rows.items()}
        blocked=sorted((c,b) for c in group for b in BACKENDS
                       if any(readings.get((c,b),{}).get(k) is False for k in ("hard_ok","handoff_ok")))
        answer[name]=dict(**stats,both=pairs.count(("P","P")),cpu_only=pairs.count(("P","F")),
                          cuda_only=pairs.count(("F","P")),both_failed=pairs.count(("F","F")),
                          blocked=blocked,passed=not blocked and all(v["passed"] for v in stats.values()))
    return dict(groups=answer,passed=bool(answer) and all(v["passed"] for v in answer.values()))
