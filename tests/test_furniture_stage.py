"""Offline checks for the operator profile, assets and complete scene readback."""
import csv
import json
from pathlib import Path
import unittest

import numpy as np
from tools.variation.position_profiles import furniture
from tools.variation.position_profiles.furniture_candidate import ROOT, current, operator_rectangles
from tools.variation.position_profiles.furniture_stage_check import verify, host_hash
from tools.variation.position_profiles.furniture_stage_page import stills, outline
from tools.variation.position_profiles.furniture_reserved_zone import corners
from tools.variation.position_profiles.geometry import Draw, UnavailableLayout


class OperatorStage(unittest.TestCase):
    def test_range_reserve_and_edges(self):
        cert=furniture._CERTIFICATE
        self.assertFalse(current()["approvals"])
        expected={"rack":[-196,265,125,700],"rail":[-274,-721,47,-298]}
        self.assertEqual(operator_rectangles(),expected)
        for role,material in (("rack","loaded-rack"),("rail","wing-rail")):
            for bound in (expected[role],cert["best"][role]):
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

    def test_operator_sheet(self):
        with (ROOT.parent/"operator_points.csv").open(encoding="utf8",newline="") as src:
            rows=list(csv.DictReader(src))
        used=set()
        for row in rows:
            draw=Draw(json.loads(row["point_json"]),np.random.default_rng(int(row["seed"])))
            furniture.layout(row["stage"],"rectangular",draw)
            draw.finish()
            if row["case"].startswith("stage-"):
                self.assertFalse(draw.sampled)
                used.add(row["stage"])
        self.assertEqual(used,{"LayFlatPanel","InsertRail","FastenScrew"})

    def test_real_single_scene_receipts(self):
        report=json.loads((ROOT.parent/"final/stage.json").read_bytes())
        self.assertEqual(report["stage"],operator_rectangles())
        self.assertEqual(set(report["resets"]),set(furniture.STAGES))
        self.assertEqual((report["backend"],report["num_envs"],report["controls"]),("physx_cpu",1,0))
        self.assertFalse(report["formal"])
        self.assertEqual(sum(len(row["rejections"]) for row in report["resets"].values()),22)
        for name,h in report["source_lf_sha256"].items():
            self.assertEqual(host_hash(Path(furniture.__file__).parent/name),h)
        for stage,data in report["resets"].items():
            self.assertTrue(data["fixed_replayed"])
            self.assertNotEqual(data["random"][0]["layout"],data["random"][1]["layout"])
            for item in (data["default"],*data["random"],data["explicit"],data["normalized"]):
                verify(stage,item)
            for failure in data["rejections"]:
                self.assertTrue(failure["message"])
        self.assertEqual(stills(),json.loads((ROOT/"stage/stills.json").read_bytes()))
