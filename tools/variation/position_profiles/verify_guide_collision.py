"""Record signed collision-wall margins for complete tapes and contact-band controls."""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
from unittest.mock import patch

from mani_skill.utils.structs import Pose
from . import pipette_guide, replay
from .receiving_probe import at_point, scene
from .review import evidence_directory


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    manifest = json.loads((evidence_directory("pipette") / "actions.json").read_text())
    measure = pipette_guide.measure
    controls, traces = [], []
    for profile in ("wide", "rectangular"):
        with ExitStack() as stack:
            env = scene(stack, "pipette", profile, "AspirateLiquid")
            trial = manifest["cases"]["northwest"][0]
            at_point(env, trial["point"], trial["seed"])
            base = env.unwrapped
            for offset in (.00235, .00275):
                local = Pose.create_from_pq(p=[offset, 0., .003], q=[1., 0., 0., 0.])
                base.test_tube.set_pose(base.tube_rack.pose * local)
                observed = measure(base)
                controls.append(dict(profile=profile, offset_m=offset, **observed,
                    passed=observed["nominal_midplane_inside"] and observed["axis_inside"] and
                           observed["wall_inside"] == (offset < .0025)))
        for case in manifest["cases"]:
            captures = {}
            def observed_guide(base):
                result = measure(base)
                step = int(base.elapsed_steps.item())
                captures.setdefault(base.stage, {})[step] = result
                return result
            with patch.object(pipette_guide, "measure", observed_guide):
                action = replay.replay("pipette", profile, case)
            for row in action["rows"]:
                frames = captures[row["stage"]]
                readings = {k:min(v["collision_margins_m"]) for k,v in frames.items()}
                strict = sum(m >= 0. for m in readings.values())
                compliant = sum(v["wall_inside"] for v in frames.values())
                worst = min(readings, key=readings.get)
                traces.append(dict(profile=profile, case=case, stage=row["stage"], seed=row["reset"]["seed"],
                                   actions_sha256=action["actions_sha256"], frames_including_reset=len(frames),
                                   strict_collision_inside=strict, within_contact_tolerance=compliant,
                                   min_clearance_m=readings[worst], worst_step=worst, terminal=row["native_success"],
                                   passed=row["passed"] and len(frames)==row["duration"]+1 and compliant==len(frames)))
    rows = controls + traces
    args.output.write_text(json.dumps(dict(contact_tolerance_m=pipette_guide.CONTACT_TOLERANCE_M,
                                      controls=controls, traces=traces), indent=2)+"\n")
    passed = sum(r["passed"] for r in rows)
    print("Collision contrast and traced stages", passed, "/", len(rows))
    return int(passed != len(rows))


if __name__ == "__main__":
    raise SystemExit(main())
