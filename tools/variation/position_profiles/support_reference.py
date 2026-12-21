"""Record independent CPU witnesses for the fixed archived support and yaw inputs."""
import argparse
import hashlib
import json
from pathlib import Path

from . import families
from .review import evidence_directory


def digest(value):
    data = json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()


def identity(row, held):
    return digest([row["stage"], row["case"], row["seed"], row["request"], held])


def witness(row, held):
    state = row["held_state" if held else "reset_state"]
    # Bind each full hull to its observed actor frame, including the five-step frame.
    def frame(name):
        if held:
            return row["after_five_holds"][name]["xyz_wxyz"]
        return row["poses_xyz_wxyz"][name]

    return dict(robot=digest(state["robot_qpos"]), task=digest(state["task_qpos"]),
                shapes={name: digest([frame(name), g["shape_count"], g["footprint_mm"]])
                        for name, g in state["geometry"].items()})


def compare(family, row, held, required):
    path = evidence_directory(family) / "final/current/audit/reference.json"
    data = json.loads(path.read_bytes())
    expected = data["states"].get(identity(row, held))
    if data["family"] != family or (required and expected is None):
        raise ValueError("Missing CPU reference for this input and phase")
    if expected is None:
        return  # A new diagnostic input has only geometric and structural checks.
    observed = witness(row, held)
    for field in ("robot", "task", "shapes"):
        if observed[field] != expected[field]:
            raise ValueError(f"CPU reference mismatch for {field}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=families())
    parser.add_argument("support", type=Path, help="Fresh review_support output")
    parser.add_argument("angles", type=Path, help="Fresh review_angles output")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    states = {}
    for path, phases in ((args.support, (False,)), (args.angles, (False, True))):
        data = json.loads(path.read_bytes())
        if data["family"] != args.family or data["constructor"]["sim_backend"] != "physx_cpu":
            raise ValueError("Unexpected reference source")
        for row in data["checks"]:
            for held in phases:
                key = identity(row, held)
                if key in states or not row["passed"] or row["native_reset_seed"] != row["seed"]:
                    raise ValueError(row["case"])
                states[key] = witness(row, held)
    result = dict(family=args.family, states=states)
    args.output.write_bytes((json.dumps(result, indent=2) + "\n").encode())


if __name__ == "__main__":
    main()
