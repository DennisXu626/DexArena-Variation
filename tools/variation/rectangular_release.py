"""Verify a frozen manifest, its independent CPU/CUDA votes and the side history.

Family adapters supply world XY in millimetres and the complete orientation,
state, predecessor policy and other fixed conditions. Receipts are normalized
from the raw family traces. A digest is an identity check, not a physical test.
"""
from collections import Counter
from hashlib import sha256
import json
from itertools import combinations
from math import dist, isfinite
from .rectangular_short import design, unique_points

from .rectangular_audit import BACKENDS, EDGE_STEP_MM, GAP_MM, area_product
from .rectangular_extension import paired_report, validate_extension as validate_points

SIDES = ("xmin", "ymin", "xmax", "ymax")


def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def signature(case):
    """The swept object's XY is the only field that varies within a group."""
    active = case["active"]
    fixed = dict(case["conditions"])
    for key in ("family", "stage", "seed", "predecessor", "controller", "budget"):
        if key not in fixed:
            raise ValueError("Missing condition: " + key)
    if not isinstance(fixed["budget"], int) or fixed["budget"] <= 0:
        raise ValueError("Missing action budget")
    layout = {k:dict(v) for k,v in case["layout"].items()}
    del layout[active]["xy_mm"]
    return digest([active, layout, fixed])


def nearest(points):
    return min((dist(a,b) for a,b in combinations(set(map(tuple,points)),2)),default=None)


def registry(cases, groups, history, rectangles, spacing_exceptions=None, *,
             historical=False, quarter_points=False, special_groups=()):
    """Use frozen fractional positions. History only contributes to the archival audit."""
    special = set(special_groups)
    if special - set(groups) or (not historical and (not cases or not groups)):
        raise ValueError("Empty plan or unknown special group")
    area_product(rectangles)
    pool = {obj:list(history.get(obj, ())) if historical else [] for obj in rectangles}
    if set(history)-set(rectangles):
        raise ValueError("Unknown object in test history")
    identities, coords, seen = {}, {}, {}
    for cid,c in cases.items():
        if set(c["layout"]) != set(rectangles):
            raise ValueError("Incomplete layout " + cid)
        for name,obj in c["layout"].items():
            x,y = obj["xy_mm"]
            a,b,A,B = rectangles[name]
            if not (a <= x <= A and b <= y <= B):
                raise ValueError("Outside candidate " + cid)
            if historical or name == c["active"]:
                pool[name].append((x,y))
        identities[cid] = signature(c)
        coords[cid] = tuple(c["layout"][c["active"]]["xy_mm"])
        key = identities[cid],coords[cid]
        if key in seen:
            raise ValueError(f"Duplicate condition: {cid} and {seen[key]}")
        seen[key] = cid
    normalized = {}
    for gid,ids in groups.items():
        if len(set(ids)) != len(ids) or len({identities[c] for c in ids}) != 1:
            raise ValueError("Empty, repeated or mixed group " + gid)
        normalized[gid] = {c:coords[c] for c in ids}
        if not historical:
            role = cases[next(iter(ids))]["active"]
            edges = design(rectangles[role], quarter_points=quarter_points)
            actual = sorted(list(v) for v in normalized[gid].values())
            labels = set(gid.split("/")) & set(edges)
            allowed = [pts for side,pts in edges.items() if not labels or side in labels]
            if gid in special:
                if len(actual) != 1 or not any(actual[0] in pts for pts in allowed):
                    raise ValueError("Unselected singleton " + gid)
            elif actual not in allowed:
                raise ValueError("Expected the complete frozen edge " + gid)
    if set().union(*normalized.values()) != set(cases):
        raise ValueError("Unassigned case")
    if not historical:
        return normalized, {k:nearest(v) for k,v in pool.items()}
    return normalized, {k:validate_points(v, (spacing_exceptions or {}).get(k, ())) for k,v in pool.items()}


def score(manifest, rows, *, historical=False):
    cases = manifest["cases"]
    exceptions = manifest.get("spacing_exceptions", {})
    groups, spacing = registry(cases, manifest["groups"], manifest.get("history", {}),
                               manifest["rectangles"], exceptions, historical=historical,
                               quarter_points=manifest.get("quarter_points", False),
                               special_groups=manifest.get("special_groups", ()))
    frozen = manifest["inputs"]
    if not all(frozen.get(k) for k in ("task", "assets", "policy", "control_mode")):
        raise ValueError("Unversioned run")
    hashes = {k:digest([frozen,v]) for k,v in cases.items()}
    normalized = []
    for row in rows:
        r = dict(row)
        d = r.get("min_gap_mm")
        if (not isinstance(d,(int,float)) or not isfinite(d) or not r.get("trace_sha256")
                or r.get("all_substeps") is not True or r.get("initial_readback") is not True
                or r.get("predecessor_valid") is not True):
            r["valid"] = False
        elif d < GAP_MM or r.get("unexpected_contact") is True:
            r["hard_ok"] = False
        elif r.get("unexpected_contact") is not False:
            r["valid"] = False
        normalized.append(r)
    by_group = {gid:exceptions.get(cases[next(iter(ids))]["active"], ()) for gid,ids in groups.items()}
    from .rectangular_audit import paired_report as audit_rows
    report = audit_rows(groups, hashes, normalized, by_group, historical=historical)
    for gid,ids in groups.items():
        for backend in BACKENDS:
            report["groups"][gid][backend]["native_success"] = sum(
                r.get("native_success") is True and r.get("valid") is True for r in normalized
                if r["backend"] == backend and r["case"] in ids)
    return dict(report, spacing_mm=spacing, manifest_sha256=digest(manifest))


def require_layout(rectangles, points):
    """Validate all supplied centres, including passive neighbours, in world mm."""
    if not rectangles or not points or set(points) - set(rectangles):
        raise ValueError("Missing layout or unknown object")
    area_product(rectangles)
    for name, xy in points.items():
        box = rectangles[name]
        if len(xy) != 2 or not all(type(q) in (int, float) and isfinite(q) and
                                   box[i] <= q <= box[i+2] for i, q in enumerate(xy)):
            raise ValueError("Outside candidate " + name)
    return True


def candidate_rectangles(original, records, *, expected_counts=None):
    replay = side_history(original, records, {})
    if expected_counts is not None and (replay["counts"] != expected_counts or
                                        any(type(n) is not int for n in expected_counts.values())):
        raise ValueError("Approved side count changed")
    return replay["rectangles"]


def require_candidate(original, records, registered, *, expected_counts=None):
    boxes = candidate_rectangles(original, records, expected_counts=expected_counts)
    if boxes != {k:list(v) for k,v in registered.items()}:
        raise ValueError("Registration differs from approved candidate")
    return boxes


def _audit_repairs(record, old_edge, new_edge, number):
    """Recompute the failure and comparison for each method, regardless of order."""
    trigger = record["trigger"]
    if trigger not in ("group", "singleton", "long"):
        raise ValueError("Unsupported trigger")
    if trigger == "singleton" and not record.get("preregistered"):
        raise ValueError("No preregistered singleton")
    if trigger == "long" and not record.get("continuous_predecessor"):
        raise ValueError("Missing continuous predecessor")
    if record.get("approved") is not True or not record.get("approval_id"):
        raise ValueError("Not an approved change")
    methods = record["repairs"]
    if len(methods) < (2 if number >= 6 else 1):
        raise ValueError("Not enough repairs")
    for field in ("method", "policy_sha256", "change", "mechanism"):
        values = {a.get(field, "").strip().casefold() for a in methods}
        if "" in values or len(values) != len(methods):
            raise ValueError("Duplicate or missing method evidence " + field)
    budget = record.get("budget")
    if type(budget) is not int or budget <= 0 or not record.get("group_sha256"):
        raise ValueError("Missing group identity or budget")
    bad = record["failed_xy"]
    traces = {}
    for attempt in methods:
        if (attempt.get("group_sha256") != record["group_sha256"] or
                attempt.get("budget") != budget or not attempt.get("cause") or
                attempt["cause"] != record["cause"]):
            raise ValueError("Mismatched repair")
        blocked = set()
        for backend in BACKENDS:
            obs = attempt.get(backend, {})

            def sample(row, xy):
                trace = row.get("trace")
                if (not trace or row.get("xy") != xy or row.get("vote") not in ("P", "F")
                        or row.get("policy_sha256") != attempt["policy_sha256"]
                        or row.get("budget") != budget or row.get("backend") != backend
                        or row.get("condition") != record["matched_conditions"]
                        or row.get("reviewed") is not True or row.get("unresolved") != []
                        or (trigger == "long" and row.get("chain") != record["continuous_predecessor"])
                        or (row["vote"] == "P" and row.get("eligible") is not True)):
                    raise ValueError("Unresolved or mismatched evidence")
                if traces.setdefault(trace, row) != row:
                    raise ValueError("Trace reused for a different input")
                if row["vote"] == "F" and (row.get("event") != record["failure_event"]
                        or row.get("cause") != record["cause"] or not row.get("first_step")):
                    raise ValueError("Unrelated failure")
                return row

            def scan(rows, edge):
                if len(rows) != len(edge):
                    raise ValueError("Missing test points")
                index = {tuple(row["xy"]):row for row in rows}
                if set(index) != set(map(tuple, edge)):
                    raise ValueError("Mismatch in edge coverage")
                return [sample(index[tuple(xy)], xy) for xy in edge]

            outer = scan(obs.get("outer", []), old_edge if trigger == "group" else [bad])
            inside = sample(obs.get("inward", {}), record["control_xy"])
            candidates = scan(obs.get("candidate", []), new_edge)
            failures = [r for r in outer if r["vote"] == "F"]
            if not failures:
                continue
            blocked.add(backend)
            failed = next((r for r in failures if r["xy"] == bad), None)
            repeat = sample(obs.get("repeat", {}), bad)
            if not failed or repeat["vote"] != "F" or repeat["trace"] == failed["trace"]:
                raise ValueError("Failed point or independent reproduction missing")
            probe = next(r for r in candidates if r["xy"] == record["new_edge_xy"])
            inward_repeat = sample(obs.get("inward_repeat", {}), record["control_xy"])
            if inward_repeat["trace"] == inside["trace"]:
                raise ValueError("Missing repeated inward evidence")
            for test in (inside, inward_repeat, probe):
                if test["vote"] == "P":
                    continue
                if (not record.get("preregistered_error_metric") or
                        not all(isfinite(m.get("error", float("inf"))) for m in (test, failed, repeat)) or
                        not 0 <= test["error"] < min(failed["error"], repeat["error"])):
                    raise ValueError("No event-specific inward improvement")
        if not blocked:
            raise ValueError("A repair passed the original threshold")


def side_history(initial, records, history, spacing_exceptions=None, *, quarter_points=False):
    """Replay, never reset, the per-side count. Only approved changes enter it.

    Each repair refers to the same frozen group. Its votes must come from score().
    An independent family review supplies the attribution and evidence references.
    The arithmetic check cannot establish physical attribution on its own.
    """
    boxes = {k:list(v) for k,v in initial.items()}
    area_product(boxes)
    counts = Counter()
    sites = {k:list(history.get(k,())) for k in boxes}
    approvals = set()
    for r in records:
        if r.get("approval_id") in approvals:
            raise ValueError("Duplicate approval")
        approvals.add(r.get("approval_id"))
        name, side = r["object"], r["side"]
        j = SIDES.index(side)
        key = name + "/" + side
        number = counts[key]+1
        box = boxes[name]
        if r["before"] != box or r["number"] != number:
            raise ValueError("Non-contiguous history " + key)
        target = box.copy()
        inward = 1 if j<2 else -1
        target[j] += inward*EDGE_STEP_MM
        if target != r["after"]:
            raise ValueError("Expected exactly one 5 mm change")
        bad, control, probe = r["failed_xy"],r["control_xy"],r["new_edge_xy"]
        axis = j%2
        if (bad[axis] != box[j] or probe[axis] != target[j] or
                (control[axis]-bad[axis])*inward <= 0 or control[1-axis] != bad[1-axis] or
                (r['trigger'] != 'long' and probe[1-axis] != bad[1-axis])):
            raise ValueError("Not a matched inward comparison")
        for xy,rect in ((bad,box),(control,target),(probe,target)):
            if not all(rect[i] <= xy[i] <= rect[i+2] for i in (0,1)):
                raise ValueError("Point outside corresponding rectangle")
        old_edge = design(box, quarter_points=quarter_points)[side]
        new_edge = design(target, quarter_points=quarter_points)[side]
        if list(probe) not in new_edge or (r["trigger"] != "long" and list(bad) not in old_edge):
            raise ValueError("A deferred location cannot authorize a boundary change")
        sites[name].extend([bad,control,probe])
        if not all(r.get(k) for k in ("failure_event","cause_evidence","matched_conditions",
                                       "affected_groups","new_edge_evidence","downstream_review")):
            raise ValueError("Incomplete boundary attribution")
        _audit_repairs(r, old_edge, new_edge, number)
        counts[key] = number
        boxes[name] = target
        area_product(boxes)
    return dict(rectangles=boxes, counts={f"{k}/{s}":counts[f"{k}/{s}"] for k in boxes for s in SIDES},
                nearest_mm={k:nearest(v) for k,v in sites.items()},
                selected_mm={k:unique_points(v, quarter_points=quarter_points) for k,v in boxes.items()})


def long_gate(layouts, rows, *, require_media=False, **evidence):
    """Reject summary-only rows. Physical and final release are separate."""
    from .rectangular_long import evaluate
    try:
        result = evaluate(layouts, rows, **evidence)
    except (KeyError, IndexError, OSError, ValueError, TypeError, AssertionError):
        return False
    return result["deliverable" if require_media else "physical"]
