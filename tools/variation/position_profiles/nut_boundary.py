"""Register the finite short-task subset without rewriting historical identities."""
import json
from hashlib import sha256
from pathlib import Path
from ..rectangular_short import design, unique_points, spacing_mm, judge
from .review import evidence_directory
from ..rectangular_release import require_candidate, candidate_rectangles, require_layout


def approved_boxes(root, registered=None):
    proof = root / "screening.json"
    approval = read(Path(__file__).with_name("nut_approved.json"))
    original = read(proof)["world_mm"]
    if approval["certificate_sha256"] != digest(proof) or approval["original_mm"] != original:
        raise ValueError("Unrecognized joint proof")
    if registered is None:
        return candidate_rectangles(original, approval["approved"], expected_counts=approval["counts"])
    return require_candidate(original, approval["approved"], registered, expected_counts=approval["counts"])


def validate_registration(root, plan):
    boxes = approved_boxes(root, {k:v["rect_mm"] for k,v in plan["sites"].items()})
    for cid, record in plan["cases"].items():
        pts = {k:[round(v*1000,9) for v in record["point"][k+"_xy_m"]] for k in boxes
               if k+"_xy_m" in record["point"]}
        require_layout(boxes, pts)
        if pts[record["active"]] not in unique_points(boxes[record["active"]]):
            raise ValueError("Stale boundary point " + cid)
    for gid, members in plan["groups"].items():
        _,obj,side,_,_ = gid.split("/")
        points = [[round(x*1000,9) for x in plan["cases"][cid]["point"][obj+"_xy_m"]] for cid in members]
        if sorted(points)!=design(boxes[obj])[side] or any(members[k]!=xy for k, xy in zip(members, points)):
            raise ValueError("Incorrect candidate group " + gid)
    return boxes


ROOT = evidence_directory("nut_bolt")
ACTIVE = "boundary-plan.json"
def digest(path):
    return sha256(path.read_bytes()).hexdigest()

def read(path):
    return json.loads(path.read_bytes())

def select_plan(root, manifest):
    """Replay old cases by their authentic plan hash, or the current signed subset."""
    for name in (ACTIVE, "plan.json"):
        file = root / name
        if file.exists() and digest(file) == manifest["plan_sha256"]:
            plan = read(file)
            if plan["screen_sha256"] != digest(root / "screening.json"):
                raise ValueError("Changed coarse geometry")
            if name == ACTIVE:
                validate_registration(root, plan)
            return file
    raise ValueError("Unrecognized short registration")

def build(root=ROOT):
    history = root / "plan.json"
    old = read(history)
    geom = read(root / "screening.json")
    if (not geom["grid_optimum_proven"] or geom["gap_mm4"] or geom["failure"]
            or digest(root / "screening.json") != old["screen_sha256"]):
        raise ValueError("Recheck the joint rectangle first")
    cases, groups, fixed, sites, mapping = {}, {}, {}, {}, {}
    earlier = {}
    def identity(case):
        return json.dumps([case[k] for k in ("active", "stages", "seed", "point")],
                          sort_keys=True, allow_nan=False)
    for cid, c in old["cases"].items():
        sig = identity(c)
        if sig in earlier:
            raise ValueError("Duplicate full historical input")
        earlier[sig] = cid
    candidate = approved_boxes(root)
    for role, rect in candidate.items():
        chosen = unique_points(rect)
        edges = design(rect)
        sites[role] = dict(rect_mm=rect, current_mm=chosen, by_edge=edges,
                           nearest_mm=spacing_mm(rect))
        variants = (("anchor", ["PickBolt"]), ("near", ["PickBolt"])) if role == "bolt" else (
            ("fixed", ["SeatNut"]), ("anchor", ["PickBolt", "SeatNut", "TurnNut"]),
            ("near", ["PickBolt", "SeatNut", "TurnNut"]))
        for i, xy in enumerate(chosen):
            sides = [k for k, points in edges.items() if xy in points]
            for yaw in (-30, -15, 0, 15, 30):
                for mode, stages in variants:
                    tested = stages[1:] if len(stages) > 1 else stages
                    labels = [f"{stage}/{role}/{side}/{yaw:+03}/{mode}" for stage in tested for side in sides]
                    neighbours = old["fixed_conditions"][labels[0]]
                    if any(old["fixed_conditions"][g] != neighbours for g in labels):
                        raise ValueError("Inconsistent full condition across shared corner or handoff")
                    point = dict(neighbours)
                    point[role + "_xy_m"] = [v/1000 for v in xy]
                    require_layout(candidate, {k:[round(v*1000,9) for v in point[k+"_xy_m"]]
                                               for k in candidate if k+"_xy_m" in point})
                    item = dict(active=role, stages=stages, seed=717, point=point,
                                reason="precise edge midpoint" if i >= 4 else "corner")
                    prior = earlier.get(identity(item))
                    name = "seat" if mode == "fixed" else role
                    cid = prior or f"{name}-{800+i:03}-{yaw:+03}-{mode}"
                    if not prior and candidate != geom["world_mm"]:
                        cid += "-" + sha256(identity(item).encode()).hexdigest()[:12]
                    if cid in cases or (not prior and cid in old["cases"]):
                        raise ValueError("Identity collision")
                    cases[cid] = old["cases"][prior] if prior else item
                    if prior:
                        mapping[cid] = prior
                    for g in labels:
                        fixed[g] = neighbours
                        groups.setdefault(g, {})[cid] = xy
    for gid, members in groups.items():
        stage, role, side, angle, mode = gid.split("/")
        pts = sites[role]["by_edge"][side]
        if len(members) != 3 or sorted(members.values()) != pts:
            raise ValueError(f"Incomplete edge {gid}")
        groups[gid] = dict(sorted(members.items(), key=lambda pair:pair[1]))
    return dict(scope="three exact positions per edge, unanimous on both backends",
                quarter_points=False, required_fraction=1, threshold=3,
                screen_sha256=old["screen_sha256"], history_sha256=digest(history),
                historical_identities=mapping, deferred_ids=sorted(set(old["cases"]) - set(mapping)),
                long_layouts=old["long_layouts"], required_backends=old["required_backends"],
                sites=sites, cases=cases, groups=groups, fixed_conditions=fixed,
                planned_layouts=len(cases),
                planned_stage_runs_per_backend=sum(len(v["stages"]) for v in cases.values()))

def assess(plan, independent, chains, blockers=None):
    """Evaluate both axes of every shared corner without pooling stages or backends."""
    groups = {}
    for gid, members in plan["groups"].items():
        stage, role, side, _, _ = gid.split("/")
        if sorted(members.values()) != plan["sites"][role]["by_edge"][side]:
            raise ValueError("One or more required positions are absent")
        votes = {}
        for cid in members:
            if len(plan["cases"][cid]["stages"]) > 1:
                votes[cid] = {}
                stages = plan["cases"][cid]["stages"]
                for backend in ("cpu", "cuda"):
                    history = chains.get(cid, {}).get(backend, {}).get("votes", {})
                    upstream = stages[:stages.index(stage)]
                    ready = all(history.get(k) == "P" for k in upstream)
                    votes[cid][backend] = history.get(stage, "U") if ready else "U"
            else:
                votes[cid] = independent.get(cid, {})
        groups[gid] = judge(members, votes, unresolved=(blockers or {}).get(gid, []))
    return groups

if __name__ == "__main__":
    result = build()
    (ROOT / ACTIVE).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(len(result["cases"]), len(result["historical_identities"]), len(result["groups"]),
          result["planned_stage_runs_per_backend"])
