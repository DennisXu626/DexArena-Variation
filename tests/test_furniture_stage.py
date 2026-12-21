"""Offline checks for the operator profile, assets and complete scene readback."""
import csv
import json
from pathlib import Path
import unittest

import numpy as np
from tools.variation.position_profiles import furniture
from tools.variation.position_profiles.furniture_candidate import (
    APPROVALS, FINAL, ROOT, current, operator_rectangles, preview_rectangles, validate_final,
)
from tools.variation.position_profiles.furniture_stage_check import verify, host_hash
from tools.variation.position_profiles.furniture_stage_page import final_svg, stills, outline
from tools.variation.position_profiles.furniture_reserved_zone import corners
from tools.variation.position_profiles.geometry import Draw, UnavailableLayout


class OperatorStage(unittest.TestCase):
    def test_range_reserve_and_edges(self):
        cert=furniture._CERTIFICATE
        self.assertFalse(current()["approvals"])
        preview={"rack":[-196,265,125,700],"rail":[-274,-721,47,-298]}
        self.assertEqual(preview_rectangles(),preview)
        expected={"rack":[-196,265,95,670],"rail":[-274,-701,27,-298]}
        self.assertEqual(operator_rectangles(),expected)
        for role,material in (("rack","loaded-rack"),("rail","wing-rail")):
            actual = furniture.RACK if role=="rack" else furniture.RAIL
            np.testing.assert_array_equal(actual, np.reshape(expected[role], (2,2))/1000)
            for bound in (expected[role],preview[role],cert["best"][role]):
                path=outline(bound,cert["materials"][material]["half_mm"])
                y=path[:,1]
                separation=y.min()-cert["zone_xyxy_mm"][3] if role=="rack" else cert["zone_xyxy_mm"][1]-y.max()
                self.assertGreaterEqual(separation,20)
                for p in corners(bound):
                    for yaw in (-30,0,30):
                        furniture.check_reserved_station(role,np.asarray(p)/1000,yaw)
        for xy in ([-.0355,.264],[-.0355,.25]):
            with self.assertRaises(UnavailableLayout):
                furniture.check_reserved_station("rack",xy,30)
        with self.assertRaises(UnavailableLayout):
            furniture.check_reserved_station("rail",[-.13,-.297],30)

    def test_final_requires_integer_subset_and_approval_history(self):
        preview = preview_rectangles()
        history = APPROVALS.read_bytes().replace(b"\r\n", b"\n")
        data = json.loads(FINAL.read_bytes())
        with self.assertRaises(ValueError):
            validate_final(data, preview, history + b" ")
        for bad in ([-197,265,95,670], [-196,265,95,701], [-196,265,95.5,670],
                    [-196,265,-196,670], [-196,265,False,670], [-196,265,95]):
            data["rectangles_mm"]["rack"] = bad
            with self.subTest(rack=bad), self.assertRaises(ValueError):
                validate_final(data, preview, history)
        del data["rectangles_mm"]["rack"]
        with self.assertRaises(ValueError):
            validate_final(data, preview, history)

    def test_final_chart(self):
        self.assertEqual((ROOT.parent/"final/rectangles.svg").read_text(encoding="utf8"), final_svg())

    def test_operator_sheet(self):
        with (ROOT.parent/"operator_points.csv").open(encoding="utf8",newline="") as src:
            rows=list(csv.DictReader(src))
        points = {row["case"]:json.loads(row["point_json"]) for row in rows}
        self.assertEqual(points["F1"]["rack_xy_m"], [.095,.670])
        self.assertEqual(points["F2"]["rail_xy_m"], [.027,-.701])
        self.assertEqual(points["F3"]["rack_xy_m"], [.095,.4925])
        used=set()
        for row in rows:
            draw=Draw(json.loads(row["point_json"]),np.random.default_rng(int(row["seed"])))
            furniture.layout(row["stage"],"rectangular",draw)
            draw.finish()
            if row["case"].startswith("stage-"):
                self.assertFalse(draw.sampled)
                used.add(row["stage"])
        self.assertEqual(used,{"LayFlatPanel","InsertRail","FastenScrew"})

    def test_archived_single_scene_receipts(self):
        receipt = ROOT.parent/"final/stage.json"
        # Pin the complete pre-review report, including hashes of the two superseded modules.
        self.assertEqual(host_hash(receipt), "b74d71880f31e6361dae412a538d487cff64ab54347afdf5e698eefa256a98f9")
        report=json.loads(receipt.read_bytes())
        self.assertEqual(report["stage"],preview_rectangles())
        self.assertEqual(set(report["resets"]),set(furniture.STAGES))
        self.assertEqual((report["backend"],report["num_envs"],report["controls"]),("physx_cpu",1,0))
        self.assertFalse(report["formal"])
        self.assertEqual(sum(len(row["rejections"]) for row in report["resets"].values()),22)
        for name,h in report["source_lf_sha256"].items():
            if name not in ("furniture_candidate.py", "furniture_stage_check.py"):
                self.assertEqual(host_hash(Path(furniture.__file__).parent/name),h)
        for stage,data in report["resets"].items():
            self.assertTrue(data["fixed_replayed"])
            self.assertNotEqual(data["random"][0]["layout"],data["random"][1]["layout"])
            for item in (data["default"],*data["random"],data["explicit"],data["normalized"]):
                verify(stage,item,report["stage"])
            for failure in data["rejections"]:
                self.assertTrue(failure["message"])
        self.assertEqual(stills(),json.loads((ROOT/"stage/stills.json").read_bytes()))
