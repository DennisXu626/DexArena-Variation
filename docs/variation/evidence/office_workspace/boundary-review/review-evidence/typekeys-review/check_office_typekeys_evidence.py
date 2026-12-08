"""Recompute held-row pose and image invariance from the two TypeKeys receipts."""

from hashlib import sha256
import json
from pathlib import Path, PureWindowsPath
import sys

import numpy as np
from PIL import Image


CAMERAS = ("base_camera", "external_camera", "human", "wrist_camera")


def load(path):
    return json.loads(path.read_bytes())


def frame(directory, record):
    path = directory / PureWindowsPath(record["path"]).name
    assert sha256(path.read_bytes()).hexdigest() == record["sha256"], path
    with Image.open(path) as image:
        data = np.asarray(image.convert("RGB"), dtype=np.int16)
    assert list(data.shape) == record["shape"], path
    return data


def main():
    directory, output = map(Path, sys.argv[1:])
    trace = load(directory / "marker-trace.json")
    results = []
    for selected in (0, 1):
        receipt = load(directory / f"environment_{selected}.json")
        held = 1 - selected
        assert receipt["held"] == held and receipt["request_without_seed"]["env_idx"] == [selected]
        pixels = {}
        for camera in CAMERAS:
            label = f"{camera}/env{held}"
            first = frame(directory, receipt["frames_before"][label])
            after = frame(directory, receipt["frames_after"][label])
            diff = np.abs(first - after)
            pixels[camera] = {"changed_pixels": int(np.count_nonzero(np.any(diff != 0, axis=2))),
                              "max_rgb_channel_delta": int(diff.max())}
        keep = receipt["marker_before_held"]
        assert keep == receipt["marker_after_held"]
        before_pose = [receipt["device_poses_before"][row] for row in (held, selected)]
        after_pose = [receipt["device_poses_after"][row] for row in (held, selected)]
        np.testing.assert_array_equal(before_pose[0], after_pose[0])
        assert before_pose[1] != after_pose[1]
        row = next(r for r in trace if r["point"] == "returned/partial" and r["request"]["env_idx"] == [selected])
        held_row = next(r for r in row["rows"] if r["row"] == held)
        marker_error = np.max(np.abs(np.array(held_row["marker_xyz"]) - held_row["expected_marker_xyz"]))
        assert marker_error < 1e-6 and all(all(value == 0 for value in row.values()) for row in pixels.values())
        results.append(dict(selected=selected, held=held, request=receipt["request_without_seed"],
                            held_pose_before=before_pose[0], held_pose_after=after_pose[0],
                            selected_pose_before=before_pose[1], selected_pose_after=after_pose[1],
                            max_held_marker_position_component_error_m=float(marker_error), held_marker=keep, held_rgb=pixels))
    identity = load(directory / "input.json")
    output.write_text(json.dumps({"scope": "offline recalculation from the archived author run", "head": identity["head"],
                                  "tree": identity["tree"], "task": identity["task_id"], "results": results}, indent=2) + "\n",
                      encoding="utf-8")
    print(f"{len(results)} directions; eight held-camera comparisons")


if __name__ == "__main__":
    main()
