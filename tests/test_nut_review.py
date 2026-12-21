"""Operator trial registration, captured measurements and source integrity."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
DOC=ROOT/"docs/variation/position_profiles/nut_bolt"
LIMITS=ROOT/"tools/variation/position_profiles/nut_review_bounds.json"
PREVIEW=LIMITS.with_name("nut_preview.json")
RIM=DOC/"rectangular/paired/long/rim"
def load(p):
    return json.loads(p.read_bytes())

class OperatorReview(unittest.TestCase):
    def test_subset(self):
        bounds=load(PREVIEW)
        self.assertEqual(bounds["scope"],"manual-review")
        self.assertEqual(set(bounds["world_mm"]),{"bolt","nut"})
        for k,(x,y,X,Y) in bounds["world_mm"].items():
            a,b,c,d=load(DOC/"screening.json")["world_mm"][k]
            self.assertTrue(a<=x<X<=c and b<=y<Y<=d)
        geometry=load(DOC/"manual/geometry.json")
        for k,p in [("coarse",DOC/"screening.json"),("review",PREVIEW)]:
            self.assertEqual(geometry[k]["source_sha256"],sha256(p.read_bytes()).hexdigest())
            self.assertFalse(geometry[k]["failure"])
            for pair in ("bolt/nut","lock/nut"):
                self.assertGreaterEqual(geometry[k]["metrics"][pair]["gap_mm"],20.)

    def test_final_subset(self):
        from tools.variation.position_profiles.nut_geometry import validate_rectangles
        preview=load(PREVIEW)["world_mm"]
        live=load(LIMITS)
        self.assertEqual(live["preview_sha256"],sha256(PREVIEW.read_bytes()).hexdigest())
        boxes=validate_rectangles(live,preview,"teleoperation-final")
        self.assertEqual(boxes,dict(bolt=[-372,161,-5,685],nut=[-394,-735,-40,-146]))
        for role, i, value in [("bolt",0,-373),("bolt",1,160.5),("nut",2,26),
                               ("nut",1,-801),("nut",3,-735),("nut",2,False)]:
            bad=load(LIMITS)
            bad["world_mm"][role][i]=value
            with self.assertRaises(ValueError):
                validate_rectangles(bad,preview,"teleoperation-final")

    def test_final_clearance(self):
        from tools.variation.position_profiles.nut_geometry import (
            BOLT_SWEEP_Y_MM, NUT_SWEEP_Y_MM, check_placement_gap,
        )
        from tools.variation.rectangular_audit import GAP_MM
        report=load(DOC/"final/geometry.json")
        self.assertEqual(report["source_sha256"],sha256(LIMITS.read_bytes()).hexdigest())
        self.assertFalse(report["failure"])
        boxes=load(LIMITS)["world_mm"]
        self.assertEqual(report["world_mm"],boxes)
        check_placement_gap(boxes,0,100,GAP_MM)
        for role, i, sign, extent in [("bolt",1,1,BOLT_SWEEP_Y_MM),("nut",3,-1,NUT_SWEEP_Y_MM)]:
            gap=report["metrics"][role+"/placement"]["gap_mm"]
            self.assertAlmostEqual(gap,sign*boxes[role][i]-extent-100)
            self.assertGreaterEqual(gap,GAP_MM)
            bad=load(LIMITS)["world_mm"]
            bad[role][i]-=sign
            with self.assertRaises(ValueError):
                check_placement_gap(bad,0,100,GAP_MM)

    def test_final_operator_points(self):
        with (DOC/"operator_points.csv").open(encoding="utf-8",newline="") as src:
            cases={r["case"]:json.loads(r["point_json"]) for r in csv.DictReader(src)
                   if r["case"] in ("N1","N2","N3","opposite")}
        self.assertEqual(cases["N1"]["bolt_xy_m"],[-.005,.685])
        self.assertEqual(cases["N2"],dict(axis_uv=[.5,.5],donor_index=0,nut_xy_m=[-.04,-.735]))
        self.assertEqual(cases["N3"]["nut_xy_m"],[-.394,-.735])
        for case,field in [("N1","bolt_xy_m"),("N2","nut_xy_m")]:
            self.assertEqual(cases["opposite"][field],cases[case][field])
        clip=load(RIM/"cpu/west-01.json")
        self.assertLess(1000*clip["request"]["bolt_xy_m"][1],load(LIMITS)["world_mm"]["bolt"][1])

    def test_starts(self):
        entries=load(DOC/"manual/entry.json")
        self.assertEqual(entries["config_sha256"],sha256(LIMITS.read_bytes()).hexdigest())
        self.assertEqual(entries["backend"],"physx_cpu")
        self.assertEqual(set(entries["stages"]),{"PickBolt","SeatNut","TurnNut","Long"})
        for detail in entries["stages"].values():
            accepted={e["name"]:e for e in detail["accepted"]}
            self.assertTrue({"default","seeded","next","repeat","corner0","corner1"}<=set(accepted))
            self.assertTrue(detail["recovery"] and detail["rejected"])
            self.assertEqual(accepted["seeded"]["actual"],accepted["repeat"]["actual"])
            for row in accepted.values():
                for role,val in row["actual"].items():
                    if role=="axis":
                        continue
                    x,y,X,Y=load(LIMITS)["world_mm"][role]
                    u,v=[t*1000 for t in val["xy_m"]]
                    self.assertTrue(x-.001<=u<=X+.001 and y-.001<=v<=Y+.001)

    def test_still(self):
        clip=load(RIM/"cpu/west-01.json")
        rejected=load(DOC/"manual/entry.json")["stages"]["Long"]["rejected"]
        sample,=[x for x in rejected if x["point"]==clip["request"]]
        self.assertIn("bolt_xy_m",sample["reason"])
        self.assertIn("outside",sample["reason"])
        self.assertTrue(clip["native_success"])
        self.assertEqual(sha256((RIM/"trial/reset.png").read_bytes()).hexdigest(),
                         load(RIM/"trial/reset.json")["sha256"])
        video, = load(DOC/"final/current/audit/archive.json")["clips"]
        self.assertEqual(video["sha256"], load(RIM/"trial/trial.video.json")["sha256"])
        self.assertFalse((ROOT/video["path"]).exists())
        camera=load(RIM/"trial/reset.json")["calibration"]["expected"]
        self.assertEqual((camera["width"],camera["height"],camera["vertical_fov_deg"]),(1024,1024,90))
