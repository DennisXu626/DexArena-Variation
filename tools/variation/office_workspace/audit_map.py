"""Check the shipped position sampler against the independently recounted shared-desk edges."""
import importlib.util
import json
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "docs/variation/evidence/office_workspace/boundary-review/votes.json"
source = ROOT / "tasks/office_desk/position_workspace.py"
spec = importlib.util.spec_from_file_location("office_workspace", source)
runtime = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runtime)


def audit():
    decision = json.loads(DATA.read_bytes())
    assert not decision["queue"]
    for device, task in decision["tasks"].items():
        api = runtime.OfficeWorkspace(device, 2)
        final = task["history"][task["round"]]
        assert set(task["edges"].values()) == {"keep"}
        assert api.table["rect_mm"] == final["rectangle_mm"] == task["rectangle_mm"]
        for edge in final["edges"].values():
            for g in edge["groups"]:
                assert api.table["neighbours_m_deg"][g["layout"]] == g["neighbours"]
                if g["layout"] == "near":
                    assert runtime.shared_desk_bounds()["near_passive_lid_deg"][str(g["yaw"])] == g["registered_lid"]
                    frozen = (c for members in g["votes"].values() for c in members)
                    for c in frozen:
                        xy = [int(a)/int(b)/1000 for a,b in (part.split("d") for part in c.split("_")[1:3])]
                        assert runtime.cell_at(api.table, xy, g["yaw"]) is not None
        draws = [api.draw(43, 1, n) for n in range(8192)]
        assert draws == [api.draw(43, 1, n) for n in range(8192)]
        lo = np.asarray(task["rectangle_mm"][:2])
        hi = np.asarray(task["rectangle_mm"][2:])
        xy = np.array([p for p,yaw in draws])*1000
        assert np.all((lo <= xy) & (xy <= hi))
        occupancy = np.histogram2d(*xy.T, bins=[4,4], range=list(zip(lo,hi)))[0]
        expected = len(xy)/occupancy.size
        assert np.abs(occupancy-expected).max() < 6*np.sqrt(expected)
        for yaw in api.table["yaw_deg"]:
            assert abs(sum(y==yaw for _,y in draws)-len(draws)/3) < 6*np.sqrt(len(draws)*2/9)
        print(task["stage"], task["rectangle_mm"], len(draws), "draws checked")


if __name__ == "__main__":
    audit()
