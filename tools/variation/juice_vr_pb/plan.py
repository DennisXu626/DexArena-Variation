"""CSV-driven Juice Preparation VR layouts based on the PR 60 candidate set."""

from __future__ import annotations

import argparse
import csv
import io
import json
from math import isfinite
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "docs/variation/evidence/juice_vr_rectangle_v2/VR_POINTS.csv"
TUNING = ROOT / "docs/variation/evidence/juice_vr_pb/TUNING_POINTS.csv"
TASKS = (
    "open_fridge",
    "apple_to_blender",
    "close_fridge",
    "place_lid",
    "press_button",
    "long",
)
TASK_LABELS = {
    "OpenFridge": "open_fridge",
    "AppleToBlender": "apple_to_blender",
    "CloseFridge": "close_fridge",
    "PlaceLid": "place_lid",
    "PressButton": "press_button",
    "Long": "long",
}
OBJECTS = ("fridge", "blender", "lid", "apple_local")
COORDINATES = tuple(f"{name}_{axis}_cm" for name in OBJECTS for axis in ("x", "y"))
TUNING_COLUMNS = (
    "id", "base_point_id", "tasks", *COORDINATES, "extra_yaw_deg", "notes", "vr_result"
)


def _read_source() -> list[dict]:
    with SOURCE.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    if not rows:
        raise ValueError(f"No candidate points found in {SOURCE}")
    for row in rows:
        row["tasks"] = "|".join(
            TASK_LABELS[label]
            for label in row["tasks"].split("|")
            if label in TASK_LABELS
        )
        if not row["tasks"]:
            row["tasks"] = "|".join(TASKS)
        row["extra_yaw_deg"] = "0"
        row["base_point_id"] = row["id"]
        row["notes"] = "PR 60 candidate point"
    return rows


def _coordinate(row: dict, key: str) -> float:
    value = float(row[key])
    if not isfinite(value):
        raise ValueError(f"{row['id']} has a non-finite {key}")
    return value


def all_points() -> list[dict]:
    points = {row["id"]: row for row in _read_source()}
    with TUNING.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != TUNING_COLUMNS:
            raise ValueError(f"Unexpected CSV columns in {TUNING}")
        tuning_rows = list(reader)

    tuning_ids = set()
    for source in tuning_rows:
        point_id = source["id"].strip()
        base_id = source["base_point_id"].strip()
        if not point_id or not base_id or point_id in tuning_ids:
            raise ValueError("Every tuning row needs a unique id and a base_point_id")
        if base_id not in points:
            raise ValueError(f"Unknown base_point_id {base_id!r} for {point_id}")
        if point_id in points and point_id != base_id:
            raise ValueError(f"Tuning id {point_id!r} already exists in the candidate schedule")

        row = dict(points[base_id])
        row.update(id=point_id, base_point_id=base_id)
        if source["tasks"].strip():
            selected_tasks = [name.strip() for name in source["tasks"].split("|") if name.strip()]
            unknown = set(selected_tasks) - set(TASKS)
            if unknown or not selected_tasks:
                raise ValueError(f"Invalid tasks for {point_id}: {source['tasks']!r}")
            row["tasks"] = "|".join(selected_tasks)
        for key in COORDINATES:
            if source[key].strip():
                row[key] = source[key].strip()
        yaw = source["extra_yaw_deg"].strip()
        if yaw and float(yaw) != 0:
            raise ValueError(f"Only native object orientations are supported for {point_id}")
        row["extra_yaw_deg"] = "0"
        row["notes"] = source["notes"].strip()
        row["vr_result"] = source["vr_result"].strip() or "not_tested"
        for key in COORDINATES:
            _coordinate(row, key)
        points[point_id] = row
        tuning_ids.add(point_id)

    return list(points.values())


def selected(task: str, point_id: str) -> dict:
    for row in all_points():
        if row["id"] == point_id:
            applicable = {name.strip() for name in row["tasks"].split("|") if name.strip()}
            if task not in applicable:
                raise ValueError(f"{task}/{point_id} is not listed as an applicable task")
            return row
    raise ValueError(f"Unknown Juice point {point_id!r}")


def request(task: str, row: dict) -> dict:
    xy = {
        name: [_coordinate(row, f"{name}_{axis}_cm") / 100 for axis in ("x", "y")]
        for name in OBJECTS
    }
    return {
        "pr_head": "ca72988ed2baf05b1e374ac44d375905f86c4957",
        "task": task,
        "task_id": {
            "open_fridge": "JuicePreparationOpenFridge-Sharpa-v1",
            "apple_to_blender": "JuicePreparationAppleToBlender-Sharpa-v1",
            "close_fridge": "JuicePreparationCloseFridge-Sharpa-v1",
            "place_lid": "JuicePreparationPlaceLid-Sharpa-v1",
            "press_button": "JuicePreparationPressButton-Sharpa-v1",
            "long": "JuicePreparationLong-Sharpa-v1",
        }[task],
        "point_id": row["id"],
        "base_point_id": row["base_point_id"],
        "seed": 7,
        "units": "m",
        "fridge_frame": "world",
        "blender_frame": "world",
        "lid_frame": "world",
        "apple_frame": "fridge_root_local",
        "height": "native",
        "orientation": "native",
        "xy": xy,
        "notes": row.get("notes", ""),
    }


def csv_text(rows: list[dict]) -> str:
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", choices=TASKS)
    parser.add_argument("--point", help="Show the selected reset in metres")
    parser.add_argument("--check", action="store_true", help="Validate candidate and tuning CSV files")
    parser.add_argument("--write-csv", type=Path, help="Write the merged point schedule to a CSV file")
    args = parser.parse_args()
    try:
        rows = all_points()
        if args.check:
            print(f"{len(rows)} unique points, {len(rows) - len(_read_source())} tuning rows")
        elif args.write_csv:
            output_rows = [row for row in rows
                           if not args.task or args.task in {v.strip() for v in row["tasks"].split("|")}]
            args.write_csv.parent.mkdir(parents=True, exist_ok=True)
            args.write_csv.write_text(csv_text(output_rows), encoding="utf-8", newline="")
            print(f"Wrote {len(output_rows)} points to {args.write_csv}")
        elif args.point:
            if not args.task:
                parser.error("--point requires --task")
            print(json.dumps(request(args.task, selected(args.task, args.point)), indent=2))
        else:
            filtered = [row for row in rows
                        if not args.task or args.task in {v.strip() for v in row["tasks"].split("|")}]
            print(csv_text(filtered), end="")
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))
