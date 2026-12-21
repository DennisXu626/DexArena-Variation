"""Exercise the replay CLI with a measured out-of-guide tube pose on one instrumented frame."""
import argparse
import json
from pathlib import Path
import sys
from unittest.mock import patch

from mani_skill.utils.structs import Pose
from tools.variation.position_profiles import pipette, replay


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    original = pipette.tube_guide_margins
    observed = {}

    def displaced_probe(env):
        if env.stage != "AspirateLiquid" or int(env.elapsed_steps.item()) != 100:
            return original(env)
        pose = env.test_tube.pose
        before = pose.raw_pose.clone()
        offset = pose.p.clone()
        offset[:, 0] += .080
        try:
            env.test_tube.set_pose(Pose.create_from_pq(p=offset, q=pose.q))
            axis, wall = original(env)
            observed.update(before=before[0].tolist(), displaced=env.test_tube.pose.raw_pose[0].tolist(),
                            axis_inside=axis, outer_wall_inside=wall)
            return axis, wall
        finally:
            env.test_tube.set_pose(Pose.create_from_pq(p=before[:, :3], q=before[:, 3:]))

    argv = ["replay", "pipette", "rectangular", "--case", "northwest", "--output", str(args.output)]
    with patch.object(sys, "argv", argv), patch.object(pipette, "tube_guide_margins", displaced_probe):
        code = replay.main()
    evidence = json.loads(args.output.read_text())
    row, following = evidence["rows"]
    passed = (code == 0 and row["final_success"] and following["final_success"] and
              row["tube_guide_frames"]["outer_wall_inside_both"] + 1 == row["duration"])
    evidence.update(instrumented_guide_measurement=observed, cli_exit_code=code, negative_control_passed=passed)
    args.output.write_text(json.dumps(evidence, indent=2) + "\n")
    print("Out-of-guide negative control", int(passed), "/ 1")
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
