"""Challenge the offline point and page checks using copies of actual published records."""
import argparse
from copy import deepcopy
import csv
import json
from pathlib import Path

import sys

# Embeddable Windows Python omits the script directory from its isolated search path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_delivery import check_browser, check_point, load


def run(root, family):
    profile = root / "docs/variation/position_profiles" / family
    final = profile / "verification/final"
    evidence = root / "docs/variation/evidence" / (family + "_workspace") / "boundary-review"
    with (final / "points.csv").open(encoding="utf-8", newline="") as handle:
        points = list(csv.DictReader(handle))
    point = next(r for r in points if r["accepted"] == "True" and json.loads(r["pair_clearances_m"]))
    refused = next(r for r in points if r["accepted"] == "False")
    geometry = load(final / "geometry.json")
    cases = []

    def trial(name, check, message=None):
        try:
            check()
        except ValueError as exc:
            if message is None or message not in str(exc):
                raise
            cases.append({"case": name, "accepted": False, "reason": str(exc)})
        else:
            if message is not None:
                raise AssertionError("Damaged record passed: " + name)
            cases.append({"case": name, "accepted": True})

    def point_case(name, row, message=None):
        trial(name, lambda: check_point(row, geometry[row["uid"]], family), message)

    point_case("measured point", point)
    point_case("measured refusal", refused)
    role, members = next(iter(geometry[point["uid"]]["groups"].items()))
    raw = json.loads(point["actual_xyz_wxyz"])
    raw[members[0]][0] += .010
    point_case("raw actor shifted by 10 mm", {**point, "actual_xyz_wxyz": json.dumps(raw)}, "raw pose and readback " + role)
    dropped = dict(point)
    for field in ("expected_xy_m_yaw_deg", "actual_xy_m_yaw_deg", "role_errors_xy_m_yaw_deg"):
        positions = json.loads(point[field])
        del positions[role]
        dropped[field] = json.dumps(positions)
    point_case("missing active actor", dropped, "actor set")
    point_case("wrong nearest clearance", {**point, "projected_gap_m": str(float(point["projected_gap_m"]) + .010)},
               "nearest clearance")
    point_case("relaxed XY tolerance", {**point, "xy_tolerance_m": "0.1"}, "pose tolerances")
    point_case("wrong reset seed", {**point, "seed": str(int(point["seed"]) + 1)}, "original reset request")
    for field in ("table_margins_m", "pair_clearances_m"):
        point_case("missing " + field, {**point, field: "{}"}, field + " coverage")
    point_case("unrelated refusal", {**refused, "actual_reason": "invalid_request"}, "cause")

    visual = profile / "verification/restore/visual"
    browser = load(visual / "browser.json")
    markdown = (evidence / "README.md").read_text(encoding="utf-8")
    figures = load(final / "summary.json")["figures"]
    frames = len(load(final / "action-frames/frames.json")["frames"])

    def page_case(name, record, text, message=None):
        trial(name, lambda: check_browser(evidence, visual, record, text, points, figures, frames), message)

    page_case("published page", browser, markdown)
    for picture in ("desktop.png", "phone.png"):
        changed = markdown.replace("/restore/visual/" + picture, "/final/visual/" + picture)
        page_case("previous " + picture, browser, changed, "current README screenshot " + picture)
    page_case("absent viewport measurements", {**browser, "viewports": []}, markdown, "viewport coverage")
    broken = deepcopy(browser)
    broken["viewports"][0]["deep_link"] = "#sample=unknown"
    page_case("wrong refusal link", broken, markdown, "point lookup")
    return {"family": family, "point": point["sample_id"], "refusal": refused["sample_id"],
            "positive": sum(r["accepted"] for r in cases), "rejected": sum(not r["accepted"] for r in cases),
            "cases": cases}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=("furniture", "office", "pipette", "nut_bolt"))
    args = parser.parse_args()
    print(json.dumps(run(Path(__file__).resolve().parents[3], args.family), indent=2))
