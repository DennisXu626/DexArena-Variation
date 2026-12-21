"""Cross-check fixed CPU witnesses and both new CUDA Long captures offline."""
from copy import deepcopy
from hashlib import sha256
import io
import json
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest
from zipfile import ZipFile

import numpy as np
from PIL import Image

from tools.variation.position_profiles import families
from tools.variation.position_profiles.audit_readbacks import validate
from tools.variation.position_profiles.request_audit import audit, errors, DEG_LIMIT, XY_LIMIT
from tools.variation.position_profiles.review import evidence_directory
from tools.variation.position_profiles.support_audit import check_support


def folder(family):
    return evidence_directory(family) / "final/current/audit"


class Associations(unittest.TestCase):
    def test_native_seed(self):
        for family in families():
            row = json.loads((folder(family) / "angles.json").read_bytes())["checks"][0]
            args = family, "Long", row["seed"], row["request"]
            self.assertTrue(audit(*args, row)["passed"])
            for value in (None, row["seed"] + 1, float(row["seed"])):
                altered = dict(row, native_reset_seed=value)
                self.assertFalse(audit(*args, altered)["passed"])
            del row["native_reset_seed"]
            self.assertFalse(audit(*args, row)["passed"])

    def test_reference_in_both_phases(self):
        from tools.variation.position_profiles.verify_boundaries import TABLE

        for family in families():
            row = json.loads((folder(family) / "angles.json").read_bytes())["checks"][0]
            for held in (False, True):
                phase = "held_state" if held else "reset_state"
                check_support(family, row, held, archived=True)
                for key in ["robot", *row[phase]["task_qpos"]]:
                    altered = deepcopy(row)
                    state = altered[phase]
                    q = state["robot_qpos"] if key == "robot" else state["task_qpos"][key]
                    q[0] += 1.
                    with self.assertRaisesRegex(ValueError, "reference mismatch"):
                        check_support(family, altered, held, archived=True)
                for actor in row[phase]["geometry"]:
                    altered = deepcopy(row)
                    g = altered[phase]["geometry"][actor]
                    xy = np.asarray(g["footprint_mm"]) + [1., 0.]
                    g.update(footprint_mm=xy.tolist(), table_edge_mm=float(min(
                        np.min(xy - 1000 * TABLE[0]), np.min(1000 * TABLE[1] - xy))))
                    with self.assertRaises(ValueError):
                        check_support(family, altered, held, archived=True)
                with self.assertRaisesRegex(ValueError, "Missing CPU reference"):
                    check_support(family, dict(row, case="unrecorded"), held, archived=True)

    def test_substitutions_at_archive_entry(self):
        for family in families():
            with TemporaryDirectory() as tmp:
                path = folder(family)
                original = json.loads((path / "support.json").read_bytes())
                for case in ("seed", "joint", "shape", "z", "missing"):
                    data = deepcopy(original)
                    r = next(x for x in data["checks"] if (x["stage"], x["case"]) == ("Long", "all.center"))
                    state = r["reset_state"]
                    actor = next(iter(state["geometry"]))
                    if case == "seed":
                        r["native_reset_seed"] += 66
                    elif case == "joint":
                        if family == "office":
                            state["task_qpos"]["laptop"][0] += 1.
                        else:
                            state["robot_qpos"][0] += 1.
                    elif case == "shape":
                        state["geometry"][actor].update(
                            footprint_mm=[[100, 100], [150, 100], [150, 150], [100, 150]], table_edge_mm=524.5)
                    elif case == "z":
                        r["poses_xyz_wxyz"][actor][2] += .03
                    else:
                        state["robot_qpos"].pop()
                    altered = Path(tmp) / "altered.json"
                    altered.write_bytes(json.dumps(data).encode())
                    with self.subTest(family=family, case=case), self.assertRaises(ValueError):
                        validate(family, Path(tmp), path / "angles.json", altered)

    if "pipette" in families():
        def test_tilted_gun(self):
            rows = json.loads((folder("pipette") / "tilt.json").read_bytes())["checks"]
            self.assertEqual([x["row"]["seed"] for x in rows], list(range(717, 729)))
            for item in rows:
                r = item["row"]
                self.assertTrue(audit("pipette", "Long", r["seed"], r["request"], r)["passed"])
                result = check_support("pipette", r)["pipette"]
                self.assertLess(result["bottom_error_mm"], .001)
                for offset in (-.11, .11):
                    copy = deepcopy(r)
                    copy["reset_state"]["geometry"]["pipette"]["bottom_z_mm"] += offset
                    with self.assertRaisesRegex(ValueError, "collision height for pipette"):
                        check_support("pipette", copy)

    if "nut_bolt" in families():
        def test_appearance_scope(self):
            rows = json.loads((folder("nut_bolt") / "appearance.json").read_bytes())["results"]
            self.assertEqual(len(rows), 8)
            for uid, (off, on) in rows.items():
                self.assertTrue(off["accepted"])
                self.assertEqual(off["records_after"], 0)
                self.assertEqual(on["accepted"], "Long" not in uid)
                if on["accepted"]:
                    self.assertEqual(on["records_after"], on["records_before"] + 1)
                else:
                    self.assertIn("three short tasks only", on["error"])

    if set(families()) & {"pipette", "nut_bolt"}:
        def test_long_pair_frames_and_states(self):
            for family in set(families()) & {"pipette", "nut_bolt"}:
                source = folder(family)
                pairs = json.loads((source / "long-pairs.json").read_bytes())
                self.assertEqual([r["selected"] for r in pairs], [0, 1])
                with ZipFile(source / "long-frames.zip") as z:
                    frames = {}
                    for name in z.namelist():
                        with Image.open(io.BytesIO(z.read(name))) as image:
                            frames[name] = np.asarray(image)
                        self.assertEqual(name, sha256(frames[name].tobytes()).hexdigest() + ".png")
                for r in pairs:
                    s, h = r["selected"], r["held"]
                    self.assertEqual(h, 1 - s)
                    self.assertTrue(r["passed"] and r["all_selected_poses_match"])
                    self.assertFalse(r["displaced_by_10mm"]["passed"])
                    self.assertEqual(r["state_before"][h], r["state_after"][h])
                    self.assertEqual(r["held_hashes_before"], r["held_hashes_after"])
                    self.assertEqual(len(r["held_hashes_before"]), 23)
                    self.assertEqual(r["state_after"][s]["task_state"], r["full_state"]["task_state"])
                    self.assertEqual(r["state_after"][s]["elapsed"], 0)
                    self.assertEqual(r["state_after"][h]["elapsed"], 1)
                    reply = r["selected_record"]
                    self.assertEqual(reply["request"], r["request"])
                    self.assertEqual(reply["seed"], r["seed"])
                    for metric, vals in errors(family, "Long", r["request"], reply).items():
                        for value in vals.values():
                            self.assertLess(value, DEG_LIMIT if metric.endswith("_deg") else XY_LIMIT)
                    self.assertEqual(len(r["rgb"]), 6 if family == "pipette" else 8)
                    for camera, pair in r["rgb"].items():
                        a, b = frames[pair["before"]], frames[pair["after"]]
                        delta = np.abs(a.astype(np.int16) - b)
                        self.assertEqual(int(delta.max()), pair["max_abs"])
                        self.assertEqual(np.any(delta, axis=2).sum(), pair["pixels"])
                        if camera.endswith(f"/env{h}"):
                            self.assertEqual(pair["pixels"], 0)
                        elif camera.startswith("base_camera/"):
                            self.assertGreater(pair["pixels"], 0)
