"""Operator trial registration, captured measurements and source integrity."""
from hashlib import sha256
import json
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
DOC=ROOT/"docs/variation/position_profiles/nut_bolt"
LIMITS=ROOT/"tools/variation/position_profiles/nut_review_bounds.json"
RIM=DOC/"rectangular/paired/long/rim"
def load(p):
    return json.loads(p.read_bytes())

class OperatorReview(unittest.TestCase):
    def test_subset(self):
        bounds=load(LIMITS)
        self.assertEqual(bounds["scope"],"manual-review")
        self.assertEqual(set(bounds["world_mm"]),{"bolt","nut"})
        for k,(x,y,X,Y) in bounds["world_mm"].items():
            a,b,c,d=load(DOC/"screening.json")["world_mm"][k]
            self.assertTrue(a<=x<X<=c and b<=y<Y<=d)
        geometry=load(DOC/"manual/geometry.json")
        for k,p in [("coarse",DOC/"screening.json"),("review",LIMITS)]:
            self.assertEqual(geometry[k]["source_sha256"],sha256(p.read_bytes()).hexdigest())
            self.assertFalse(geometry[k]["failure"])
            for pair in ("bolt/nut","lock/nut"):
                self.assertGreaterEqual(geometry[k]["metrics"][pair]["gap_mm"],20.)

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
        sample,=[x for x in load(DOC/"manual/entry.json")["stages"]["Long"]["accepted"]if x["name"]=="camera"]
        self.assertEqual(sample["record"]["request"],clip["request"])
        self.assertTrue(clip["native_success"])
        for fname,index in [("reset.png","reset.json"),("trial.mp4","trial.video.json")]:
            self.assertEqual(sha256((RIM/"trial"/fname).read_bytes()).hexdigest(),load(RIM/"trial"/index)["sha256"])
        camera=load(RIM/"trial/reset.json")["calibration"]["expected"]
        self.assertEqual((camera["width"],camera["height"],camera["vertical_fov_deg"]),(1024,1024,90))
