"""Verify a published family review in a full checkout, without running the simulator."""
import argparse
from collections import Counter
import csv
import gzip
from hashlib import sha256
from itertools import combinations
import json
import math
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote

from PIL import Image


def load(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_point(row, geometry, family):
    label = row["sample_id"]
    require(label == "/".join((row["stage"], row["profile"], row["kind"], row["role"] or "-", row["case"])),
            label + " sample identity")
    require((geometry["stage"], geometry["profile"]) == (row["stage"], row["profile"]) and
            json.loads(row["constructor"]) == geometry["constructor"], label + " geometry registration")
    request = json.loads(row["request"])
    reset = {"seed": int(row["seed"])}
    if request:
        reset["options"] = {"profile_layout": {row["env_idx"]: request}}
    require(json.loads(row["reset"]) == reset, label + " original reset request")
    require(float(row["xy_tolerance_m"]) == 3e-5 and float(row["yaw_tolerance_deg"]) == .002,
            label + " pose tolerances")
    if row["accepted"] == "False":
        require(row["expected_accept"] == "False" and row["result"] == "expected rejection", label)
        require(row["expected_reason"] and row["actual_reason"] == row["expected_reason"], label + " cause")
        require(row["rollback"] == "True", label + " rollback")
        require(not any(row[field] for field in ("actual_xyz_wxyz", "actual_xy_m_yaw_deg", "table_margins_m",
                                                  "pair_clearances_m", "nearest_pair")), label + " refused pose")
        return
    require(row["expected_accept"] == row["accepted"] == "True" and row["result"] == "expected acceptance", label)
    target = json.loads(row["expected_xy_m_yaw_deg"])
    measured = json.loads(row["actual_xy_m_yaw_deg"])
    saved = json.loads(row["role_errors_xy_m_yaw_deg"])
    groups = geometry["groups"]
    actors = {role: names[0] for role, names in groups.items()}
    for names in groups.values():
        actors.update((name, name) for name in names[1:])
    if family == "nut_bolt" and row["stage"] in ("SeatNut", "TurnNut"):
        actors["platform"] = "platform"
    require(target.keys() == measured.keys() == saved.keys() == actors.keys(), label + " actor set")
    raw = json.loads(row["actual_xyz_wxyz"])
    require(raw.keys() == geometry["nominal"]["poses_xyz_wxyz"].keys(), label + " raw actor set")
    for name, pose in raw.items():
        require(len(pose) == 7 and all(math.isfinite(x) for x in pose) and
                abs(sum(q*q for q in pose[3:]) - 1) < 1e-5, label + " raw pose " + name)
    require(all(len(values) == 3 for group in (target, measured, saved) for values in group.values()),
            label + " three pose components")
    for role, (x, y, yaw) in target.items():
        ax, ay, heading = measured[role]
        px, py, _, w, qx, qy, qz = raw[actors[role]]
        # The loose bolt reports its longitudinal Z axis. Other roles use local X.
        if role == "bolt":
            dx, dy = 2*(qx*qz + w*qy), 2*(qy*qz - w*qx)
        else:
            dx, dy = w*w + qx*qx - qy*qy - qz*qz, 2*(qx*qy + w*qz)
        raw_yaw = math.degrees(math.atan2(dy, dx))
        require(math.hypot(px-ax, py-ay) <= 1e-10 and abs((raw_yaw-heading+180) % 360-180) <= 1e-7,
                label + " raw pose and readback " + role)
        error = (ax - x, ay - y, (heading - yaw + 180) % 360 - 180)
        require(all(math.isclose(a, b, abs_tol=1e-10) for a, b in zip(error, saved[role])), label + " " + role)
        require(math.hypot(*error[:2]) < float(row["xy_tolerance_m"]), label + " XY " + role)
        require(abs(error[2]) < float(row["yaw_tolerance_deg"]), label + " yaw " + role)
    require(math.isclose(max(math.hypot(*delta[:2]) for delta in saved.values()), float(row["max_xy_error_m"]),
                         abs_tol=1e-10) and
            math.isclose(max(abs(delta[2]) for delta in saved.values()), float(row["max_yaw_error_deg"]),
                         abs_tol=1e-10), label + " maximum pose error")
    footprints = list(geometry["groups"])
    if row["stage"] == "LayFlatPanel":
        footprints.append("receiving zone")
    expected_edges = {role + "/table" for role in footprints}
    expected_pairs = {a + "/" + b for a, b in combinations(footprints, 2)}
    margins = {}
    for field, minimum, expected in (("table_margins_m", 0.0, expected_edges),
                                     ("pair_clearances_m", 0.020 if family == "pipette" else 0.0, expected_pairs)):
        values = json.loads(row[field])
        require(values.keys() == expected, label + " " + field + " coverage")
        require(all(math.isfinite(gap) and gap >= minimum - 1e-7 for gap in values.values()), label + " " + field)
        margins.update(values)
    nearest = row["nearest_pair"]
    require(nearest in margins and math.isclose(margins[nearest], min(margins.values()), abs_tol=1e-10) and
            math.isclose(margins[nearest], float(row["projected_gap_m"]), abs_tol=1e-10), label + " nearest clearance")
    require(float(row["required_table_margin_m"]) == 0.0 and
            float(row["required_pair_clearance_m"]) == (0.020 if family == "pipette" else 0.0),
            label + " required clearances")


def check_restore(profile, manifest, baseline):
    directory = profile / "verification/restore"
    result = load(directory / "summary.json")
    require((result["source"], result["tree"]) == (manifest["tested_source"], manifest["tested_tree"]), "restore version")
    require(result["previous_head"] == manifest["prior_online_head"], "restore baseline")
    rows = load(directory / "rows.json")
    with (profile / "operator_points.csv").open(encoding="utf-8", newline="") as f:
        stages = {r["stage"] for r in csv.DictReader(f)}
    expected = {(stage, mode, obs, tuple(order), form) for stage in stages
                for mode in ("wide", "rectangular") for obs in ("state", "state_dict")
                for order in ([0, 2], [2, 0])
                for form in (["dict", "flat"] if order == [0, 2] else
                             ["dict", "flat", "checkpoint"] + (["legacy-aliases"] if profile.name == "pipette" else []))}
    seen = set()
    for row in rows:
        key = row["stage"], row["profile"], row["observation_mode"], tuple(row["order"]), row["state_format"]
        seen.add(key)
        require(row["passed"] and not row["held_changes"] and row["held_record_and_streams"], str(key))
        require(max(row["physical_error"], row["selected_observation_error"], row["held_observation_error"],
                    *row["selected_pose_errors"]) < 2e-5, str(key) + " physical/observation error")
        require(len(row["targets_xy_m"]) == len(row["readback_xy_m"]) == 3, str(key) + " scene count")
        require(all(len(xy) == 2 and all(math.isfinite(x) for x in xy)
                    for xy in row["targets_xy_m"] + row["readback_xy_m"]), str(key) + " XY coordinates")
        for i in (0, 2):
            require(max(abs(a-b) for a,b in zip(row["targets_xy_m"][i], row["readback_xy_m"][i])) < 2e-5,
                    str(key) + " actor readback")
    require(len(rows) == len(expected) and seen == expected, "three-scene order coverage")
    if profile.name in ("furniture", "nut_bolt"):
        transfers = load(directory / "checkpoints.json")
        cases = {"verified", "raw", "wrong-state", "wrong-record", "wrong-stream", "wrong-profile"}
        require({(r["profile"],r["case"]) for r in transfers} ==
                {(m,c) for m in ("wide","rectangular") for c in cases} and len(transfers) == 12, "checkpoint coverage")
        for row in transfers:
            require(row["passed"], row["case"])
            if row["case"] in ("verified", "raw"):
                require(row["initial_transfer"]["accepted"] and row["success_next_step"] and
                        row["immediately"]["receiver_preserved"] and not row["immediately"]["accepted"], row["case"])
                require(row["next_step"]["accepted"] == (row["case"] == "verified"), row["case"] + " resumed transfer")
            else:
                require(row["scene_preserved"] and "checkpoint" in row["reason"], row["case"] + " rejection")
    if profile.name == "pipette":
        parked = load(directory / "parking.json")
        cases = {"parked", "off-stand", "parked-at-597", "off-stand-at-597", "tube-out", "linear-motion",
                 "angular-motion", "plunger-down", "hand-at-body"}
        require(len(parked) == 2 * len(cases) and {(r["profile"], r["case"]) for r in parked} ==
                {(m,c) for m in ("wide","rectangular") for c in cases}, "parking coverage")
        for row in parked:
            obs, case = row["observed"], row["case"]
            require(row["native_success"] and row["donor_preserved"] and row["passed"] and
                    row["accepted"] == case.startswith("parked"), case)
            require(all(obs["tube_guides"]) == (case != "tube-out") and
                    (row["accepted"] or row["receiver_unchanged"]), case + " guides/receiver")
            if case.endswith("at-597"):
                require(obs["terminal_step"] == 597, case)
            if case.startswith("off-stand"):
                require(not obs["stepped_native_returned"], case + " return")
    commands = load(directory / "commands.json")
    require(commands["source"] == result["source"] and commands["runs"] and
            all(r["exit_code"] == 0 for r in commands["runs"]), "current command exits")
    for name, entry in result["baseline_comparisons"].items():
        require(entry["current_sha256"] == entry["previous_sha256"] == digest(baseline / name), name + " comparison")
    require({"points.csv", "geometry.json", "wide-representative.json", "rectangular-representative.json"}
            <= result["baseline_comparisons"].keys(), "current comparison coverage")
    metadata = load(directory / "inputs.json")
    require(len(metadata) == 2 * len(stages) and {(r["profile"], r["stage"]) for r in metadata} ==
            {(m, s) for m in ("wide", "rectangular") for s in stages}, "public checkpoint inputs")
    for r in metadata:
        require(all(r[k] for k in ("passed", "verified_mirror", "raw_clears_mirror",
                                   "direct_write_clears_record", "numpy_checkpoint")), str(r))
    expected_cases = {(s, m, seed, moment) for m in ("native", "wide", "rectangular")
                      for s in (stages if m == "native" else stages | {"overview"})
                      for seed in (0, 5, 17) for moment in ("reset", "hold")}
    flat = load(directory / "flat.json")
    forms = {"complete", "physical-only", "extra-field"}
    forms |= {"pipette": {"legacy-4"}, "nut_bolt": {"legacy-19", "legacy-20", "legacy-22"}}.get(profile.name, set())
    expected_flat = {(s, m, form) for s in stages for m in ("wide", "rectangular") for form in forms}
    require({(r["stage"], r["profile"], r["case"]) for r in flat} == expected_flat and len(flat) == len(expected_flat),
            "flat format coverage")
    for row in flat:
        passed = (row["refused"] and row["scene_preserved"] if row["case"] == "extra-field"
                  else row["max_state_error"] <= 2e-5)
        require(row["passed"] and passed, str((row["stage"], row["profile"], row["case"])))
    snapshots = load(directory / "fingerprints.json")
    parity = load(directory / "parity.json")
    require(snapshots["source"] == result["source"] and parity["family_source"] == result["source"]
            and parity["integrated_source"] == result["combined_source"], "snapshot revisions")
    def case(r):
        return r["stage"], r["profile"], r["seed"], r["moment"]
    seen = set()
    require(len(snapshots["rows"]) == len(parity["cases"]) == len(expected_cases), "reset and hold denominator")
    for row, compare in zip(snapshots["rows"], parity["cases"]):
        key = case(row)
        seen.add(key)
        channels = row["channels"]
        require(key == case(compare) and compare["channel_count"] == len(channels) and
                "info/success" in channels and any(k.startswith("state/") for k in channels), str(key))
        fingerprint = sha256(json.dumps(channels, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        require(compare["previous"] == compare["member"] == compare["integrated"] == fingerprint, str(key))
    require(seen == expected_cases, "native and profile stage, moment and seed coverage")
    for scope in ("cpu", "gpu", "integration", "combined-gpu"):
        runs = [r for r in commands["runs"] if r["campaign"] == scope]
        require(runs and all(r["source"] == (result["combined_source"] if scope in
                ("integration", "combined-gpu") else result["source"]) for r in runs), scope)
        for run in runs:
            if run["tag"].startswith("test_"):
                require(run["tests"] > 0 and run["skipped"] == 0, run["command"])
    require(result["three_scene_rows"] == len(rows) and result["commands"] == len(commands["runs"]),
            "published restore and command totals")
    return dict(source=result["source"], three_scene_restores=len(rows), snapshots=len(seen),
                checkpoint_inputs=len(metadata), commands=len(commands["runs"]))


def check_platforms(directory, manifest):
    identity = manifest.get("clean_checkouts")
    require(identity and identity.get("head"), "clean checkout receipt identity")
    receipts = load(directory / "platforms/clean-checkouts.json")
    before = load(directory / "before/windows-autocrlf.json")
    require(before["head"] == manifest["prior_online_head"] and before["exit_code"] != 0 and
            before["stderr"].rstrip().endswith("docs/variation/position_profiles/build_review.py"), "Windows control")
    expected = {("Linux", "true"), ("Linux", "false"), ("Windows", "true")}
    seen = set()
    for row in receipts["runs"]:
        require(row["head"] == receipts["delivery_head"] == identity["head"] and
                row["clean"] and row["exit_code"] == 0, "clean checkout version and exit")
        require(json.loads(row["stdout"])["source"] == manifest["tested_source"], "clean checkout tested source")
        platform = row["platform"].split("-", 1)[0]
        seen.add((platform, row["autocrlf"]))
    require(len(receipts["runs"]) == len(expected) and seen == expected, "platform checkout coverage")
    return sorted([list(pair) for pair in seen])


def check_browser(evidence, visual, browser, landing_page, points, figures, frames):
    require(browser["page_sha256"] == digest(evidence / "index.html") and not browser["script_errors"], "offline page")
    expected_views = {"desktop.png": (1440, 960), "phone.png": (390, 844)}
    require(len(browser["viewports"]) == len(expected_views) and
            {v["screen"]: tuple(v["viewport"]) for v in browser["viewports"]} == expected_views,
            "desktop and phone viewport coverage")
    labels = {"desktop.png": r"!\[Current desktop review\]", "phone.png": r"(?<!!)\[Phone view\]"}
    refused = {r["sample_id"] for r in points if r["accepted"] == "False"}
    for view in browser["viewports"]:
        name = view["screen"]
        picture = visual / name
        links = re.findall(labels[name] + r"\(([^)]+)\)", landing_page)
        require(len(links) == 1 and (evidence / links[0]).resolve() == picture.resolve(),
                "current README screenshot " + name)
        with Image.open(picture) as screen:
            require(screen.size == expected_views[name], "screenshot dimensions " + name)
        require(not view["missing"] and view["decoded_charts"] == figures and
                view["decoded_action_frames"] == frames and
                digest(picture) == view["screen_sha256"], "browser viewport")
        link = unquote(view["deep_link"])
        require(0 < view["page_width"] <= expected_views[name][0] and
                view["empty"] == "0 matching rows" and view["unknown_and_malformed_links"] == 2 and
                view["named_queries"] > 0 and view["joint_request_links"] > 0 and
                view["pagination"].endswith(f" of {len(points)} rows") and
                view["refusal_filter"].endswith(f" of {len(refused)} rows") and
                link.startswith("#sample=") and link[len("#sample="):] in refused,
                "point lookup in " + name)


def run_check(script, *arguments):
    process = subprocess.run([sys.executable, "-B", str(script), *arguments], capture_output=True,
                             text=True, encoding="utf-8", errors="replace")
    require(process.returncode == 0, script.name + " " + process.stderr.strip())
    return json.loads(process.stdout)


def check_checkpoint_repair(profile, manifest):
    directory = profile / "verification/checkpoint-repair"
    receipt = load(directory / "receipt.json")
    require(receipt["family"] == profile.name and len(receipt["tested_commit"]) == 40
            and receipt["base"] == manifest["target_main"], "checkpoint repair source")
    artifacts = {name: load(directory / name) for name, wanted in receipt["artifacts"].items()
                 if digest(directory / name) == wanted}
    require(set(artifacts) == set(receipt["artifacts"]), "checkpoint repair artifact digest")
    rows = artifacts["windows-inputs.json"]
    stages = {r["stage"] for r in load(profile / "verification/restore/inputs.json")}
    expected = {(stage, mode, obs) for stage in stages for mode in ("rectangular", "wide")
                for obs in ("state", "state_dict")}
    require(len(rows) == len(expected) and {(r["stage"], r["profile"], r["observation_mode"]) for r in rows} == expected
            and all(r["passed"] and r["exit_code"] == 0 and r["native_cached_observation"] and
                    len(r["rejection_controls"]) == 6 and all(c["passed"] and c["preserved"] and c["reason"]
                    for c in r["rejection_controls"]) for r in rows), "checkpoint repair Windows rows")
    cuda = artifacts["cuda-rows.json"]
    def case(r):
        return (r["stage"], r["profile"], r["observation_mode"], tuple(r["order"]), r["state_format"],
                r["cached_observation"])
    expected_cuda = {case(r) for r in load(profile / "verification/restore/rows.json")}
    require(len(cuda) == len(expected_cuda) and {case(r) for r in cuda} == expected_cuda
            and all(r["passed"] for r in cuda), "checkpoint repair CUDA rows")
    if profile.name == "pipette":
        for mode in ("wide", "rectangular"):
            normal, late = artifacts[f"phase-{mode}.json"]
            require(normal["passed"] and normal["receiver"] == dict(step=0, stage=1, second_press=False, success=False)
                    and late["passed"] and late["receiver_unchanged"] and late["native_tube_press"]
                    and late["observed"]["stage"] == 3, "checkpoint repair pipette transfer")
    ledger = directory / "points.csv.gz"
    require(digest(ledger) == receipt["compressed_ledger_sha256"]
            and sha256(gzip.decompress(ledger.read_bytes())).hexdigest() == receipt["uncompressed_ledger_sha256"],
            "checkpoint repair boundary ledger")
    with gzip.open(ledger, mode="rt", encoding="utf-8", newline="") as handle:
        counts = Counter(r["result"] for r in csv.DictReader(handle))
    summary = receipt["summary"]
    require(counts == {"expected acceptance": summary["expected_accepts"],
                       "expected rejection": summary["expected_refusals"]}, "checkpoint repair positions")
    require(all(r["passed"] for r in artifacts["flat.json"])
            and all(r["exit_code"] == 0 and r["ran"] == r["expected"] and r["skipped"] == 0
                    for r in artifacts["units.json"]), "checkpoint repair state and unit controls")
    return receipt


def check(root, family):
    profile = root / "docs/variation/position_profiles" / family
    results = profile / "verification/final"
    evidence = root / "docs/variation/evidence" / (family + "_workspace") / "boundary-review"
    manifest = load(evidence / "review-manifest.json")
    summary = load(results / "summary.json")
    baseline = manifest["baseline_campaign"]
    require(baseline["tested_source"] == summary["source"] and baseline["tested_tree"] == summary["tree"], "source identity")
    restore = check_restore(profile, manifest, results)
    repair = check_checkpoint_repair(profile, manifest)
    updated = dict(repair["changed_file_sha256"])
    updated["docs/variation/position_profiles/verify_delivery.py"] = repair["delivery_verifier_sha256"]
    current_code = {**manifest["profile_code_sha256"], **updated}
    # The historical manifest also lists some source files relative to the
    # evidence directory. Resolve both references to the same physical file.
    for folder, entries in ((root, current_code), (evidence, manifest["paths"])):
        for name, wanted in entries.items():
            path = (folder / name).resolve()
            require(path.is_relative_to(root), name)
            relative = path.relative_to(root).as_posix()
            require(digest(path) == updated.get(relative, wanted), name)
    with (results / "points.csv").open(encoding="utf-8", newline="") as handle:
        points = list(csv.DictReader(handle))
    require(len({r["sample_id"] for r in points}) == len(points), "duplicate sample ID")
    geometry = load(results / "geometry.json")
    for row in points:
        check_point(row, geometry[row["uid"]], family)
    counts = Counter(r["result"] for r in points)
    totals = dict(total=len(points), accept=counts["expected acceptance"], reject=counts["expected rejection"], mismatch=counts["mismatch"])
    require(totals == summary["points"], "point totals")
    paired = load(results / "paired.json")
    require(len(paired) == summary["paired"] and all(r["passed"] and not r["held_changes"]
            and not r["displaced_by_10mm"]["passed"] for r in paired), "paired reset controls")
    faults = load(results / "faults.json")
    require(len(faults) == 9 and len({r["fault"] for r in faults}) == 9 and all(r["passed"] for r in faults), "fault controls")
    commands = 0
    for name, key in (("cpu-commands.json", "source"), ("gpu-commands.json", "source"),
                      ("combined/combined-commands.json", "combined_source")):
        ledger = load(results / name)
        require(ledger["source"] == summary[key] and ledger["runs"], name + " version")
        for run in ledger["runs"]:
            require(run["exit_code"] == 0, run["command"])
        commands += len(ledger["runs"])
    require(summary["command_exits"] == dict(passed=commands, total=commands), "command totals")
    suites = summary["existing_family_tests"]
    for filename, version, stat in (("family-unit-tests.json", "source", "family_passed"),
                                    ("integrated-unit-tests.json", "combined_source", "combined_passed")):
        units = load(results / filename)
        require(units["source"] == summary[version] and units["failed_suites"] == units["skipped"] == 0, filename)
        require(len(units["runs"]) == suites["files"] and sum(r["ran"] for r in units["runs"]) == suites[stat], filename)
    reviewed_figures = load(results / "figure-reproduction.json")
    require(reviewed_figures["pdf_pages"] == summary["figures"], "PDF chart count")
    for filename, expected_hash in reviewed_figures["matched_files"].items():
        require(digest(results / filename) == expected_hash, filename)
    actions = load(profile / "actions.json")
    require(digest(profile / "actions.npz") == actions["actions_sha256"], "action archive")
    expected_cases = {(profile_name, case) for profile_name in ("wide", "rectangular") for case in actions["cases"]
                      if profile_name == "wide" or not case.startswith("outer")}
    require({(item["profile"], item["case"]) for item in summary["actions"]} == expected_cases, "action case coverage")
    for item in summary["actions"]:
        result = load(results / item["file"])
        expected = actions["cases"][result["case"]]
        require(result["passed"] and result["actions_sha256"] == actions["actions_sha256"], item["file"])
        require(len(result["rows"]) == len(expected) == item["passed"], item["file"] + " stages")
        for r, trial in zip(result["rows"], expected):
            require(r["stage"] == trial["stage"] and r["native_success"] and r["passed"], item["file"])
            require(("handoff" in r) == trial["transfer"], item["file"] + " handoff")
            expected_guide = True if family == "pipette" else None
            require(r["guide_passed"] is expected_guide, item["file"] + " guide")
    comparison = load(results / "combined/compare.json")
    require(comparison["tree"] == summary["combined_tree"] and comparison["members"][family] == summary["source"], "combined version")
    require(len(comparison["matched_files"]) == 5, "combined file coverage")
    registry = load(results / "combined/registry.json")
    require(registry["passed"], "combined registry")
    for item in comparison["matched_files"].values():
        require(item["family_sha256"] == item["combined_sha256"] == digest(results / "combined" / item["file"]), item["file"])
    gallery = results / "action-frames"
    recording = load(gallery / "frames.json")
    require(recording["passed"] and recording["full_receipt_equal"] and
            digest(results / recording["headless_receipt"]) == recording["headless_sha256"], "rendered replay")
    for frame in recording["frames"]:
        picture = gallery / frame["file"]
        with Image.open(picture) as image:
            require(digest(picture) == frame["sha256"] and sha256(image.tobytes()).hexdigest() == frame["rgb_sha256"], frame["file"])
    visual = profile / "verification/restore/visual"
    browser = load(visual / "browser.json")
    check_browser(evidence, visual, browser, (evidence / "README.md").read_text(encoding="utf-8"),
                  points, summary["figures"], len(recording["frames"]))
    controls = run_check(profile.parent / "verify_delivery_controls.py", family)
    require(controls == load(profile / "verification/restore/delivery-controls.json"), "point and page control receipt")
    extra = {"delivery_controls": {k: controls[k] for k in ("positive", "rejected")}}
    if family == "nut_bolt":
        extra["notebook_sources"] = run_check(profile / "verify_notebooks.py")
    platforms = check_platforms(profile / "verification/restore", manifest)
    return dict(family=family, platforms=platforms, source=manifest["tested_source"], baseline_source=summary["source"], restore=restore, points=totals, evidence_hashes=len(manifest["paths"]),
                source_hashes=len(current_code), checkpoint_repair_source=repair["tested_commit"], commands=commands, reset_directions=len(paired),
                faults=len(faults), integrated_matches=len(comparison["matched_files"]),
                stage_frames=len(recording["frames"]), browser_sizes=len(browser["viewports"]), **extra)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=("furniture", "office", "pipette", "nut_bolt"))
    args = parser.parse_args()
    print(json.dumps(check(Path(__file__).resolve().parents[3], args.family), indent=2))
