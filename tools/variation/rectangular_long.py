"""Validate one preregistration and the raw cold episodes before reviewing media.

Family readers decode native evidence, including the actual event and support
readbacks. This module verifies the shared fields and recomputes coverage.
"""
from hashlib import sha256
from pathlib import Path
import json
import math
import numpy as np

from .display_camera import camera_spec
from .rectangular_audit import BACKENDS, GAP_MM


def _check(value, reason):
    if not value:
        raise ValueError(reason)


def _hash(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def _file(link, root):
    path = (root / link["path"]).resolve(strict=True)
    _check(path.is_relative_to(root) and path.is_file(), "Invalid evidence path")
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda:stream.read(1<<20),b""):
            digest.update(chunk)
    _check(digest.hexdigest()==link["sha256"], "Evidence digest changed")
    return path


def _numbers(values):
    data = np.asarray(values)
    _check(data.dtype.kind in "iuf" and data.size and np.isfinite(data).all(), "Invalid numeric readback")
    return data


def _points(poses):
    # Only physical state identifies a layout. IDs, runs, file names and seeds
    # are not passed to the identity calculation.
    values = []
    for key, pose in sorted(poses.items()):
        xyz = _numbers(pose["xyz_mm"])
        q = _numbers(pose["wxyz"])
        _check(xyz.shape==(3,) and q.shape==(4,) and abs(np.linalg.norm(q)-1)<1e-6, "Invalid pose")
        q = q / np.linalg.norm(q)
        if q[np.argmax(abs(q))]<0:
            q=-q
        local = pose["local"]
        _check(isinstance(local,dict), "Missing local configuration")
        values.append((key, tuple(xyz.round(6)),tuple(q.round(9)),tuple(
            (k,tuple(_numbers(v).astype(float).round(8).reshape(-1))) for k,v in sorted(local.items()))))
    _check(values, "Empty layout")
    return tuple(values)


def _matches(measured, nominal):
    a,b = _points(measured), _points(nominal)
    _check(len(a)==len(b), "Missing object")
    for (ka,xa,qa,la),(kb,xb,qb,lb) in zip(a,b):
        _check(ka==kb and la==lb and np.allclose(xa,xb,rtol=0,atol=.01)
               and abs(np.dot(qa,qb))>=1-1e-7, "Initial pose differs from request")


def _risk(spec, data, sections):
    # A family reader supplies the series computed from physical readbacks,
    # including units and the control-step index of each sample.
    observed = {}
    _check(spec["metrics"] and spec["basis"] and spec["risk"], "Missing preregistered risk")
    for test in spec["metrics"]:
        key = test["signal"]
        sample = data["metrics"][key]
        _check(test["unit"] and sample["unit"]==test["unit"], "Wrong risk unit")
        start, stop = sections[test["phase"]]
        values = _numbers(sample["values"])
        steps = _numbers(sample["steps"])
        _check(values.ndim==1 and values.shape==steps.shape and (np.diff(steps)>0).all()
               and steps.dtype.kind in "iu", "Missing measurement steps")
        subset = values[(steps>=start)&(steps<=stop)]
        _check(len(subset), "No reading at the specified phase")
        value = float({"min":np.min,"max":np.max,"last":lambda x:x[-1]}[test["statistic"]](subset))
        limit = float(test["limit"])
        nominal = float(test["nominal"])
        _check(math.isfinite(limit) and math.isfinite(nominal), "Missing nominal reference")
        ok = {"at_least":value>=limit,"at_most":value<=limit,
              "deviation":abs(value-nominal)>=limit>0}[test["test"]]
        observed[key] = dict(value=value,unit=test["unit"],met=ok)
        _check(ok, "Risk not reproduced: " + key)
    return observed


def _episode(cid, spec, row, root, reader):
    dev = row["backend"]
    receipt = json.loads(_file(row["receipt"],root).read_bytes())
    _check(receipt["registration_sha256"]==_hash(spec) and receipt["case"]==cid
           and receipt["backend"]==dev and receipt["seed"]==spec["seed"]
           and receipt["run"] and receipt["run"]==row["run"]
           and receipt["tree"]==spec["tree"] and receipt["tree"]
           and receipt["policy_sha256"]==spec["policy"]["sha256"]
           and receipt["range_sha256"]==spec["range_sha256"]
           and receipt["reset_count"]==1 and receipt["stop"]=="native_success"
           and receipt["budget"]==spec["budget"], "Unmatched run or control version")
    paths = {k:_file(receipt[k],root) for k in ("trace","actions","initial","physics")}
    policy = _file(spec["policy"],root)
    _check(spec["mode"] in ("open_loop","feedback"), "Unknown control type")
    data = reader(paths, receipt, spec, policy)
    _matches(data["poses"],spec["poses"])
    commands = _numbers(data["commands"])
    steps = len(commands)
    _check(commands.ndim==2 and commands.shape[1]%2==0 and steps==receipt["steps"]
           and 0<steps<=spec["budget"] and len(data["expected"])>=steps
           and np.array_equal(commands,_numbers(data["expected"])[:steps]),
           "Actual commands differ from policy replay")
    if spec["mode"]=="open_loop":
        with policy.open("rb") as stream:
            planned = np.load(stream,allow_pickle=False)
        _check(np.array_equal(commands,planned[:steps]), "Wrong open-loop control")
    else:
        _check(np.array_equal(_numbers(data["feedback_inputs"]),_numbers(data["state"])[:-1]),
               "Feedback is not based on the previous state")
    _check(np.array_equal(data["steps"],np.arange(1,steps+1)) and
           np.array_equal(data["resets"],[0]) and not np.any(data["state_writes"]),
           "Interrupted or edited episode")
    for key in ("state","targets","qpos","qvel","objects","mechanisms"):
        stream = _numbers(data[key])
        _check(stream.ndim==2 and len(stream)==steps+1 and
               np.array_equal(stream[0],data["initial"][key]) and
               np.array_equal(stream[:-1],data["before"][key]), "Broken continuity in "+key)
    _check(np.array_equal(data["native_success"],np.arange(1,steps+1)==steps)
           and receipt["native_success"] is True and data["support_ok"] is True,
           "Native stop or final support failed")
    sections = {}
    end = 0
    phases = spec["phases"]
    _check(len(data["phases"])==len(phases)>=2 and
           {p["hand"] for p in phases}=={"left","right"}, "Incomplete bimanual stages")
    for phase, actual in zip(phases,data["phases"]):
        name = phase["name"]
        start, stop = actual["first"], actual["last"]
        _check(name not in sections and name==actual["name"] and
               phase["hand"]==actual["hand"] and start==end+1 and start<=stop<=steps
               and start<=actual["event_step"]<=stop and actual["event"]==phase["event"]
               and start<=actual["contact_step"]<=stop, "Wrong stage, hand, event or contact")
        sections[name]=(start,stop)
        end=stop
    _check(end==steps and len(data["handoffs"])==len(phases)-1, "Missing handoff")
    for entry,(_,last) in zip(data["handoffs"],list(sections.values())[:-1]):
        _check(entry["step"]==last and entry["qualified"] is True,
               "Unqualified handoff")
        for key in ("qpos","qvel","targets","objects","mechanisms"):
            _check(np.array_equal(entry["release"][key],data[key][last])
                   and np.array_equal(entry["receive"][key],data[key][last]),
                   "Interrupted handoff state")
    n = steps*spec["substeps"]
    _check(n>=steps and np.array_equal(data["ticks"],np.arange(1,n+1)), "Missing physical substeps")
    gap = _numbers(data["free_gap_mm"])
    _check(gap.shape==(n,) and gap.min()>=GAP_MM, "Object clearance below limit")
    for key in ("inter_arm","table","non_target","held_object"):
        impulses = _numbers(data["unexpected_impulses"][key])
        _check(impulses.shape==(n,) and not impulses.any(), "Unexpected contact: "+key)
    _check(not data["unresolved"] and not data["forbidden_contacts"], "Unresolved contact")
    measures = _risk(spec, data, sections)
    return dict(run=row["run"],case=cid,backend=dev,risks=measures,steps=steps,
                minimum_gap_mm=float(gap.min()),actions=receipt["actions"]["sha256"],
                trace=receipt["trace"]["sha256"],frames=receipt.get("frames",{}),
                receipt_sha256=row["receipt"]["sha256"])

def _media(entry, episodes, root):
    kind = entry["kind"]
    _check(kind in ("video","still"), "Unsupported media")
    ep = episodes[entry["case"],entry["backend"]]
    for key in ("actions","trace","run","receipt_sha256"):
        _check(entry[key]==ep[key], "Media belongs to another run")
    meta = ep["frames"][kind]
    _check(meta["sha256"]==entry["file"]["sha256"] and meta["camera"]==camera_spec(kind),
           "Mismatched video or camera")
    path = _file(entry["file"],root)
    spec = camera_spec(kind)
    size = (spec["width"],spec["height"])
    if kind=="still":
        from PIL import Image
        with Image.open(path) as im:
            _check(im.size==size and im.format=="PNG" and 0<=meta["step"]<=ep["steps"],
                   "Not an original display frame")
            im.verify()
        return
    import cv2
    cap=cv2.VideoCapture(str(path))
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        _check(fps>0 and abs(fps-meta["fps"])<.001 and
               meta["steps"] in (list(range(ep["steps"]+1)),list(range(1,ep["steps"]+1))),
               "Incorrect timebase")
        frames=0
        while True:
            ok,frame=cap.read()
            if not ok:
                break
            _check(frame.shape[:2]==size[::-1], "Incorrect encoded size")
            frames+=1
        _check(frames==len(meta["steps"]) and abs(frames/fps-meta["duration"])<.001,
               "Truncated recording")
        review = json.loads(_file(entry["trial_review"],root).read_bytes())
        _file(review["trial"],root)
        _check(review["camera"]==spec and all(review[key] is True for key in
               ("both_arms","objects","contact","handoff","continuous")), "Missing extreme-layout review")
    finally:
        cap.release()


def evaluate(layouts, rows, *, root, reader, rectangles, range_sha256, media=()):
    """Read every receipt and source. Missing proof blocks that backend only.

    The family reader must derive event, risk, impulse and state arrays from the
    passed files. It also validates local configurations, stop policy, assets,
    sensor identities, feedback and the physically permitted mating pairs.
    """
    from .rectangular_release import require_layout
    root=Path(root).resolve(strict=True)
    _check(callable(reader) and range_sha256 and len(layouts)==4, "Missing family reader or registration")
    seen=set()
    risks=set()
    for spec in layouts.values():
        poses=spec["poses"]
        ident=_points(poses)
        _check(ident not in seen and ident!=_points(spec["nominal_poses"])
               and set(poses)==set(spec["nominal_poses"]) and set(rectangles)<=set(poses)
               and spec["range_sha256"]==range_sha256 and spec["risk"] not in risks
               and spec["formal"] is True and spec["stop"]=="first_native_or_budget",
               "Duplicate, nominal or unregistered risk layout")
        require_layout(rectangles,{k:poses[k]["xyz_mm"][:2] for k in rectangles})
        seen.add(ident)
        risks.add(spec["risk"])
    expected={(cid,dev) for cid in layouts for dev in BACKENDS}
    episodes={}
    failures=[]
    runs=set()
    visited=set()
    for row in rows:
        key=(row["case"],row["backend"])
        _check(key in expected and key not in visited and row["run"] not in runs,
               "Duplicate or unexpected episode")
        visited.add(key)
        runs.add(row["run"])
        try:
            episodes[key]=_episode(key[0],layouts[key[0]],row,root,reader)
        except (OSError,KeyError,ValueError,TypeError,IndexError,AssertionError) as exc:
            failures.append([*key,str(exc)])
    for key in sorted(expected-visited):
        failures.append([*key,"Missing backend"])
    physical=not failures and set(episodes)==expected
    videos=set()
    stills=set()
    errors=[]
    for item in media:
        try:
            _media(item,episodes,root)
            target=videos if item["kind"]=="video" else stills
            _check(item["case"] not in target, "Duplicate selected media")
            target.add(item["case"])
        except (ImportError,OSError,KeyError,TypeError,ValueError,IndexError) as exc:
            errors.append(str(exc))
    complete=not errors and videos==set(layouts) and len(stills)==1
    return dict(physical=physical, media=complete, deliverable=physical and complete,
                counts={dev:sum(b==dev for _,b in episodes) for dev in BACKENDS},
                failures=failures,media_errors=errors,episodes=list(episodes.values()))
