"""Load PR 60 tasks and apply one CSV point through the existing reset API."""

from __future__ import annotations

import hashlib
import importlib
import importlib.machinery
import importlib.util
import json
import os
import shutil
import subprocess
import tempfile
import sys
from math import dist
from pathlib import Path

from plan import ROOT, SOURCE, TUNING, request


COLLECTION = Path(os.environ.get("JUICE_COLLECTION", "/home/pair/SoftHandGrasping"))
PRIVATE = ROOT / ".local/juice_vr_runtime"
LEFT_ROBOT = "panda_sharpa_hand_left_angled_mobile_base"
RIGHT_ROBOT = "panda_sharpa_hand_right_angled_mobile_base"
DUAL_ROBOT = "panda_dual_sharpa_hand_angled_mobile_base"
TASK_MODULES = {
    "open_fridge": "tasks.juice_preparation.juice_preparation_open_fridge",
    "apple_to_blender": "tasks.juice_preparation.juice_preparation_apple_to_blender",
    "close_fridge": "tasks.juice_preparation.juice_preparation_close_fridge",
    "place_lid": "tasks.juice_preparation.juice_preparation_place_lid",
    "press_button": "tasks.juice_preparation.juice_preparation_press_button",
    "long": "tasks.juice_preparation.juice_preparation_long",
}
TASK_IDS = {
    "open_fridge": "JuicePreparationOpenFridge-Sharpa-v1",
    "apple_to_blender": "JuicePreparationAppleToBlender-Sharpa-v1",
    "close_fridge": "JuicePreparationCloseFridge-Sharpa-v1",
    "place_lid": "JuicePreparationPlaceLid-Sharpa-v1",
    "press_button": "JuicePreparationPressButton-Sharpa-v1",
    "long": "JuicePreparationLong-Sharpa-v1",
}
TRIAL_ID_PREFIXES = {
    "open_fridge": "OpenFridge",
    "apple_to_blender": "TakeAppleToBlender",
    "close_fridge": "CloseFridge",
    "place_lid": "PlaceBlenderLid",
    "press_button": "PressBlenderButton",
    "long": "PrepareJuice",
}
TOLERANCE_M = 1e-5


def digest(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path: Path, value: dict) -> None:
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def _copy_tree(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, destination, ignore=shutil.ignore_patterns("__pycache__"))


def setup() -> None:
    assets = COLLECTION / "task/assets/task_object_meshes/juice"
    if not assets.is_dir():
        raise FileNotFoundError(f"Juice object assets are missing: {assets}")
    if not (PRIVATE / "assets/task_object_meshes/juice").is_dir():
        PRIVATE.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=PRIVATE.parent) as temporary:
            build = Path(temporary) / "runtime"
            for name, source in (("task", COLLECTION), ("tasks", ROOT)):
                _copy_tree(source / name / "robots", build / name / "robots")
                _copy_tree(COLLECTION / "task/assets/urdf", build / name / "assets/urdf")
            _copy_tree(assets, build / "assets/task_object_meshes/juice")
            parts = ("franka_description", "sharpa_hand_meshes", "mobile_base_meshes",
                     "marvin_wrist_camera_meshes")
            for part in parts:
                _copy_tree(COLLECTION / "task/assets" / part, build / "assets" / part)
            for name in ("task", "tasks"):
                asset_parent = build / name / "assets"
                for part in parts:
                    (asset_parent / part).symlink_to(
                        Path("../../assets") / part, target_is_directory=True
                    )
            try:
                build.rename(PRIVATE)
            except OSError:
                if not (PRIVATE / "assets/task_object_meshes/juice").is_dir():
                    raise

    expected_assets = ROOT / "tasks/assets/task_object_meshes/juice"
    expected_assets.parent.mkdir(parents=True, exist_ok=True)
    if not expected_assets.exists():
        expected_assets.symlink_to(PRIVATE / "assets/task_object_meshes/juice", target_is_directory=True)


def _namespace(name: str, directory: Path) -> None:
    spec = importlib.machinery.ModuleSpec(name, loader=None, is_package=True)
    spec.submodule_search_locations = [str(directory)]
    sys.modules[name] = importlib.util.module_from_spec(spec)


def configure():
    setup()
    sys.path[:0] = [str(ROOT), str(COLLECTION), str(ROOT / "tools/variation/juice_vr_pb")]
    _namespace("task", COLLECTION / "task")
    _namespace("task.robots", PRIVATE / "task/robots")
    for part in ("franka_description", "sharpa_hand_meshes", "mobile_base_meshes",
                 "marvin_wrist_camera_meshes"):
        link = PRIVATE / "task/assets" / part
        if not link.exists():
            link.symlink_to(Path("../../assets") / part, target_is_directory=True)
    _namespace("tasks", ROOT / "tasks")
    _namespace("tasks.robots", PRIVATE / "tasks/robots")
    for module_name in TASK_MODULES.values():
        importlib.import_module(module_name)
        short_name = module_name.rsplit(".", 1)[-1]
        sys.modules[f"task.{short_name}"] = sys.modules[module_name]
    from mani_skill.agents.registration import REGISTERED_AGENTS

    calibrated = {
        LEFT_ROBOT: REGISTERED_AGENTS[LEFT_ROBOT].agent_cls,
        RIGHT_ROBOT: REGISTERED_AGENTS[RIGHT_ROBOT].agent_cls,
        DUAL_ROBOT: REGISTERED_AGENTS[DUAL_ROBOT].agent_cls,
    }
    return calibrated


def _positions(requested: dict) -> dict[str, list[float]]:
    return requested["xy"]


def install_layout(requested: dict) -> None:
    """Make each task's next and subsequent resets use this absolute XY layout."""
    import tasks.juice_preparation.juice_preparation_apple_to_blender as apple_module
    from tasks.juice_preparation.juice_preparation_place_lid import compute_blender_geometry

    xy = _positions(requested)
    fridge_delta = [xy["fridge"][i] - float(apple_module.FRIDGE_ROOT_P[i]) for i in range(2)]
    nominal_geometry = compute_blender_geometry()
    blender_delta = [xy["blender"][i] - float(nominal_geometry.blender_root[i]) for i in range(2)]
    lid_delta = [
        xy["lid"][i] - float(nominal_geometry.lid_table_position[i]) - blender_delta[i]
        for i in range(2)
    ]

    def fixed_layout(*_args, **_kwargs):
        return {
            "fridge": tuple(fridge_delta),
            "blender": (blender_delta[0], blender_delta[1], 0.0),
            "lid": (lid_delta[0], lid_delta[1], 0.0),
        }

    for module_name in TASK_MODULES.values():
        module = importlib.import_module(module_name)
        if hasattr(module, "sample_juice_layout"):
            module.sample_juice_layout = fixed_layout
    apple_module.APPLE_LOCAL_X = float(xy["apple_local"][0])
    apple_module.APPLE_LOCAL_Y = float(xy["apple_local"][1])


def readback(env, requested: dict) -> dict:
    xy = _positions(requested)
    actual = {}
    errors = {}
    unwrapped = env.unwrapped
    for name in ("fridge", "blender", "lid", "apple"):
        actor = getattr(unwrapped, name, None)
        if actor is None:
            continue
        pose = actor.pose
        position = pose.p[0].detach().cpu().tolist()
        quaternion = pose.q[0].detach().cpu().tolist()
        actual[name] = {"world_xyz_wxyz_m": [*position, *quaternion]}
        if name == "apple":
            fridge = unwrapped.fridge.pose.p[0].detach().cpu().tolist()
            apple_local = [position[0] - fridge[0], position[1] - fridge[1]]
            actual[name]["fridge_local_xy_m"] = apple_local
            expected = xy["apple_local"]
            position_xy = apple_local
        else:
            expected = xy[name]
            position_xy = position[:2]
        errors[name] = dist(position_xy, expected)

    expected_objects = {
        "open_fridge": ("fridge",),
        "apple_to_blender": ("fridge", "blender", "apple"),
        "close_fridge": ("fridge",),
        "place_lid": ("blender", "lid"),
        "press_button": ("blender",),
        "long": ("fridge", "blender", "lid", "apple"),
    }[requested["task"]]
    valid = all(errors.get(name, float("inf")) <= TOLERANCE_M for name in expected_objects)
    return {
        "requested": requested,
        "actual": actual,
        "xy_error_m": errors,
        "initial_state_matches": valid,
    }


def register_trial(requested: dict, output: Path | None, calibrated):
    import gymnasium as gym
    from gymnasium.envs.registration import WrapperSpec

    task = requested["task"]
    base_id = TASK_IDS[task]
    trial_id = f"{TRIAL_ID_PREFIXES[task]}PB_{requested['point_id']}-v1"
    spec = gym.spec(base_id)
    install_layout(requested)
    files = [SOURCE, TUNING, Path(__file__), Path(__file__).with_name("plan.py"),
             Path(__file__).with_name("trial.py")]
    files.extend(sorted((ROOT / "tasks/juice_preparation").glob("*.py")))
    identity = {
        "requested": requested,
        "trial_env_id": trial_id,
        "sim_backend": "physx_cpu",
        "robot_uid": robot_uid(task),
        "robot_class": calibrated[robot_uid(task)].__module__ + "."
                       + calibrated[robot_uid(task)].__name__,
        "worktree_head": subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip(),
        "source_sha256": {str(path.relative_to(ROOT)): digest(path) for path in files},
    }
    fingerprint = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    current = {"instance": 0}

    class FixedJuiceLayout(gym.Wrapper):
        def __init__(self, env):
            super().__init__(env)
            self.trial_identity = identity
            self.trial_fingerprint = fingerprint
            self.reset_number = 0
            current["env"] = self

        def reset(self, *, seed=None, options=None):
            if options and "reset_to_env_states" in options:
                return self.env.reset(seed=seed, options=options)
            observation, info = self.env.reset(seed=requested["seed"], options=options)
            checked = readback(self.unwrapped, requested)
            self.reset_number += 1
            self.trial_identity = {**identity, "readback": checked, "reset_number": self.reset_number}
            if output is not None:
                write_json(output / f"reset_{current['instance']:02}_{self.reset_number:04}.json", self.trial_identity)
            if not checked["initial_state_matches"]:
                raise ValueError(f"Bad initial state at {task}/{requested['point_id']}: {checked}")
            return observation, info

    def wrap(env):
        current["instance"] += 1
        return FixedJuiceLayout(env)

    wrapper_name = "wrap_" + trial_id.replace("-", "_")
    setattr(sys.modules[__name__], wrapper_name, wrap)
    gym.register(
        trial_id,
        entry_point=spec.entry_point,
        kwargs={**spec.kwargs, "robot_init_qpos_noise": 0.0, "reconfiguration_freq": 0},
        max_episode_steps=spec.max_episode_steps,
        order_enforce=spec.order_enforce,
        disable_env_checker=spec.disable_env_checker,
        additional_wrappers=(*spec.additional_wrappers, WrapperSpec(
            name="FixedJuiceLayout", entry_point=f"{__name__}:{wrapper_name}", kwargs={}
        )),
    )
    return trial_id, current


def robot_uid(task: str) -> str:
    if task == "long":
        return DUAL_ROBOT
    if task in ("open_fridge", "close_fridge"):
        return LEFT_ROBOT
    return RIGHT_ROBOT
