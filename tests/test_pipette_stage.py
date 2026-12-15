"""Offline invariants of the stage operator package and its original physical receipts."""
import csv
from hashlib import sha256
from html.parser import HTMLParser
import json
import math
from pathlib import Path
import unittest
from xml.etree import ElementTree

from PIL import Image

from tools.variation.display_camera import calibration
from tools.variation.position_profiles.pipette_candidate import BOUNDS, HISTORY, current

FAMILY = Path(__file__).resolve().parents[1] / "docs/variation/position_profiles/pipette"
PAGE = FAMILY.parents[1] / "evidence/pipette_workspace/boundary-review"
STAGE = PAGE / "stage"
SCOPE = FAMILY / "screen/global-coarse/edge-coverage/reset-safe"


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


class TestPipetteStage(unittest.TestCase):
    def test_single_source_and_signed_coarse_scope(self):
        scope = read(SCOPE / "certificate.json")
        self.assertEqual(current()["rect_mm"], scope["rect_mm"])
        self.assertEqual(scope["gap_mm6"], 0)
        self.assertTrue(all(value >= 0 for value in scope["margins"].values()))
        proof = read(SCOPE / "proof/review.json")
        self.assertEqual(proof["certificate_sha256"], digest(SCOPE / "certificate.json"))
        self.assertEqual(proof["cells_sha256"], digest(SCOPE / "cells.npz"))
        for path in ("frames.json", "resets.json"):
            data = read(STAGE / path)
            self.assertTrue(data["reset_only"])
            self.assertEqual(data["current"], current())
            self.assertEqual(data["bounds_sha256"], digest(BOUNDS))
            self.assertEqual(data["history_sha256"], digest(HISTORY))
            self.assertEqual(data["make_kwargs"]["sim_backend"], "physx_cpu")
            self.assertEqual(data["make_kwargs"]["num_envs"], 1)

    def test_requests_readback_and_rejections(self):
        records = read(STAGE / "resets.json")["stages"]
        self.assertEqual(set(records), {"AspirateLiquid","DispenseLiquid","Long"})
        with (FAMILY / "operator_points.csv").open(newline="") as source:
            rows = list(csv.DictReader(source))
        self.assertEqual(len(rows), 10)
        self.assertEqual({r["case"] for r in rows}, {"anchor", "outer", "P1", "P2", "P3", "P4"})
        historical = [r for r in rows if r["case"] in ("anchor", "outer")]
        self.assertEqual(len(historical), 6)
        for row in historical:
            case = records[row["stage"]]["accepted"][row["case"]]
            self.assertEqual(case["request"], json.loads(row["point_json"]))
            self.assertEqual(case["seed"], int(row["seed"]))
        for stage in records.values():
            self.assertEqual(len(stage["refused"]), 20)
            self.assertTrue(all(row["reason"] for row in stage["refused"]))
            accepted = stage["accepted"]
            self.assertEqual(len(accepted), 18)
            self.assertEqual(accepted["default"]["profile"]["mode"], "random")
            self.assertEqual(accepted["seeded"]["profile"]["layout"], accepted["repeated"]["profile"]["layout"])
            self.assertNotEqual(accepted["seeded"]["profile"]["layout"], accepted["subsequent"]["profile"]["layout"])
            self.assertEqual({accepted[f"hole_{i}"]["profile"]["layout"]["tube_hole"] for i in range(9)}, set(range(9)))
            for data in accepted.values():
                point = data["profile"]["layout"]
                measured = data["measured"]
                self.assertTrue(measured["passed"])
                self.assertLess(max(measured["xy_errors_mm"].values()), .01)
                self.assertLess(abs(measured["stand_yaw_deg"]-point["stand_yaw_deg"]), .001)
                self.assertLess(abs(measured["rack_yaw_deg"]-point["rack_yaw_deg"]), .001)
                angle = math.radians(point["rack_yaw_deg"])
                i = point["tube_hole"]
                local = complex(i%3-1, i//3-1) * .035
                target = complex(*point["rack_xy_m"]) + local * complex(math.cos(angle), math.sin(angle))
                tube = complex(*measured["poses_xyz_wxyz"]["test_tube"][:2])
                self.assertLess(abs(tube-target), .00001)

    def test_final_ranges_match_the_runtime_and_robot_view(self):
        guides = [(FAMILY / name).read_text(encoding="utf-8") for name in ("README.md", "final/README.md")]
        figure = ElementTree.parse(FAMILY / "final/rectangles.svg")
        boxes = figure.findall("{*}rect[@x]")
        self.assertEqual(len(boxes), 3)
        self.assertEqual(len(figure.findall("{*}polygon")), 3)
        self.assertEqual(len(figure.findall("{*}polyline")), 3)
        roles = (("rack", "试管架"), ("stand", "枪架"), ("cup", "样品杯"))
        bounds = current()["rect_mm"]
        for (role, label), box in zip(roles, boxes):
            x, y, xmax, ymax = bounds[role]
            row = f"| {label} | [{x}, {xmax}] | [{y}, {ymax}] | {xmax-x} × {ymax-y} |"
            for text in guides:
                self.assertIn(row, text)
            # Office Desk scale: world +X is up and +Y is left.
            expected = (605 - .49*ymax, 298 - .49*xmax, .49*(ymax-y), .49*(xmax-x))
            for attr, value in zip(("x", "y", "width", "height"), expected):
                self.assertAlmostEqual(float(box.get(attr)), value, delta=.005)

    def test_raw_main_frames_and_relative_links(self):
        cases = read(STAGE / "frames.json")["stages"]["Long"]["accepted"]
        self.assertEqual(set(cases), {"anchor","outer"})
        for name, row in cases.items():
            meta = row["main_camera"]
            frame = STAGE / (name + ".png")
            self.assertEqual(meta, read(frame.with_suffix(".json")))
            self.assertEqual(meta["sha256"], digest(frame))
            self.assertEqual(meta["calibration"]["expected"], calibration("still"))
            self.assertEqual(meta["step"], 0)
            with Image.open(frame) as image:
                self.assertEqual(image.size, (1024,1024))
                image.verify()

        class Links(HTMLParser):
            def handle_starttag(self, tag, attrs):
                for key, value in attrs:
                    if key in ("href","src"):
                        links.add(value)

        links = set()
        Links().feed((PAGE / "index.html").read_text(encoding="utf-8"))
        self.assertTrue({"stage/coarse.png","stage/rectangles.png","stage/anchor.png","stage/outer.png"} <= links)
        self.assertIn("../../../position_profiles/pipette/final/rectangles.svg", links)
        for item in links:
            self.assertTrue((PAGE / item).is_file(), item)
