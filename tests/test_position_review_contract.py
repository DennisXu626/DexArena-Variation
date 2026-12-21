"""Offline guards for both a one-family checkout and the integrated position package."""
import csv
import unittest

from tools.variation.position_profiles import PROFILES, families
from tools.variation.position_profiles.review import evidence_directory
from tools.variation.position_profiles.review_points import boundaries
from tools.variation.position_profiles.verify import TARGETS, reference_point, without_location
from tools.variation.position_profiles.verify_sampling import cases


class OperatorInputs(unittest.TestCase):
    def test_short_reference_exists_and_can_be_moved(self):
        self.assertIn("rectangular", PROFILES)
        for family in families():
            with (evidence_directory(family) / "operator_points.csv").open(encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), len({(r["stage"], r["case"]) for r in rows}))
            for stage in {r["stage"] for r in rows} - {"Long"}:
                point = reference_point(stage, [r for r in rows if r["stage"] == stage])
                role = TARGETS[stage][0]
                partial = without_location(point, role)
                self.assertEqual(len(partial), len(point)-1)
                self.assertFalse({role+"_uv", role+"_xy_m"} & partial.keys())

    def test_coordinate_representations_are_exclusive(self):
        for bad in ({}, {"cup_uv": [.5, .5], "cup_xy_m": [0, 0]}):
            with self.assertRaises(ValueError):
                without_location(bad, "cup")

    def test_long_bolt_starts_free(self):
        points = list(cases("nut_bolt", "Long", "rectangular"))
        self.assertTrue(points)
        for p in points:
            self.assertIn("bolt_uv", p)
            self.assertNotIn("axis_uv", p)

    def test_boundaries_move_one_root_at_a_time(self):
        cases_to_run = list(boundaries("office", {"mouse": [[0, 0], [1, 1]], "keyboard": [[1, 1], [2, 2]]}))
        self.assertEqual(len(cases_to_run), 26)
        self.assertEqual(sum(not legal for _, _, legal in cases_to_run), 8)
        self.assertEqual(cases_to_run[0][1], cases_to_run[-1][1])
        for name, point, legal in cases_to_run[1:-1]:
            role = name.split(".")[0]
            other = "keyboard" if role == "mouse" else "mouse"
            self.assertEqual(point[other+"_xy_m"], cases_to_run[0][1][other+"_xy_m"])
