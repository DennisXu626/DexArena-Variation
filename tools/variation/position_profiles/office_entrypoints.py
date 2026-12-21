"""Verify native and registered rectangular resets against the real Office articulations."""
import argparse
from contextlib import closing
from hashlib import sha256
from importlib.metadata import version
import json
import math
from pathlib import Path
import subprocess
import sys
import traceback

import numpy as np


STAGES = ("OpenLaptop", "TypeKeys", "ClickMouse", "Long")
ROLES = ("laptop", "keyboard", "mouse")
ROUTES = ("native", "registered")
SEED = 31217


def sample_request(rectangles, slot, corner, route, stage):
    result = {}
    suffix = "_yaw_offset_deg" if route == "native" else "_yaw_deg"
    for j, (name, rect) in enumerate(rectangles.items()):
        low, high = np.asarray(rect, dtype=float).reshape(2, 2) / 1000.
        xy = np.array([high[0], low[1]]) if (slot + j) % 2 else np.array([low[0], high[1]])
        if not corner:
            xy = low + (.31 if slot % 2 else .64) * (high - low)
        result[name+"_xy_m"] = xy.tolist()
        result[name+suffix] = (7.25, -23.75, 30.)[(j+slot) % 3]
    if stage in ("ClickMouse", "TypeKeys"):
        result["passive_lid_deg"] = (86.25, 97.5)[slot % 2]
    return result


def physics_poses(base, stage, slot):
    if stage == "Long":
        objects = {r: (getattr(base, r), slot) for r in ROLES}
    else:
        active = ROLES[STAGES.index(stage)]
        objects = {active: (getattr(base, active), slot)}
        objects.update({name: (actors[slot], 0) for name, actors in base._workspace_neighbours.devices.items()})
    return {key: obj.pose.raw_pose[i].detach().cpu().double().tolist() for key, (obj, i) in objects.items()}


def compare(row, expected, rectangles):
    errors = {}
    if not row["mouse"][1] < row["laptop"][1] < row["keyboard"][1]:
        raise AssertionError("Actual device centres violate the required lateral order")
    for role, rect in rectangles.items():
        x, y, yaw = expected[role]
        p = row[role]
        angle = math.radians(yaw + (180. if role == "mouse" else 0.))
        ref = np.asarray([math.cos(angle/2), 0., 0., math.sin(angle/2)])
        rotation_error = min(np.linalg.norm(ref - p[3:]), np.linalg.norm(ref + p[3:]))
        delta = float(np.max(np.abs(np.asarray([x,y]) - p[:2])))
        if delta > 2e-6 or rotation_error > 1e-5:
            raise AssertionError(f"{role} expected {[x,y,yaw]}, native pose {p}")
        low, high = np.asarray(rect).reshape(2, 2) / 1000.
        if np.any(np.asarray([x,y]) < low - 2e-8) or np.any(np.asarray([x,y]) > high + 2e-8):
            raise AssertionError(f"Placement leaves {role} rectangle")
        errors[role] = {"max_xy_error_m": delta, "quaternion_error": float(rotation_error)}
    return errors


def state_row(state, i, n, prefix=""):
    import torch
    rows = {}
    for key, value in state.items():
        name = prefix + "/" + str(key)
        if isinstance(value, dict):
            rows.update(state_row(value, i, n, name))
        elif torch.is_tensor(value) and value.ndim and value.shape[0] == n:
            rows[name] = value[i].detach().cpu().contiguous().numpy().copy()
    return rows


def assert_identical(first, other):
    if first.keys() != other.keys() or not first:
        raise AssertionError("Native state field inventory changed")
    changed = [k for k in first if not np.array_equal(first[k], other[k], equal_nan=True)]
    if changed:
        raise AssertionError("Untouched state changed: " + ", ".join(changed))
    return {k: sha256(v.tobytes()).hexdigest() for k,v in first.items()}


def run(backend, stage, route):
    import gymnasium as gym
    from . import office, register
    from .runtime import _windows_material_context
    if sys.platform == "win32":
        _windows_material_context()
    rectangles = office.RECTANGLES
    if not (rectangles["mouse"][3] < rectangles["laptop"][1]
            and rectangles["laptop"][3] < rectangles["keyboard"][1]):
        raise AssertionError("Centre order must hold over the entire independent domain")
    n = 2 if backend == "physx_cuda" and stage != "Long" else 1
    uid = register("office","rectangular",stage) if route == "registered" else (
        office.LONG if stage == "Long" else office.STAGES[stage])
    options_key = "profile_layout" if route == "registered" else "workspace_placement"
    kwargs = dict(sim_backend=backend, render_backend="none", obs_mode="state",
                  control_mode="pd_joint_pos", reconfiguration_freq=0, num_envs=n)
    if route == "native":
        kwargs["position_workspace"] = True
    result = dict(uid=uid, stage=stage, route=route, backend=backend, num_envs=n, config=kwargs, probes=[])
    result["registry_sha256"] = sha256(Path(__file__).with_name("office_rectangles.json").read_bytes()).hexdigest()
    with closing(gym.make(uid, **kwargs)) as env:
        base = env.unwrapped
        if base.backend.sim_backend != backend:
            raise RuntimeError("Wrong native simulator " + str(base.backend))
        def reset(label, seed=None, request=None, selected=None):
            options = {}
            indices = list(range(n)) if selected is None else selected
            if selected is not None:
                options["env_idx"] = selected
            if request is not None:
                options[options_key] = {str(i): request[i] for i in indices}
            _, info = env.reset(seed=seed, options=options)
            rows = {}
            for i in indices:
                record = (info["profile_layout"][str(i)]["layout"] if route == "registered" else
                          base.position_workspace.episodes[i]["devices"])
                rid = str(i)
                poses = physics_poses(base, stage, i)
                errors = compare(poses, record, rectangles)
                req = None if request is None else request[i]
                if req is not None:
                    yaw_suffix = "_yaw_deg" if route == "registered" else "_yaw_offset_deg"
                    expected = {r: [*req[r+"_xy_m"], req[r+yaw_suffix]] for r in ROLES}
                    compare(poses, expected, rectangles)
                rows[rid] = {"request":req, "expected":record, "actual":poses, "errors":errors}
                if stage in ("TypeKeys","ClickMouse"):
                    neighbours = base._workspace_neighbours
                    angle = neighbours.devices["laptop"][i].qpos[0,neighbours.laptop_cfg["hinge_joint_index"]].item()
                    lid = math.degrees(angle - neighbours.laptop_cfg["qpos_closed"])
                    required = (req or {}).get("passive_lid_deg", 90.)
                    if abs(lid - required) > .001:
                        raise AssertionError(f"Expected passive lid {required}, actual {lid}")
                    rows[rid]["actual_passive_lid_deg"] = lid
            result["probes"].append(dict(label=label, rows=rows))
            return rows
        first = reset("random", SEED)
        second = reset("reseed", SEED)
        if first != second:
            raise AssertionError("Reseeding changed scene readback")
        fixed = {i:sample_request(rectangles,i,True,route,stage) for i in range(n)}
        reset("boundary", SEED, fixed)
        if n == 2:
            result["partial_resets"] = []
            for selected in (1, 0):
                untouched = 1 - selected
                saved = state_row(base.get_state_dict(), untouched, n)
                poses = physics_poses(base, stage, untouched)
                reset("partial_interior_" + str(selected),
                      request={selected: sample_request(rectangles, selected, False, route, stage)}, selected=[selected])
                current = state_row(base.get_state_dict(), untouched, n)
                fields = assert_identical(saved, current)
                actual = physics_poses(base, stage, untouched)
                if actual != poses:
                    raise AssertionError("Unselected device pose changed")
                result["partial_resets"].append(dict(selected=selected, untouched=untouched,
                    before=poses, after=actual, untouched_state_sha256=fields))
        else:
            reset("interior", SEED, {0:sample_request(rectangles,0,False,route,stage)})
        for field, value in (("mouse_xy_m", [rectangles["mouse"][2]/1000.+.001, fixed[0]["mouse_xy_m"][1]]),
                             ("keyboard_yaw_deg" if route=="registered" else "keyboard_yaw_offset_deg", 30.25),
                             ("mouse_xy_m", fixed[0]["laptop_xy_m"])):
            before = [state_row(base.get_state_dict(), i, n) for i in range(n)]
            invalid = {str(i): dict(fixed[i]) for i in range(n)}
            invalid["0"][field] = value
            try:
                env.reset(seed=SEED,options={options_key:invalid})
            except ValueError as error:
                result["probes"].append(dict(label="rejected",field=field,value=value,reason=str(error)))
            else:
                raise AssertionError("Accepted invalid geometry field "+field)
            for i in range(n):
                assert_identical(before[i],state_row(base.get_state_dict(),i,n))
    return dict(result,passed=True,versions={n:version(n) for n in ("mani_skill","sapien","torch")})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--backend", choices=("physx_cpu","physx_cuda"), required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--route", choices=ROUTES)
    p.add_argument("--stage", choices=STAGES)
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    if args.route and args.stage:
        target=args.output/f"{args.route}-{args.stage}.json"
        try:
            record=run(args.backend,args.stage,args.route)
        except Exception:
            record=dict(passed=False,backend=args.backend,route=args.route,stage=args.stage,error=traceback.format_exc())
        target.write_text(json.dumps(record,indent=2,allow_nan=False)+"\n",encoding="utf-8")
        print(args.route,args.stage,record.get("error","passed"),flush=True)
        return 0 if record["passed"] else 1
    receipts=[]
    for stage in ((args.stage,) if args.stage else STAGES):
        for route in ((args.route,) if args.route else ROUTES):
            cmd=[sys.executable,"-B","-m",__spec__.name,"--backend",args.backend,"--output",str(args.output),
                 "--stage",stage,"--route",route]
            rc=subprocess.run(cmd,check=False).returncode
            receipt=args.output/f"{route}-{stage}.json"
            receipts.append(dict(route=route,stage=stage,returncode=rc,
                                 sha256=sha256(receipt.read_bytes()).hexdigest() if receipt.is_file() else None))
    passed=all(r["returncode"]==0 and r["sha256"] for r in receipts)
    (args.output/"summary.json").write_text(json.dumps(dict(passed=passed,backend=args.backend,receipts=receipts),indent=2)+"\n",encoding="utf-8")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
