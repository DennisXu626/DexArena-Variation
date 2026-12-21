"""Revalidate immutable CPU/CUDA archives against the sheet and versioned rectangles."""
import argparse
from copy import deepcopy
import csv
import hashlib
import io
import math
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from scipy.spatial.transform import Rotation

from . import families
from .support_audit import check_support
from .request_audit import audit, outside, rectangles
from .review import evidence_directory
from .review_points import boundaries, check
from .review_angles import probes


class Reply:
    """Return a controlled, in-memory response to the actual live checker."""
    def __init__(self, record):
        self.record = record

    def reset(self, **kwargs):
        return None, {"profile_layout": {"0": deepcopy(self.record)}}


def controls(family, original):
    actor, field = {"furniture": ("rack", "rack"), "office": ("mouse", "mouse"),
                    "pipette": ("sample_cup", "cup_xy_m"), "nut_bolt": ("nut", "table_nut_xy_m")}[family]
    results = {}
    for test in ("original", "pose_only", "resolved_and_pose", "remove_actor",
                 "nonfinite", "zero_quaternion", "bad_yaw", "layout_only"):
        record = deepcopy(original)
        poses = record["poses_xyz_wxyz"]
        if test in ("pose_only", "resolved_and_pose"):
            poses[actor][0] += .010
        if test in ("layout_only", "resolved_and_pose"):
            record["layout"][field][0] += .010
        if test == "remove_actor":
            del poses[actor]
        if test == "nonfinite":
            poses[actor][1] = float("nan")
        if test == "zero_quaternion":
            poses[actor][3:] = [0.] * 4
        if test == "bad_yaw":
            poses[actor][3:] = [.8, 0, 0, .6]
        row = check(Reply(record), family, "Long", original["case"], original["seed"], original["request"])
        results[test] = dict(expected_pass=test == "original", accepted=row["passed"],
                             actor=actor, observed_x_m=poses.get(actor, [None])[0],
                             reason=row.get("mismatch"), xy_error_m=row.get("xy_component_error_m"),
                             angle_error_deg=row.get("yaw_error_deg"))
    return results


def spatial_controls(family, rows, check_pose=check):
    """Mutate observed data alone. Keep each actual request and layout unchanged."""
    actor = dict(furniture="rack", office="mouse", pipette="sample_cup", nut_bolt="nut")[family]
    results = {}
    names = ["positive", "raised", "sunk", "local_roll"]
    names += dict(furniture=["panel_pitch"], office=[], pipette=["lost_tilt"],
                  nut_bolt=["upright", "axial_spin"])[family]
    for name in names:
        r = deepcopy(rows["Long", "outer" if name == "lost_tilt" else "all.center"])
        who = dict(panel_pitch="panel", lost_tilt="pipette", upright="bolt", axial_spin="bolt").get(name, actor)
        p = r["poses_xyz_wxyz"][who]
        before = p.copy()
        rot = Rotation.from_quat(np.roll(p[3:], -1))
        if name in ("raised", "sunk"):
            p[2] += .050 if name == "raised" else -.050
        if name == "local_roll":
            rot = rot * Rotation.from_euler("x", 35, degrees=True)
        if name == "panel_pitch":
            rot = Rotation.from_euler("xyz", [90, 45, 0], degrees=True)
        if name == "lost_tilt":
            rot = Rotation.identity()
        if name == "upright":
            rot = Rotation.from_euler("y", 1, degrees=True)
        if name == "axial_spin":
            rot = rot * Rotation.from_euler("z", 30, degrees=True)
        if name not in ("raised", "sunk", "positive"):
            p[3:] = np.roll(rot.as_quat(), 1).tolist()
        outcome = check_pose(Reply(r), family, "Long", r["case"], r["seed"], r["request"])
        results[name] = dict(case=r["case"], actor=who, before=before, after=p,
                             expected_pass=name == "positive", accepted=outcome["passed"],
                             errors={k: v[who] for k, v in outcome.items() if "_error_" in k and who in v})
    return results


def validate_support(family, supplement, rows):
    expected = [r for r in rows if r["backend"] == "cpu" and r["legal"]]
    checks = supplement["checks"]
    require(supplement["family"] == family and len(checks) == len(expected), "Support case count")
    readings = []
    keyed = {(r["stage"], r["case"]): r for r in checks}
    require(len(keyed) == len(checks), "Duplicate support case")
    for a in expected:
        r = keyed[a["stage"], a["case"]]
        require(supplement["constructor"] == a["constructor"]
                and all(r[k] == a[k] for k in ("uid", "stage", "env_idx", "case", "seed", "request", "legal")),
                "Support input mismatch")
        require(audit(family, a["stage"], a["seed"], a["request"], r)["passed"], r["case"])
        readings.append(dict(stage=r["stage"], case=r["case"], actors=check_support(family, r, archived=True)))
    results = {}
    names = ["positive", "raised_bottom", "sunk_bottom", "off_table", "missing_shape", "missing_joint",
             "native_seed", "robot_offset", "detached_hull", "substituted_hull"]
    if family != "nut_bolt":
        names.append("task_offset")
    for key in names:
        r = deepcopy(keyed["Long", "all.center"])
        geo = r["reset_state"]["geometry"]
        actor = next(iter(geo))
        if key in ("raised_bottom", "sunk_bottom"):
            geo[actor]["bottom_z_mm"] += 50 if key == "raised_bottom" else -50
        if key == "off_table":
            geo[actor]["footprint_mm"][0][0] = -500.
        if key == "missing_shape":
            del geo[actor]
        if key == "missing_joint":
            r["reset_state"]["robot_qpos"].pop()
        if key == "native_seed":
            r["native_reset_seed"] += 66
        if key == "robot_offset":
            r["reset_state"]["robot_qpos"][0] += 1.
        if key == "task_offset":
            next(iter(r["reset_state"]["task_qpos"].values()))[0] += 1.
        if key in ("detached_hull", "substituted_hull"):
            from .verify_boundaries import TABLE
            centre = np.asarray(r["poses_xyz_wxyz"][actor][:2]) * 1000
            if key == "detached_hull":
                centre = np.array([125., 125.])
            xy = centre + np.array([[-25., -25.], [25., -25.], [25., 25.], [-25., 25.]])
            geo[actor].update(footprint_mm=xy.tolist(), table_edge_mm=float(min(
                np.min(xy - 1000 * TABLE[0]), np.min(1000 * TABLE[1] - xy))))
        try:
            check_support(family, r, archived=True)
            reason = None
        except ValueError as error:
            reason = str(error)
        require((reason is None) == (key == "positive"), key)
        results[key] = dict(case=r["case"], actor=actor, accepted=reason is None, reason=reason)
    values = [v for item in readings for v in item["actors"].values()]
    return dict(count=len(readings), min_edge_mm=min(v["table_edge_mm"] for v in values),
                max_bottom_error_mm=max(v["bottom_error_mm"] for v in values), controls=results, rows=readings)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def expected_inputs(family, sheet):
    entries = [(r["stage"], r["case"], int(r["seed"]), json.loads(r["point_json"]), True)
               for r in csv.DictReader(io.StringIO(sheet.decode("utf-8")))]
    entries.extend(("Long", label, 717, req, legal) for label, req, legal in boundaries(family, rectangles(family)))
    return entries


def validate(family, output, angles, support=None):
    current = evidence_directory(family) / "final/current"
    metadata = json.loads((current / "run.json").read_bytes())
    digest = lambda data: hashlib.sha256(data).hexdigest()
    archive = current / "readbacks.zip"
    require(digest(archive.read_bytes()) == metadata["files"][archive.name], "Archive digest mismatch")
    with ZipFile(archive) as z:
        require(set(z.namelist()) == set(metadata["members"]), "Unexpected archive members")
        for name, sha in metadata["members"].items():
            require(digest(z.read(name)) == sha, name)
        sheet = z.read("operator_points.csv")
        require(sheet == (evidence_directory(family) / "operator_points.csv").read_bytes(), "Stale input sheet")
        expected = expected_inputs(family, sheet)
        data = {k: json.loads(z.read(k + ".json")) for k in ("cpu", "cuda")}
        if family == "pipette":
            holes = json.loads(z.read("holes.json"))
            require({r["hole"] for r in holes["rows"]} == set(range(9)), "Missing tube hole")
            for item in holes["rows"]:
                reply = item["record"]
                request = dict(reply["request"], tube_hole=item["hole"], rack_yaw_deg=item["angle"])
                require(audit(family, "DispenseLiquid", holes["seed"], request, reply)["passed"], item["hole"])
            for row in holes["corners"]:
                require(audit(family, row["stage"], row["seed"], row["request"], row)["passed"], row["case"])
        if family == "nut_bolt":
            donors = json.loads(z.read("donors.json"))
            require(len(donors["checks"]) == 36, "Unexpected handoff sample count")
            for item in donors["checks"]:
                for key in ("first", "second"):
                    require(audit(family, "SeatNut", donors["seed"], item["request"], item[key])["passed"],
                            (item["request"], key))
    report = dict(family=family, archive_sha256=digest(archive.read_bytes()), backends={})
    rows = []
    for backend, item in data.items():
        require(item["constructor"]["sim_backend"] == "physx_" + backend, backend)
        seen = {}
        for stage, block in item["stages"].items():
            for row in block["checks"]:
                key = stage, row["case"]
                require(key not in seen and row["stage"] == stage and row["env_idx"] == 0, key)
                seen[key] = row
        require(len(expected) == len(seen) == len(set((s, c) for s, c, *_ in expected)), "Case count mismatch")
        for stage, case, seed, request, legal in expected:
            row = seen[stage, case]
            require((request, seed, legal) == (row["request"], row["seed"], row["legal"]), (stage, case))
            if legal:
                result = audit(family, stage, seed, request, row)
            else:
                result = dict(passed="poses_xyz_wxyz" not in row and outside(family, case, request, row["refusal"]))
            require(result["passed"], (backend, stage, case, result))
            rows.append(dict(backend=backend, uid=item["stages"][stage]["uid"], env_idx=row["env_idx"],
                             constructor=item["constructor"], stage=stage, case=case, seed=seed, legal=legal,
                             request=request, layout=row.get("layout"), poses_xyz_wxyz=row.get("poses_xyz_wxyz"),
                             after_five_holds=row.get("after_five_holds"), rejection=row.get("refusal"),
                             xy_component_error_m=result.get("xy_component_error_m"),
                             yaw_error_deg=result.get("yaw_error_deg"), support_z_error_m=result.get("support_z_error_m"),
                             rotation_error_deg=result.get("rotation_error_deg"), tip_error_m=result.get("tip_error_m"),
                             passed=result["passed"]))
        good = [r for r in rows if r["backend"] == backend and r["legal"]]
        report["backends"][backend] = dict(accepted=len(good), refused=len(expected)-len(good),
            max_xy_component_m=max(max(r["xy_component_error_m"].values()) for r in good),
            max_angle_deg=max(max(r["yaw_error_deg"].values()) for r in good),
            max_support_z_m=max(max(r["support_z_error_m"].values()) for r in good),
            max_rotation_deg=max(max(r["rotation_error_deg"].values()) for r in good),
            max_tip_m=max((v for r in good for v in r["tip_error_m"].values()), default=None))
        if backend == "cpu":
            report["pose_controls"] = spatial_controls(family, seen)
            for name, test in report["pose_controls"].items():
                require(test["accepted"] == test["expected_pass"], name)
            report["controls"] = controls(family, seen["Long", "all.center"])
            for name, control in report["controls"].items():
                require(control["accepted"] == control["expected_pass"], name)
    support = support or current / "audit/support.json"
    report["support_cpu"] = validate_support(family, json.loads(support.read_bytes()), rows)
    report["support_cpu"]["sha256"] = digest(support.read_bytes())
    supplement = json.loads(angles.read_bytes())
    observations = []
    cases = list(probes(family))
    require(supplement["family"] == family and len(cases) == len(supplement["checks"]), "Yaw case count")
    for (case, request), record in zip(cases, supplement["checks"]):
        require(case == record["case"] and audit(family, "Long", 717, request, record)["passed"], case)
        observations.append(dict(case=case, reset=check_support(family, record, archived=True),
                                 held=check_support(family, record, held=True, archived=True)))
    report["yaw_cpu"] = dict(count=len(cases), sha256=digest(angles.read_bytes()), support=observations)
    output.mkdir(parents=True, exist_ok=True)
    with (output / "points.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v, allow_nan=False, separators=(",", ":"))
                             if isinstance(v, (list, dict)) else v for k, v in row.items()})
    report["points_sha256"] = digest((output / "points.csv").read_bytes())
    (output / "summary.json").write_bytes((json.dumps(report, indent=2, allow_nan=False) + "\n").encode())
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=families())
    parser.add_argument("output", type=Path)
    parser.add_argument("--angles", type=Path)
    parser.add_argument("--support", type=Path)
    args = parser.parse_args()
    angles = args.angles or evidence_directory(args.family) / "final/current/audit/angles.json"
    print(validate(args.family, args.output, angles, args.support)["backends"])
