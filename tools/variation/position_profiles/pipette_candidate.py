"""Derive the active Pipette rectangles from the certified original and approved changes."""
from pathlib import Path
import json

from ..rectangular_release import candidate_rectangles, digest, require_candidate, require_layout

ROOT = Path(__file__).resolve().parents[3]
BOUNDS = ROOT / "tasks/pipette_transfer/rectangular_bounds.json"
HISTORY = BOUNDS.with_name("rectangular_changes.json")


def current(history=None, *, registered=None):
    original = json.loads(BOUNDS.read_bytes())
    journal = json.loads(HISTORY.read_bytes()) if history is None else history
    if journal.get("original_sha256") != digest(original):
        raise ValueError("The approved history belongs to a different coarse screen")
    records, counters = journal["records"], journal["counts"]
    if not isinstance(records, list) or not isinstance(counters, dict):
        raise ValueError("An ordered history and explicit per-side counters are required")
    if registered is None:
        boxes = candidate_rectangles(original["rect_mm"], records, expected_counts=counters)
    else:
        boxes = require_candidate(original["rect_mm"], records, registered, expected_counts=counters)
    require_layout(boxes, original["review_anchor_mm"])
    if records:
        return dict(original, rect_mm=boxes, status="Approved inward changes for physical qualification",
                    version="pipette-candidate-" + digest(journal)[:16], change_sha256=digest(journal))
    return original


def check_point(rectangles, point):
    """Read all three stations, including the two passive neighbours."""
    return require_layout(rectangles, {key: [float(v) * 1000 for v in point[key + "_xy_m"]]
                                       for key in ("stand", "cup", "rack")})
