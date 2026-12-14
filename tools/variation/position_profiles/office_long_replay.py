"""Replay the four recorded OfficeDeskLong episodes and optionally film the same simulation."""
import argparse
from contextlib import ExitStack, closing, contextmanager
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import gymnasium as gym
import numpy as np
import torch

from . import register
from .review import evidence_directory


EVIDENCE = evidence_directory("office") / "screen" / "long"
EYE = [1.16, -0.17, 1.34]
LOOK_AT = [-0.4, 0.0, 0.25]


def checksum(path):
    return sha256(path.read_bytes()).hexdigest()


@contextmanager
def video_writer(path, width, height, fps):
    import imageio_ffmpeg

    command = [
        imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-r", str(fps),
        "-i", "-", "-an", "-c:v", "libx264", "-threads", "2", "-preset", "veryfast",
        "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path),
    ]
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    try:
        yield process.stdin
    finally:
        process.stdin.close()
        if process.wait():
            raise RuntimeError(f"Video encoding failed for {path.name}")


def frame(scene):
    rgb = scene.render_rgb_array()
    if torch.is_tensor(rgb):
        rgb = rgb.detach().cpu().numpy()
    if rgb.ndim == 4:
        rgb = rgb[0]
    return np.ascontiguousarray(rgb[:, :, :3], dtype=np.uint8)


def replay(key, case, output, film):
    archive = EVIDENCE / case["actions_and_states"]
    if checksum(archive) != case["trace_sha256"]:
        raise ValueError(f"Changed trajectory for {key}")
    uid = register("office", "rectangular", "Long")
    if uid != case["uid"]:
        raise ValueError(f"Different Gym entry for {key}")
    config = dict(case["config"])
    if film:
        from mani_skill.utils import sapien_utils

        config.update(
            render_backend="sapien_cpu", render_mode="rgb_array", render_width=1152, render_height=720,
            human_render_camera_configs={"render_camera": {
                "pose": sapien_utils.look_at(EYE, LOOK_AT), "width": 1152, "height": 720, "fov": np.deg2rad(53)
            }},
        )
    output.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        trace = stack.enter_context(np.load(archive, allow_pickle=False))
        commands = trace["actions"]
        expected = trace["qpos"]
        env = stack.enter_context(closing(gym.make(uid, **config)))
        if (commands.shape != (case["steps"], env.action_space.shape[-1]) or
                expected.shape[0] != len(commands) + 1 or not np.isfinite(commands).all() or
                sha256(commands.tobytes()).hexdigest() != case["action_sha256"]):
            raise ValueError(f"Invalid control sequence for {key}")
        _, info = env.reset(seed=case["seed"], options={"profile_layout": {"0": case["point"]}})
        initial = info["profile_layout"]["0"]
        if (initial["request"] != case["point"] or initial["poses_xyz_wxyz"] != case["reset"]["poses_xyz_wxyz"] or
                bool(info["success"].item()) or int(info["stage"].item()) != 0):
            raise ValueError(f"Initial scene differs for {key}")
        scene = env.unwrapped
        writer = None
        video = output / f"{key}.mp4"
        frames = 0
        if film:
            pixels = frame(scene)
            height, width = pixels.shape[:2]
            writer = stack.enter_context(video_writer(video, width, height, 1 / (2 * scene.control_timestep)))
            writer.write(pixels.tobytes())
            frames = 1
        error = float(np.max(np.abs(scene.agent.robot.qpos[0].cpu().numpy() - expected[0])))
        transitions, previous, first = [], None, None
        for tick, command in enumerate(commands, 1):
            _, _, _, truncated, info = env.step(torch.as_tensor(command[None], device=scene.device))
            stage = int(info["stage"].item())
            if stage != previous:
                transitions.append([tick, stage])
                previous = stage
            if first is None and bool(info["success"].item()):
                first = tick
            error = max(error, float(np.max(np.abs(scene.agent.robot.qpos[0].cpu().numpy() - expected[tick]))))
            if writer is not None and (tick % 2 == 0 or tick == len(commands)):
                writer.write(frame(scene).tobytes())
                frames += 1
            if bool(truncated.item()):
                break
        passed = (tick == len(commands) and first == case["steps"] and bool(info["success"].item()) and
                  transitions == case["stage_transitions"] and error < 2e-5)
    report = dict(
        case=key, uid=uid, seed=case["seed"], request=case["point"], reset=initial, explicit_resets=1,
        steps=tick, first_native_success=first, native_terminal=bool(info["success"].item()),
        stage_transitions=transitions, max_joint_error_rad=error, action_sha256=case["action_sha256"], passed=passed,
    )
    if film:
        report.update(video=video.name, video_sha256=checksum(video), frames=frames)
    (output / f"{key}.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main():
    cases = json.loads((EVIDENCE / "manifest.json").read_bytes())["cases"]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=cases, help="Replay one hard layout. The default runs all four.")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--video", action="store_true")
    args = parser.parse_args()
    keys = [args.case] if args.case else list(cases)
    results = [replay(key, cases[key], args.output, args.video) for key in keys]
    for row in results:
        print(row["case"], row["first_native_success"], row["max_joint_error_rad"], row["passed"])
    count = sum(row["passed"] for row in results)
    print(f"Cold native Long episodes {count}/{len(results)}")
    return int(count != len(results))


if __name__ == "__main__":
    raise SystemExit(main())
