"""Replay the actual negative controls without simulation or writing to the archive."""
from copy import deepcopy
import csv
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from tools.variation.position_profiles import families
from tools.variation.position_profiles.audit_readbacks import validate
from tools.variation.position_profiles.request_audit import audit, point
from tools.variation.position_profiles.review import evidence_directory


class FixedRequests(unittest.TestCase):
    def test_archives_and_negative_controls(self):
        for family in families():
            with self.subTest(family=family), TemporaryDirectory() as folder:
                source = evidence_directory(family) / "final/current/audit"
                output = Path(folder)
                result = validate(family, output, source / "angles.json")
                for name, test in result["controls"].items():
                    self.assertEqual(test["accepted"], name == "original", name)
                # Verify original bytes separately. Last digits of rotation math
                # can vary across BLAS and libm implementations.
                original = (source / "points.csv").read_bytes()
                digest = json.loads((source / "summary.json").read_bytes())["points_sha256"]
                self.assertEqual(hashlib.sha256(original).hexdigest(), digest)
                with (output / "points.csv").open(encoding="utf-8", newline="") as stream:
                    actual = list(csv.DictReader(stream))
                saved = list(csv.DictReader(original.decode("utf-8").splitlines(keepends=True)))
                self.assertEqual(len(saved), len(actual))
                for left, right in zip(saved, actual):
                    for column in ("xy_component_error_m", "yaw_error_deg"):
                        a, b = (json.loads(row.pop(column) or "{}") for row in (left, right))
                        self.assertEqual(a.keys(), b.keys())
                        for actor in a:
                            self.assertAlmostEqual(a[actor], b[actor], delta=1e-10)
                    self.assertEqual(left, right)

    def test_every_active_stage_requires_all_target_actors(self):
        for family in families():
            with ZipFile(evidence_directory(family) / "final/current/readbacks.zip") as z:
                stages = json.loads(z.read("cpu.json"))["stages"]
            for stage, block in stages.items():
                row = block["checks"][0]
                args = family, stage, row["seed"], row["request"]
                original = audit(*args, row)
                self.assertTrue(original["passed"])
                for actor in original["xy_component_error_m"]:
                    copy = deepcopy(row)
                    del copy["poses_xyz_wxyz"][actor]
                    self.assertFalse(audit(*args, copy)["passed"], (stage, actor))

    def test_uv_endpoints_and_invalid_inputs(self):
        bounds = {"part": [[-.5, .2], [.3, .8]]}
        self.assertEqual(point({"part_uv": [0, 1]}, "part", bounds).tolist(), [-.5, .8])
        for request in ({"part_uv": [0, 1], "part_xy_m": [0, .3]}, {"part_uv": [-.1, .1]},
                        {"part_xy_m": [0, float("nan")]}, {"part_xy_m": [0]}, {}):
            with self.assertRaises(ValueError):
                point(request, "part", bounds)

    def test_yaw_layout_and_pose_cannot_move_together(self):
        for family in families():
            with ZipFile(evidence_directory(family) / "final/current/readbacks.zip") as z:
                rows = json.loads(z.read("cpu.json"))["stages"]["Long"]["checks"]
            centre = next(r for r in rows if r["case"] == "all.center")
            other = json.loads((evidence_directory(family) / "final/current/audit/angles.json").read_bytes())
            moved = other["checks"][1]
            copy = dict(centre, layout=moved["layout"], poses_xyz_wxyz=moved["poses_xyz_wxyz"])
            self.assertFalse(audit(family, "Long", centre["seed"], centre["request"], copy)["passed"])
