"""Apply a controlled fault to the layout or measurement and run the published point checker."""
import argparse
from contextlib import nullcontext
import csv
from importlib import import_module
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from . import families, verify_boundaries as checker
from .runtime import PositionProfile


# Independent reference points in metres and degrees: a rotated panel-local offset,
# the native reversed mouse, a joined 78-degree cell and a measured receiving donor.
ANCHORS = {
    "furniture": ("InsertRail/wide/joint/-/panel-local rail at minus seven degrees", "rail", [-.258225825, -.353937152, -10]),
    "office": ("ClickMouse/wide/operator/-/center", "mouse", [-.222, -.6835, 180]),
    "pipette": ("AspirateLiquid/wide/operator/-/shared-cell", "stand", [-.220, -.210, 78]),
    "nut_bolt": ("SeatNut/wide/operator/-/recorded-boundary", "nut", [.160938233, -.425318360, -29.991837]),
}
REJECTIONS = {
    "furniture": "LayFlatPanel/rectangular/joint/-/rack at receiving-zone edge",
    "office": "OpenLaptop/wide/joint/-/zero at 180 mm",
    "pipette": "AspirateLiquid/rectangular/joint/-/cup-rack 19.9 mm envelope",
    "nut_bolt": "SeatNut/wide/joint/-/bounding-box corner",
}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("family", choices=families())
    p.add_argument("output", type=Path)
    args = p.parse_args()
    family = args.family
    spec = import_module("." + family, __package__)
    stage = next(iter(spec.STAGES))
    role = {"furniture": "rack", "office": "laptop", "pipette": "stand", "nut_bolt": "bolt"}[family]
    sample = f"{stage}/rectangular/operator/-/center"
    rows = []
    with TemporaryDirectory() as tmp:
        def run(fault, sample_id, context, expected, term=None):
            with context:
                code = checker.main([family, tmp, "--sample", sample_id])
            with (Path(tmp) / "points.csv").open() as f:
                row, = csv.DictReader(f)
            passed = code == expected and (term is None or term in row["reason"])
            rows.append(dict(fault=fault, exit_code=code, passed=passed, row=row))
            return row

        run("unaltered", sample, nullcontext(), 0)
        anchor_id, actor, target = ANCHORS[family]
        row = run("reference calculation", anchor_id, nullcontext(), 0)
        def agrees(field):
            x, y, yaw = json.loads(row[field])[actor]
            return max(abs(x-target[0]), abs(y-target[1])) < 3e-5 and abs((yaw-target[2]+180)%360-180) < .002
        rows[-1].update(reference=target, role=actor)
        rows[-1]["passed"] &= agrees("actual_xy_m_yaw_deg") and agrees("expected_xy_m_yaw_deg")

        original = spec.layout
        for label, axis in (("shift 10 mm", "X"), ("exchange X and Y", "Y"), ("rotate 12 degrees", "yaw")):
            def changed(stage, mode, draw):
                layout = original(stage, mode, draw)
                if mode != "rectangular" or not draw.request:
                    return layout
                if family in ("furniture", "office"):
                    values = layout[role]
                    angle_key = None
                elif family == "pipette":
                    values, angle_key = layout["stand_xy_m"], "stand_yaw_deg"
                else:
                    values, angle_key = layout["bolt_spawn_xy_m"], "bolt_spawn_yaw_deg"
                if axis == "X":
                    values[0] += .010
                elif axis == "Y":
                    values[0], values[1] = values[1], values[0]
                elif angle_key:
                    layout[angle_key] += 12
                else:
                    values[2] += 12
                return layout
            run(label, sample, patch.object(spec, "layout", changed), 1, role + "." + axis)

        outline = checker.outline
        def beyond_table(actor, index):
            return outline(actor, index) + [2., 0.]
        run("displaced collision outlines", sample, patch.object(checker, "outline", beyond_table), 1, "/table measured")
        with patch.object(checker, "separation", return_value=-.001):
            run("intersecting outlines", sample, nullcontext(), 1, "measured -0.001 m below")

        refused = REJECTIONS[family]
        run("expected geometry or profile refusal", refused, nullcontext(), 0)
        reset = PositionProfile.reset
        injected = {}
        def typo(env, seed=None, options=None):
            req = (options or {}).get("profile_layout", {}).get("0", {})
            if (req.get("component") == "outer" or req.get("axis_uv") == [1, 1] or
                    req.get("rack_uv") == [.5, 0] or "rack_xy_m" in req):
                bad = dict(req, rack_uy=[0., 0.])
                injected.update(bad)
                options = {**options, "profile_layout": {"0": bad}}
            return reset(env, seed=seed, options=options)
        row = run("misspelled field on refusal", refused, patch.object(PositionProfile, "reset", typo), 1, "rack_uy")
        rows[-1]["injected_request"] = injected
        rows[-1]["passed"] &= bool(injected) and row["actual_reason"] == "invalid_request" and row["rollback"] == "True"
    args.output.write_text(json.dumps(rows, indent=2) + "\n")
    passed = sum(r["passed"] for r in rows)
    print("Independent point checker controls", passed, "/", len(rows))
    return int(passed != len(rows))


if __name__ == "__main__":
    raise SystemExit(main())
