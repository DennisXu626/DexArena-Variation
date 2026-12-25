"""Fixed Table Cleaning VR test schedule for pb, based on PR 59."""

import argparse
import csv
import io
import json
from itertools import combinations
from math import dist, isfinite
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "docs/variation/evidence/table_vr_rectangle_v2"
SCHEDULE = ROOT / "docs/variation/evidence/table_vr_pb/TASK_SCHEDULE.csv"
TUNING = ROOT / "docs/variation/evidence/table_vr_pb/TUNING_POINTS.csv"
PR_HEAD = "414e7eb1aaaebdd1a3557bbc031b1f40eb210342"
SEED = 7
TASKS = {
    "pick": "TableCleaningPickDebris-Sharpa-v1",
    "dump": "TableCleaningDumpDustpan-Sharpa-v1",
    "long": "TableCleaningLong-Sharpa-v1",
}
DEBRIS = ("debris_1", "debris_2", "debris_3")
OBJECTS = ("pan", "bin", *DEBRIS)

# Absolute world actor-root XY in cm, in OBJECTS order.
JOINT = {
    "J_GAP": (None, None, (-12, -32.3), (-7.5, -31), (-12, -28.8)),
    "J_NEAR": ((-12, -47), (-12, 2), (-12, -38), (-7.5, -36), (-12, -29)),
    "J_FAR": ((-26.5, -70), (5, 30), (-35, -38), (7.5, -12), (-12, -15)),
}


def layouts():
    regions = json.loads((SOURCE / "VR_RECTANGLES.json").read_text())
    if regions["units"] != "m" or regions["initial_yaw_offset_rad"] != 0:
        raise ValueError("Expected PR 59 fixed-yaw rectangles in metres")
    with (SOURCE / "VR_POINTS.csv").open(newline="") as stream:
        original = {row["id"]: row for row in csv.DictReader(stream)}

    def xy(row, name):
        return tuple(float(row[f"{name}_{axis}_cm"]) for axis in ("x", "y"))

    baseline = {name: xy(original["N0"], name) for name in OBJECTS}
    points = {"N0": baseline}
    for name in OBJECTS:
        region = regions["objects"][name]
        vertices = region["candidate_rectangle"]["vertices"]
        for number, vertex in enumerate(vertices, 1):
            point_id = f"{name}_corner_{number}"
            row = {obj: xy(original[point_id], obj) for obj in OBJECTS}
            if dist(row[name], [100 * v for v in vertex]) > 1e-8:
                raise ValueError(f"{point_id} disagrees with the PR rectangle")
            if any(row[obj] != baseline[obj] for obj in OBJECTS if obj != name):
                raise ValueError(f"{point_id} changes more than one object")
            points[point_id] = row
    for point_id, positions in JOINT.items():
        points[point_id] = {name: position if position is not None else baseline[name]
                            for name, position in zip(OBJECTS, positions, strict=True)}
    for point_id, point in points.items():
        for name, position in point.items():
            rectangle = regions["objects"][name]["candidate_rectangle"]
            for axis, value in zip(("x", "y"), position):
                lo, hi = rectangle[axis]
                if not isfinite(value) or not lo * 100 - 1e-9 <= value <= hi * 100 + 1e-9:
                    raise ValueError(f"{point_id} {name} {axis} outside the PR rectangle")
        if min(dist(point[a], point[b]) for a, b in combinations(DEBRIS, 2)) < 3.5 - 1e-9:
            raise ValueError(f"{point_id} has debris centres closer than 3.5 cm")
    return points


def order():
    for stage in ("pick", "dump"):
        yield "baseline", stage, "N0"
    for stage, objects in (("pick", ("pan", *DEBRIS)), ("dump", ("pan", "bin"))):
        for obj in objects:
            for number in range(1, 5):
                yield "corner", stage, f"{obj}_corner_{number}"
    yield "spacing", "pick", "J_GAP"
    for point_id in ("J_NEAR", "J_FAR"):
        for stage in ("pick", "dump"):
            yield "transfer", stage, point_id
    for point_id in ("N0", "J_NEAR", "J_FAR"):
        yield "continuous", "long", point_id


def schedule():
    points = layouts()
    rows = []
    for index, (phase, stage, point_id) in enumerate(order(), 1):
        point = points[point_id]
        tabletop = stage != "dump"
        row = dict(order=index, phase=phase, stage=stage, task_id=TASKS[stage],
                   point_id=point_id, seed=SEED, initial_yaw_offset_deg=0,
                   debris_mode="table_world_xy" if tabletop else "native_pan_local")
        for name in OBJECTS:
            for axis, value in zip(("x", "y"), point[name]):
                row[f"{name}_{axis}_cm"] = value if tabletop or name not in DEBRIS else ""
        for name in DEBRIS:
            row[f"{name}_to_pan_cm"] = round(dist(point[name], point["pan"]), 4) if tabletop else ""
        gaps = [dist(point[a], point[b]) for a, b in combinations(DEBRIS, 2)]
        row.update(pan_to_bin_cm=round(dist(point["pan"], point["bin"]), 4),
                   min_debris_gap_cm=round(min(gaps), 4) if tabletop else "",
                   max_debris_gap_cm=round(max(gaps), 4) if tabletop else "",
                   vr_status="not_tested")
        rows.append(row)
    return rows


def tuning_rows():
    """Read explicit, editable absolute XY coordinates for follow-up trials."""
    with TUNING.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    required = {"stage", "point_id", "base_point_id", "pan_x_cm", "pan_y_cm",
                "bin_x_cm", "bin_y_cm", *(f"{name}_{axis}_cm" for name in DEBRIS for axis in ("x", "y")),
                "seed", "initial_yaw_offset_deg", "notes"}
    if not rows:
        raise ValueError(f"{TUNING} must contain at least one editable point")
    if set(rows[0]) != required:
        raise ValueError(f"Unexpected columns in {TUNING}")
    known = {(row["stage"], row["point_id"]) for row in schedule()}
    output = []
    for source in rows:
        stage, point_id = source["stage"], source["point_id"]
        if stage not in TASKS or not point_id or (stage, point_id) in known:
            raise ValueError(f"Invalid or duplicate tuning point {stage}/{point_id}")
        if not source["base_point_id"]:
            raise ValueError(f"{stage}/{point_id} needs a base_point_id")
        base = next((row for row in schedule()
                     if (row["stage"], row["point_id"]) == (stage, source["base_point_id"])), None)
        if base is None:
            raise ValueError(f"Unknown base point {stage}/{source['base_point_id']}")
        row = dict(base)
        yaw = float(source["initial_yaw_offset_deg"])
        if not isfinite(yaw) or yaw != 0:
            raise ValueError(f"Only zero yaw offset is supported for {stage}/{point_id}")
        row.update(point_id=point_id, phase="tuning", seed=int(source["seed"]),
                   initial_yaw_offset_deg=yaw, base_point_id=source["base_point_id"],
                   notes=source["notes"])
        for name in ("pan", "bin", *DEBRIS):
            for axis in ("x", "y"):
                key = f"{name}_{axis}_cm"
                value = source[key].strip()
                if value:
                    row[key] = float(value)
                    if not isfinite(row[key]):
                        raise ValueError(f"{key} must be finite in {stage}/{point_id}")
                elif stage != "dump" or name not in DEBRIS:
                    raise ValueError(f"Missing {key} in {stage}/{point_id}")
        for name in DEBRIS:
            row[f"{name}_to_pan_cm"] = (round(dist((row[f"{name}_x_cm"], row[f"{name}_y_cm"]),
                                                    (row["pan_x_cm"], row["pan_y_cm"])), 4)
                                          if stage != "dump" else "")
        if stage == "dump":
            row.update(debris_mode="native_pan_local", min_debris_gap_cm="", max_debris_gap_cm="")
        else:
            gaps = [dist((row[f"{a}_x_cm"], row[f"{a}_y_cm"]),
                         (row[f"{b}_x_cm"], row[f"{b}_y_cm"])) for a, b in combinations(DEBRIS, 2)]
            if min(gaps) < 3.5:
                raise ValueError(f"{stage}/{point_id} has debris centres closer than 3.5 cm")
            row.update(debris_mode="table_world_xy", min_debris_gap_cm=round(min(gaps), 4),
                       max_debris_gap_cm=round(max(gaps), 4))
        row["pan_to_bin_cm"] = round(dist((row["pan_x_cm"], row["pan_y_cm"]),
                                          (row["bin_x_cm"], row["bin_y_cm"])), 4)
        row["vr_status"] = "not_tested"
        output.append(row)
        known.add((stage, point_id))
    return output


def all_points():
    rows = [*schedule(), *tuning_rows()]
    for index, row in enumerate(rows, 1):
        row["order"] = index
    return rows


def selected(stage, point_id):
    for row in all_points():
        if (row["stage"], row["point_id"]) == (stage, point_id):
            return row
    raise ValueError(f"{stage}/{point_id} is outside the planned schedule")


def request(row):
    def metres(obj):
        return [row[f"{obj}_{axis}_cm"] / 100 for axis in ("x", "y")]

    result = dict(pr_head=PR_HEAD, operator="pb", github_login="jaychou6266-wq",
                  stage=row["stage"], task_id=row["task_id"], point_id=row["point_id"],
                  seed=row["seed"], frame="world_actor_root", units="m", height="native",
                  initial_yaw_offset_deg=row["initial_yaw_offset_deg"], debris_mode=row["debris_mode"],
                  pan_xy=metres("pan"), bin_xy=metres("bin"),
                  debris_xy=None if row["stage"] == "dump" else [metres(obj) for obj in DEBRIS])
    if "base_point_id" in row:
        result.update(base_point_id=row["base_point_id"], notes=row["notes"])
    return result


def csv_text(rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=TASKS)
    parser.add_argument("--point", help="Show the requested reset in metres for one scheduled task")
    parser.add_argument("--check", action="store_true", help="Verify the saved schedule")
    args = parser.parse_args()
    rows = all_points()
    if args.check:
        scheduled = schedule()
        if SCHEDULE.read_text() != csv_text(scheduled):
            parser.error("Saved TASK_SCHEDULE.csv differs from the source plan")
        try:
            tuning = tuning_rows()
        except (ValueError, KeyError) as error:
            parser.error(str(error))
        print(f"{len(scheduled)} scheduled and {len(tuning)} editable task/point entries")
    elif args.point:
        if not args.stage:
            parser.error("--point requires --stage")
        try:
            print(json.dumps(request(selected(args.stage, args.point)), indent=2))
        except ValueError as error:
            parser.error(str(error))
    else:
        print(csv_text([r for r in rows if not args.stage or r["stage"] == args.stage]), end="")
