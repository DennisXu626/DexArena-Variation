"""Apply one scheduled layout to the PR task on the collection workstation."""

import hashlib
import importlib
import importlib.machinery
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from itertools import combinations
from math import dist
from pathlib import Path

from plan import DEBRIS, ROOT, SCHEDULE, SOURCE, TASKS, TUNING


COLLECTION = Path(os.environ.get("PB_COLLECTION", "/home/pair/SoftHandGrasping"))
PRIVATE = ROOT / ".local/table_vr_runtime"
ROBOT = "panda_sharpa_hand_right_angled_mobile_base"
MODULES = dict(pick="table_clean_pick_debris", dump="table_clean_dump_dustpan", long="table_clean")
TOLERANCE_M = 1e-6


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as out:
        json.dump(value, out, ensure_ascii=False, indent=2, allow_nan=False)
        out.write("\n")


def setup():
    if (PRIVATE / "assets/task_object_meshes/TableClean").is_dir():
        return
    PRIVATE.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=PRIVATE.parent) as temp:
        build = Path(temp) / "runtime"
        # Robot modules generate URDF derivatives relative to their own source.
        # Keep generated URDFs separate for the workstation and PR robot classes.
        for name, source in (("task", COLLECTION), ("tasks", ROOT)):
            shutil.copytree(source / name / "robots", build / name / "robots",
                            ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copytree(COLLECTION / "task/assets/urdf", build / name / "assets/urdf")
        for part in ("franka_description", "sharpa_hand_meshes", "mobile_base_meshes",
                     "wuji_hand_meshes", "xhand_hand_meshes", "base_meshes",
                     "marvin_wrist_camera_meshes", "task_object_meshes/TableClean"):
            source = COLLECTION / "task/assets" / part
            shutil.copytree(source, build / "assets" / part)
            if "/" not in part:
                for name in ("task", "tasks"):
                    (build / name / "assets" / part).symlink_to("../../assets/" + part, target_is_directory=True)
        try:
            build.rename(PRIVATE)
        except OSError:
            if not (PRIVATE / "assets/task_object_meshes/TableClean").is_dir():
                raise


def namespace(name, directory):
    spec = importlib.machinery.ModuleSpec(name, loader=None, is_package=True)
    spec.submodule_search_locations = [str(directory)]
    sys.modules[name] = importlib.util.module_from_spec(spec)


def configure():
    setup()
    sys.path[:0] = [str(COLLECTION), str(ROOT / "tools/variation")]
    namespace("task", COLLECTION / "task")
    namespace("task.robots", PRIVATE / "task/robots")
    importlib.import_module("task.table_clean")
    from mani_skill.agents.registration import REGISTERED_AGENTS
    calibrated = REGISTERED_AGENTS[ROBOT].agent_cls
    namespace("tasks", ROOT / "tasks")
    namespace("tasks.robots", PRIVATE / "tasks/robots")
    os.environ["TABLE_XY_ASSETS"] = str(PRIVATE / "assets/task_object_meshes/TableClean")
    from table_xy_common import configure as configure_pr
    configure_pr()
    for name in ("pick_debris", "dump_dustpan"):
        importlib.import_module(f"tasks.table_cleaning.table_cleaning_{name}")
    if REGISTERED_AGENTS[ROBOT].agent_cls is not calibrated:
        raise RuntimeError("The trial must use the collection workstation's calibrated robot")
    return calibrated


def readback(env, requested, info):
    actors = dict(pan=env.pan, bin=env.bin, **dict(zip(DEBRIS, env.debris, strict=True)))
    actual = {name: actor.pose.raw_pose[0].detach().cpu().tolist() for name, actor in actors.items()}
    reference = json.loads((SOURCE / "GEOMETRY_SOURCE.json").read_text())["native_initial"]["actors"]
    expected = {"pan": requested["pan_xy"], "bin": requested["bin_xy"]}
    tabletop = requested["debris_mode"] == "table_world_xy"
    if tabletop:
        expected.update(zip(DEBRIS, requested["debris_xy"], strict=True))
    errors = {name: dist(actual[name][:2], xy) for name, xy in expected.items()}
    heights = {name: abs(actual[name][2] - reference[name][2]) for name in expected}
    rotations = {}
    for name, pose in actual.items():
        quat = reference[name][3:]
        rotations[name] = min(dist(pose[3:], quat), dist(pose[3:], [-v for v in quat]))
    n_in_pan = int(info["n_in_pan"][0].item())
    picked = bool(env.f_picked[0].item())
    success = bool(info["success"][0].item())
    result = dict(requested=requested, actual_world_xyz_wxyz_m=actual,
                  xy_error_m=errors, height_error_m=heights, quaternion_error=rotations,
                  n_in_pan=n_in_pan, picked=picked, native_success=success)
    valid = (all(error <= TOLERANCE_M for error in [*errors.values(), *heights.values(), *rotations.values()])
             and picked == (not tabletop) and n_in_pan == (0 if tabletop else 3) and not success)
    if tabletop:
        gap = min(dist(actual[a][:2], actual[b][:2]) for a, b in combinations(DEBRIS, 2))
        result["min_debris_gap_m"] = gap
        valid = valid and gap >= 0.035
    else:
        transform = env.pan.pose.to_transformation_matrix()[0].detach().cpu().numpy()
        result["actual_debris_pan_local_xyz_m"] = {
            name: ((actual[name][:3] - transform[:3, 3]) @ transform[:3, :3]).tolist()
            for name in DEBRIS
        }
    result["initial_state_matches"] = valid
    return result


def register_trial(requested, output, calibrated):
    import gymnasium as gym
    from gymnasium.envs.registration import WrapperSpec
    from table_xy_layout import install_layout

    stage = requested["stage"]
    trial_id = f"TableClean{dict(pick='PickDebris', dump='DumpDustpan', long='')[stage]}PB_{requested['point_id']}-v1"
    spec = gym.spec(TASKS[stage])
    files = [SCHEDULE, TUNING, SOURCE / "VR_RECTANGLES.json", Path(__file__), Path(__file__).with_name("plan.py"),
             Path(__file__).with_name("trial.py"), ROOT / "tools/variation/table_xy_layout.py",
             *sorted((ROOT / "tasks/table_cleaning").glob("*.py"))]
    asset_root = PRIVATE / "assets/task_object_meshes/TableClean"
    identity = dict(requested=requested, trial_env_id=trial_id, sim_backend="physx_cpu",
                    robot_uid=ROBOT, robot_class=calibrated.__module__ + "." + calibrated.__name__,
                    robot_urdf_sha256=digest(calibrated.urdf_path),
                    worktree_head=subprocess.check_output(["git", "-C", ROOT, "rev-parse", "HEAD"], text=True).strip(),
                    source_sha256={str(p.relative_to(ROOT)): digest(p) for p in files},
                    object_asset_sha256={str(p.relative_to(asset_root)): digest(p)
                                         for p in sorted(asset_root.rglob("*")) if p.is_file()})
    fingerprint = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    current = {}

    class FixedTableLayout(gym.Wrapper):
        def __init__(self, env):
            super().__init__(env)
            self.trial_fingerprint = fingerprint
            self.trial_identity = identity
            self.reset_count = 0
            self.instance = current["instance"]
            install_layout(env, pan_xy=requested["pan_xy"], bin_xy=requested["bin_xy"],
                           debris_xy=requested["debris_xy"], case_id=requested["point_id"])
            current["env"] = self
            # The bin is static. Build it at the requested XY before exposing the env.
            self.reset(options={"reconfigure": True})

        def reset(self, *, seed=None, options=None):
            if options and "reset_to_env_states" in options:
                return self.env.reset(seed=seed, options=options)
            obs, info = self.env.reset(seed=requested["seed"], options=options)
            checked = readback(self.unwrapped, requested, info)
            self.reset_count += 1
            self.trial_identity = {**identity, "readback": checked, "reset_number": self.reset_count}
            # A mirror may build a new env instance in the same process.
            if output is not None:
                path = output / f"reset_{self.instance:02}_{self.reset_count:04}.json"
                write_json(path, self.trial_identity)
            if not checked["initial_state_matches"]:
                raise ValueError(f"Bad initial state at {stage}/{requested['point_id']}: {checked}")
            return obs, info

    def wrap(env):
        current["instance"] = current.get("instance", 0) + 1
        return FixedTableLayout(env)

    # Gym's wrapper entry point also works in the workstation mirror and recorder.
    wrapper_name = "wrap_" + trial_id.replace("-", "_")
    setattr(sys.modules[__name__], wrapper_name, wrap)
    gym.register(trial_id, entry_point=spec.entry_point,
                 kwargs={**spec.kwargs, "robot_init_qpos_noise": 0.0, "reconfiguration_freq": 0},
                 max_episode_steps=spec.max_episode_steps, order_enforce=spec.order_enforce,
                 disable_env_checker=spec.disable_env_checker,
                 additional_wrappers=(*spec.additional_wrappers, WrapperSpec(
                     name="FixedTableLayout", entry_point=f"{__name__}:{wrapper_name}", kwargs={})))
    return trial_id, current
