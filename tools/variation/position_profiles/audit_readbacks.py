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

from . import families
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


def require(ok, message):
    if not ok:
        raise ValueError(message)


def expected_inputs(family, sheet):
    entries = [(r["stage"], r["case"], int(r["seed"]), json.loads(r["point_json"]), True)
               for r in csv.DictReader(io.StringIO(sheet.decode("utf-8")))]
    entries.extend(("Long", label, 717, req, legal) for label, req, legal in boundaries(family, rectangles(family)))
    return entries


def validate(family, output, angles):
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
                             yaw_error_deg=result.get("yaw_error_deg"), passed=result["passed"]))
        good = [r for r in rows if r["backend"] == backend and r["legal"]]
        report["backends"][backend] = dict(accepted=len(good), refused=len(expected)-len(good),
            max_xy_component_m=max(max(r["xy_component_error_m"].values()) for r in good),
            max_angle_deg=max(max(r["yaw_error_deg"].values()) for r in good))
        if backend == "cpu":
            report["controls"] = controls(family, seen["Long", "all.center"])
            for name, control in report["controls"].items():
                require(control["accepted"] == control["expected_pass"], name)
    supplement = json.loads(angles.read_bytes())
    cases = list(probes(family))
    require(supplement["family"] == family and len(cases) == len(supplement["checks"]), "Yaw case count")
    for (case, request), record in zip(cases, supplement["checks"]):
        require(case == record["case"] and audit(family, "Long", 717, request, record)["passed"], case)
        for key in ("reset_state", "held_state"):
            state = record[key]
            require(state["geometry"] and all(g and g["table_edge_mm"] >= 0
                    for g in state["geometry"].values()), (case, key, "table support"))
            require(all(math.isfinite(v) for values in [state["robot_qpos"], *state["task_qpos"].values()]
                        for v in values), (case, key, "joint state"))
    report["yaw_cpu"] = dict(count=len(cases), sha256=digest(angles.read_bytes()))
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
    args = parser.parse_args()
    angles = args.angles or evidence_directory(args.family) / "final/current/audit/angles.json"
    print(validate(args.family, args.output, angles)["backends"])
