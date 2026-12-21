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
                    for column in ("xy_component_error_m", "yaw_error_deg", "support_z_error_m",
                                   "rotation_error_deg", "tip_error_m"):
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

    def test_pose_and_support_controls(self):
        for family in families():
            path = evidence_directory(family) / "final/current/audit"
            summary = json.loads((path / "summary.json").read_bytes())
            for section in (summary["pose_controls"], summary["support_cpu"]["controls"]):
                self.assertIn("positive", section)
                for name, test in section.items():
                    self.assertEqual(test["accepted"], name == "positive", (family, name))
            names = dict(furniture={"panel_pitch"}, office=set(), pipette={"lost_tilt"},
                         nut_bolt={"upright", "axial_spin"})
            self.assertEqual(set(summary["pose_controls"]),
                             names[family] | {"positive", "raised", "sunk", "local_roll"})
            for filename, section in (("support.json", "support_cpu"), ("angles.json", "yaw_cpu")):
                self.assertEqual(hashlib.sha256((path / filename).read_bytes()).hexdigest(),
                                 summary[section]["sha256"])

    def test_each_active_frame_and_quaternion_sign(self):
        from scipy.spatial.transform import Rotation

        for family in families():
            with ZipFile(evidence_directory(family) / "final/current/readbacks.zip") as z:
                stages = json.loads(z.read("cpu.json"))["stages"]
            for stage, block in stages.items():
                r = next(row for row in block["checks"] if row["legal"])
                args = family, stage, r["seed"], r["request"]
                for actor in audit(*args, r)["support_z_error_m"]:
                    with self.subTest(family=family, stage=stage, actor=actor):
                        copy = deepcopy(r)
                        pose = copy["poses_xyz_wxyz"][actor]
                        pose[3:] = [-v for v in pose[3:]]
                        self.assertTrue(audit(*args, copy)["passed"])
                        pose[2] += .05
                        self.assertFalse(audit(*args, copy)["passed"])
                        pose[2] -= .05
                        rot = Rotation.from_quat(pose[4:] + [pose[3]]) * Rotation.from_euler("x", 35, degrees=True)
                        q = rot.as_quat().tolist()
                        pose[3:] = [q[-1]] + q[:3]
                        self.assertFalse(audit(*args, copy)["passed"])

    def test_collision_support_missing_or_modified(self):
        from tools.variation.position_profiles.support_audit import check_support

        for family in families():
            source = evidence_directory(family) / "final/current/audit"
            for row in json.loads((source / "angles.json").read_bytes())["checks"][:1]:
                for held in (False, True):
                    check_support(family, row, held)
                    for field, value in (("bottom_z_mm", float("nan")), ("table_edge_mm", 0),
                                         ("bottom_z_mm", 100), ("shape_count", 0)):
                        copy = deepcopy(row)
                        state = copy["held_state" if held else "reset_state"]
                        next(iter(state["geometry"].values()))[field] = value
                        with self.assertRaises(ValueError):
                            check_support(family, copy, held)

    def test_embedded_and_nested_recordings(self):
        import gzip
        from io import BytesIO
        from tools.variation.position_profiles.verify_media import inspect_file

        inspect_file("still.html", b"data:image/png;base64,AA==")
        for payload in (b"data:" + b"video/mp4;base64,AA==", b"1234ftypisom", b"DATA: " + b"VIDEO/WEBM"):
            with self.assertRaises(ValueError):
                inspect_file("old.html", payload)
            buf = BytesIO()
            with ZipFile(buf, "w") as z:
                z.writestr("inner.gz", gzip.compress(payload))
            with self.assertRaises(ValueError):
                inspect_file("evidence.zip", buf.getvalue())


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
