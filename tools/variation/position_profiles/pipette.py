"""Five co-present objects placed as three workstations, shared across the two hands."""
from functools import lru_cache
import json
from pathlib import Path

import numpy as np
import torch
from mani_skill.utils.structs.pose import Pose

from tasks.pipette_transfer import pipette_transfer_aspirate_liquid, pipette_transfer_dispense_liquid
from tasks.pipette_transfer.position_layout import STAND_BASE_HALF_XY_M, stand_dish_gap_m
from tasks.pipette_transfer.pipette_transfer_long import PIPETTE_MIN_STAND_CUP_GAP
from tasks.pipette_transfer.rectangular_layout import RACK_YAW_DEG, hole_offset, parked_gun, sample_parked_gun
from . import pipette_guide
from .geometry import UnavailableLayout, clear_table, footprint, pair

STAGES = {s: f"PipetteTransfer{s}-Sharpa-v1" for s in ("AspirateLiquid", "DispenseLiquid", "Long")}
HANDOFF_STAGES = ("AspirateLiquid","DispenseLiquid")
CUDA_HANDOFF = True
LEGACY_TASK_WIDTHS = (4,)
OVERVIEW = "AspirateLiquid"
STATIONS = ("stand", "cup", "rack")
REQUEST_FIELDS = {"component", "stand_yaw_deg", "rack_yaw_deg", "tube_hole",
                  "pipette_tip_offset_xy_m", "pipette_tilt_xy_deg"} | {
    role + suffix for role in STATIONS for suffix in ("_xy_m", "_uv")
}
TABLE = np.array([[-.4244999886, -1.2089999914], [.7845000029, 1.2089999914]])
RACK_FOOT_HALF_SPAN = .0575 + .011


def workspace_mode(stage):
    return True if stage == "Long" else "shared_table"


@lru_cache(maxsize=1)
def rectangles():
    from .pipette_candidate import current
    return current()


@lru_cache(maxsize=1)
def cup_outline():
    from scipy.spatial import ConvexHull
    source = Path(__file__).parents[3] / "docs/variation/position_profiles/pipette/screen/geometry-input.json"
    vertices = np.asarray(json.loads(source.read_bytes())["collision_hulls"]["cup"])[:, :2]
    return vertices[ConvexHull(vertices).vertices]


def layout(stage, profile, draw):
    if profile != "rectangular":
        raise UnavailableLayout("Pipette positions use the rectangular profile")
    draw.used.add("component")
    if draw.request.get("component", "table") != "table":
        raise UnavailableLayout("Only the three-station table is available in rectangular")
    draw.applied["component"] = "table"
    spec = rectangles()
    coords = {k: draw.xy(k, np.asarray(spec["rect_mm"][k]).reshape(2, 2) / 1000) for k in STATIONS}
    yaw = draw.parameter("stand_yaw_deg", 60, 120)
    rack_yaw = draw.parameter("rack_yaw_deg", *RACK_YAW_DEG)
    draw.used.update(("tube_hole", "pipette_tip_offset_xy_m", "pipette_tilt_xy_deg"))
    if "tube_hole" in draw.request:
        hole = draw.request["tube_hole"]
    else:
        hole = int(draw.rng.integers(9))
        draw.sampled = True
    hole_offset(hole, rack_yaw)
    if not draw.request:
        offset,tilt=sample_parked_gun(draw.rng,.239)
    else:
        offset=pair(draw.request.get("pipette_tip_offset_xy_m", [0,0])).tolist()
        tilt=pair(draw.request.get("pipette_tilt_xy_deg", [0,0])).tolist()
    parked_gun(coords["stand"], yaw, offset, tilt, .239)
    draw.applied.update(tube_hole=int(hole), pipette_tip_offset_xy_m=offset, pipette_tilt_xy_deg=tilt)
    if stand_dish_gap_m(coords["stand"], coords["cup"], yaw) < PIPETTE_MIN_STAND_CUP_GAP:
        raise UnavailableLayout("Stand and cup lack native clearance")
    sx, sy = STAND_BASE_HALF_XY_M
    outlines = {"stand": footprint(coords["stand"], yaw, [-sx, -sy, sx, sy]),
                "cup": coords["cup"] + cup_outline(),
                "rack": footprint(coords["rack"], rack_yaw, [-RACK_FOOT_HALF_SPAN] * 2 + [RACK_FOOT_HALF_SPAN] * 2)}
    from tools.variation.rectangular_audit import GAP_MM, SUPPORT_MM
    inset = np.array([[1., 1.], [-1., -1.]]) * SUPPORT_MM / 1000
    clear_table(outlines, TABLE + inset, GAP_MM / 1000)
    return {"stand_yaw_deg": yaw, "rack_yaw_deg": rack_yaw, "tube_hole": int(hole),
            "pipette_tip_offset_xy_m": offset, "pipette_tilt_xy_deg": tilt,
            **{k + "_xy_m": v.tolist() for k, v in coords.items()}}


def transfer_channels(source, target, candidate):
    from .handoff import physical_objects
    state, channels = physical_objects(source, candidate)
    start = source.profile_records[0]["layout"]
    end = target.profile_records[0]["layout"]
    if any(not np.allclose(start[key], end[key], atol=2e-6, rtol=0) for key in start):
        raise UnavailableLayout("Reset both workstations to the same fixed coordinates")
    parking = source.eval.parking_state()
    if not parking["returned"].item():
        raise UnavailableLayout("Pipette must be returned, stationary and clear of the hand at transfer")
    if not parking["released"].item():
        raise UnavailableLayout("Pipette plunger must be released at transfer")
    from .pipette_park import live, native_support_candidate
    support=live(source)
    if not native_support_candidate(support,source.sim_config.scene_config.contact_offset):
        raise UnavailableLayout(f"Pipette must reach the native tip rest and pass through both stand guides: {support}")
    axis, wall = tube_guide_margins(source)
    if not (axis and wall):
        raise UnavailableLayout(f"Test tube must clear both guide grids at transfer (axis={axis}, wall={wall})")
    # The aspiration task's native success stays true after dispensing. Only
    # the parked state between the two real presses can start the receiver.
    phase, first, second = state["pipette_task_state"][0, :3].tolist()
    if phase != 1 or first != 1 or second != 0:
        raise UnavailableLayout("Pipette transfer requires completed aspiration and no dispense press")
    candidate["pipette_task_state"] = state["pipette_task_state"].clone()
    return channels + [("pipette_task_state", None)], "Five objects and six evaluator channels; receiver arm start retained."


def tube_guide_margins(env):
    """Check the full axis crossing and the measured collision wall at both grid slabs."""
    measurement = pipette_guide.measure(env)
    return measurement["axis_inside"], measurement["wall_inside"]


def restore_batch(env, state, selected):
    """Combine the singleton aliases written by older multi-scene Pipette snapshots."""
    if env.num_envs == 1 or not isinstance(state, dict):
        return state
    result = dict(state)
    for section, roles in (("actors", ("sample_cup", "test_tube", "tube_rack", "pipette_stand")),
                           ("articulations", ("pipette",))):
        entries = dict(state.get(section, {}))
        for role in roles:
            aliases = {i: entries.pop(f"{role}_{i}") for i in range(env.num_envs) if f"{role}_{i}" in entries}
            if not aliases:
                continue
            if any(i not in aliases for i in selected):
                raise ValueError(f"Incomplete legacy {role} rows for the selected environments")
            parts = [torch.as_tensor(aliases[i], device=env.device) for i in selected]
            if any(part.ndim != 2 or part.shape[0] != 1 for part in parts):
                raise ValueError(f"Legacy {role} aliases must be single rows")
            batch = torch.cat(parts)
            if role in entries and not torch.equal(torch.as_tensor(entries[role], device=env.device), batch):
                raise ValueError(f"Legacy {role} aliases disagree with the batched state")
            entries[role] = batch
        if section in state:
            result[section] = entries
    return result


class ApplyLayout:
    def __init__(self,*args,**kwargs):
        self._fixed_finger_qpos=kwargs.pop("fixed_finger_qpos",None)
        super().__init__(*args,**kwargs)

    def step(self, action):
        result = super().step(action)
        if self.num_envs == 1 and self.gpu_sim_enabled and self.stage == "AspirateLiquid":
            self._successful_step = int(self.elapsed_steps.item()) if result[4]["success"].item() else None
        return result

    def _load_scene(self, options):
        super()._load_scene(options)
        if self.num_envs > 1:
            # Both the merged view and its one-row constituents are registered by
            # the native builder. Only the merged view has one row per scene.
            registry = self.scene.state_dict_registry
            for role in ("sample_cup", "test_tube", "tube_rack", "pipette_stand", "pipette"):
                objects = registry.articulations if role == "pipette" else registry.actors
                for i in range(self.num_envs):
                    self.remove_from_state_dict_registry(objects[f"{role}_{i}"])

    def _initialize_episode(self, env_idx, options):
        if self.profile_rows:
            self._workspace_fixed = self.profile_rows
        super()._initialize_episode(env_idx, options)
        if self._fixed_finger_qpos is not None and "reset_to_env_states" not in options:
            self._initialize_fixed_fingers(env_idx)
        if not self.profile_rows:
            return
        rows = [self.profile_rows[i] for i in env_idx.tolist()]
        rack_positions, rack_rotations, tube_positions = [], [], []
        gun_positions, gun_rotations = [], []
        for row in rows:
            angle = row["rack_yaw_deg"]
            center = np.asarray(row["rack_xy_m"])
            target = center + hole_offset(row["tube_hole"], angle)
            half_angle = np.deg2rad(angle) / 2
            rack_positions.append([*center, self.cfg.table_z])
            rack_rotations.append([np.cos(half_angle), 0., 0., np.sin(half_angle)])
            tube_positions.append([*target, self.cfg.table_z + .003])
            point, quat = parked_gun(row["stand_xy_m"], row["stand_yaw_deg"],
                                     row["pipette_tip_offset_xy_m"], row["pipette_tilt_xy_deg"],
                                     self.cfg.pipette_stand_z)
            point[2] += self.cfg.table_z
            gun_positions.append(point)
            gun_rotations.append(quat)
        def tensor(values):
            return torch.as_tensor(np.asarray(values), dtype=torch.float32, device=self.device)
        self.tube_rack.set_pose(Pose.create_from_pq(tensor(rack_positions), tensor(rack_rotations)))
        upright = tensor([[1., 0., 0., 0.]] * len(rows))
        self.test_tube.set_pose(Pose.create_from_pq(tensor(tube_positions), upright))
        self.pipette.set_pose(Pose.create_from_pq(tensor(gun_positions), tensor(gun_rotations)))

    def _initialize_fixed_fingers(self,env_idx):
        # Use the native articulation and hand controller during the ordinary
        # initialization, before the SDK applies the new subscene transforms.
        robot=self.agent.robot
        hands=[c for name,c in self.agent.controller.controllers.items() if name=="hand" or name.endswith("_hand")]
        indices=[i for hand in hands for i in hand.active_joint_indices.tolist()]
        names=[robot.active_joints[i].name for i in indices]
        fixed=self._fixed_finger_qpos
        if not isinstance(fixed,dict) or set(names)!=set(fixed):
            raise ValueError("A fixed Pipette hand start must name every active finger joint and no arm joints")
        values=torch.as_tensor([fixed[n] for n in names],device=self.device,dtype=robot.qpos.dtype)
        if not torch.isfinite(values).all():raise ValueError("Non-finite Pipette finger start")
        qpos=robot.qpos[env_idx].clone()
        qpos[:,indices]=values
        robot.set_qpos(qpos)
        for hand in hands:hand.reset()

    def _forget_native_profile_record(self, i):
        self._workspace_records.pop(i, None)

    def _publish_profile_record(self, i, record, info):
        native = dict(version="position-profile-1", env_idx=i, **{k: record[k] for k in
                      ("profile","seed","draw_index","mode","layout")})
        self._workspace_records[i] = native
        info.setdefault("workspace_episode", {})[str(i)] = dict(native)

    def profile_objects(self, i):
        return {k: (getattr(self, k), i) for k in ("pipette_stand","pipette","sample_cup","tube_rack","test_tube")}
