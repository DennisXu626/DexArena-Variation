"""Office preview bounds, archived reset requests and measured device poses."""
import csv
import importlib.util
import json
from unittest import TestCase

from tools.variation.position_profiles.office_preview_review import (
    BASE, HISTORY, LIVE, PREVIEW, VIEW, read, verify,
)


class PreviewTests(TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("workspace", BASE / "tasks/office_desk/position_workspace.py")
        cls.api = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.api)

    def test_both_reset_routes_and_display_poses(self):
        report = verify()
        self.assertEqual(report, read(VIEW / "review.json"))
        self.assertEqual(len(report["rows"]), 8)
        self.assertEqual(sum(report["approved_counts"].values()), 10)
        self.assertNotEqual(report["reviewed_mm"], report["preview_mm"])

    def test_unrecognized_physical_parent_or_outside_policy(self):
        with self.assertRaises(ValueError):
            self.api.validate_preview(read(PREVIEW), HISTORY.read_bytes()+b" ")
        for endpoint in (-19, -15, -338, -31):
            data = read(PREVIEW)
            data["rectangles_mm"]["mouse"][2] = endpoint
            with self.assertRaises(ValueError):
                self.api.validate_preview(data, HISTORY.read_bytes())
        data = read(PREVIEW)
        del data["rectangles_mm"]["laptop"]
        with self.assertRaises(ValueError):
            self.api.validate_preview(data, HISTORY.read_bytes())

    def test_final_is_an_integer_subset_of_preview(self):
        preview = self.api.validate_preview(read(PREVIEW), HISTORY.read_bytes())
        self.assertEqual(self.api.rectangular_workspace(), read(LIVE))
        for bad in ([-242, 499, -42, 639], [-242, 499, -102, 691],
                    [-242, 499, -102.5, 639], [-242, 499, -242, 639]):
            data = read(LIVE)
            data["rectangles_mm"]["keyboard"] = bad
            with self.assertRaises(ValueError):
                self.api.validate_final(data, preview)

    def test_default_sampling_and_explicit_layout_are_distinct(self):
        subject = self.api.OfficeWorkspace("laptop", 1)
        first, state = subject.prepare([0], None, {})
        self.assertEqual(subject.prepare([0], None, {})[0], first)
        subject.seeds, subject.counts, subject.episodes = state
        self.assertNotEqual(subject.prepare([0], None, {})[0], first)
        sheet = BASE / "docs/variation/position_profiles/office/operator_points.csv"
        with sheet.open(encoding="utf-8", newline="") as source:
            edge = next(r for r in csv.DictReader(source) if r["stage"] == "Long" and r["case"] == "edge")
        request = json.loads(edge["point_json"])
        native = {k.replace("_yaw_deg", "_yaw_offset_deg"): v for k, v in request.items()}
        values, after = subject.prepare([0], None, {"workspace_placement": {"0": native}})
        self.assertEqual(after[1], state[1])
        for role in ("laptop", "mouse", "keyboard"):
            self.assertEqual(values["_workspace_devices"]["0"][role],
                             [*native[role+"_xy_m"], native[role+"_yaw_offset_deg"]])
