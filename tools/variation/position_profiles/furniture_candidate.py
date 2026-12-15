"""Keep the certified joint optimum distinct from the approved Furniture working ranges."""
from hashlib import sha256
import json
from pathlib import Path

from tools.variation.rectangular_release import candidate_rectangles, require_candidate, require_layout

ROOT = Path(__file__).resolve().parents[3]/"docs/variation/position_profiles/furniture/rectangular"
COARSE = ROOT/"reserved-zone-certificate.json"
APPROVALS = ROOT/"fine/short-edges/approved.json"
FINAL = Path(__file__).with_name("furniture_rectangles.json")
ROLES = ("rack","rail")


def current(approval=None, registered=None):
    cert = json.loads(COARSE.read_bytes())
    data = json.loads(APPROVALS.read_bytes()) if approval is None else approval
    if (not cert["closed"] or cert["global_lower_mm4"]!=cert["global_upper_mm4"]
            or data["certificate_lf_sha256"]!=sha256(COARSE.read_bytes().replace(b"\r\n",b"\n")).hexdigest()):
        raise ValueError("Wrong certified geometry for the Furniture approval history")
    original={role:cert["best"][role] for role in ROLES}
    records=data["approvals"]
    expected=data["counts"]
    if registered is None:
        bounds = candidate_rectangles(original,records,expected_counts=expected)
    else:
        bounds = require_candidate(original,records,registered,expected_counts=expected)
    if data["final"] is not None:
        raise ValueError("Final Furniture ranges require the completed short and Long reviews")
    return dict(original=original,rectangles=bounds,approvals=records,counts=expected,final=None)


def verify_fixed(bounds,anchors):
    if set(anchors)!=set(ROLES):
        raise ValueError("Both passive anchors must be checked")
    require_layout(bounds,{role:row[:2] for role,row in anchors.items()})
    if any(len(v)!=3 or not -30 <= v[2] <= 30 for v in anchors.values()):
        raise ValueError("Invalid passive orientation")


# Historical preview, independent of short-task approval history.
# The certified far corners leave <0.005 mm of reach slack at the material edge.
# Reserve 20 mm of centre travel there while retaining the nearer working edges.
FAR_INSET_MM = 20


def preview_rectangles(approval=None):
    state=current(approval)
    selected={key:list(value) for key,value in state["rectangles"].items()}
    selected["rack"][3]=min(selected["rack"][3],state["original"]["rack"][3]-FAR_INSET_MM)
    selected["rail"][1]=max(selected["rail"][1],state["original"]["rail"][1]+FAR_INSET_MM)
    if any(x>=X or y>=Y for x,y,X,Y in selected.values()):
        raise ValueError("No area remains for the interim Furniture profile")
    return selected


def validate_final(data, preview, history_bytes):
    """Keep manual endpoints inside the preview derived from the certified geometry."""
    bounds = data.get("rectangles_mm")
    if (data.get("purpose") != "teleoperation-final" or data.get("frame") != "world XY"
            or data.get("units") != "mm" or data.get("order") != ["xmin", "ymin", "xmax", "ymax"]
            or data.get("approved_history_sha256") != sha256(history_bytes).hexdigest()
            or not isinstance(bounds, dict) or bounds.keys() != preview.keys()):
        raise ValueError("Unrecognized final Furniture range or parent")
    for role, (a, b, c, d) in preview.items():
        rect = bounds[role]
        if not isinstance(rect, list) or len(rect) != 4 or not all(type(n) is int for n in rect):
            raise ValueError("Expected four integer millimetre coordinates")
        x, y, u, v = rect
        if not (a <= x < u <= c and b <= y < v <= d):
            raise ValueError("Final Furniture rectangle must stay within its preview")
    return bounds


def operator_rectangles(approval=None):
    history = APPROVALS.read_bytes().replace(b"\r\n", b"\n")
    if approval is not None and approval != json.loads(history):
        raise ValueError("Final Furniture ranges require the recorded approval history")
    preview = preview_rectangles(json.loads(history))
    return validate_final(json.loads(FINAL.read_bytes()), preview, history)
