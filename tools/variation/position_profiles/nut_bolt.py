"""Free-object centres and the shared pick/seat/turn receiving domain."""
import math
from numbers import Integral

import numpy as np

from tasks.nut_bolt import nut_bolt_pick_bolt, nut_bolt_seat_nut, nut_bolt_turn_nut
from tasks.nut_bolt.workspace import _shared_receiving_catalog, shared_pick_catalog
from tasks.nut_bolt.nut_bolt_long import NutBoltLongEnv
from .geometry import UnavailableLayout, clear_table, footprint

STAGES = {s: f"NutBolt{s}-Sharpa-v1" for s in ("PickBolt", "SeatNut", "TurnNut")}
LEGACY_TASK_WIDTHS = (19, 20, 22)
OVERVIEW = "PickBolt"
REQUEST_FIELDS = {'component', 'preset', 'donor_index'} | {
    role + suffix for role in ('bolt', 'nut', 'axis') for suffix in ("_xy_m", "_uv", "_yaw_deg")
}
BOLT = [[-.362,-.566],[-.184,1.014]]
NUT = [[-.085,-.425],[.161,-.119]]
AXIS = np.array([[-.171,-.054],[-.069,.056]])
CENTER = np.asarray(NutBoltLongEnv.bolt_place_center_xy)
RADIUS = NutBoltLongEnv.bolt_place_radius - NutBoltLongEnv.hex_head_circumradius
TABLE = [[-.4245,-1.209],[.7845,1.209]]


def workspace_mode(stage):
    return "shared_table"


def axis_inside(profile, xy):
    if profile == "wide":
        return float(np.linalg.norm(xy - CENTER)) <= RADIUS + 2e-8
    return bool(np.all(xy >= AXIS[0] - 2e-8) and np.all(xy <= AXIS[1] + 2e-8))


def donor_row(stage, draw):
    choices = _shared_receiving_catalog()[stage]["layouts"]
    draw.used.add("donor_index")
    index = draw.request.get("donor_index")
    if index is None:
        draw.sampled = True
        index = int(draw.rng.integers(len(choices)))
    if isinstance(index, bool) or not isinstance(index, Integral) or not 0 <= index < len(choices):
        raise UnavailableLayout("Unknown receiving-state index")
    draw.applied["donor_index"] = int(index)
    return choices[index]


def layout(stage, profile, draw):
    draw.used.add("component")
    component = draw.request.get("component", "table")
    draw.applied["component"] = component
    if component == "recorded":
        # Settling can move a free nut a fraction of a millimetre past its spawn box.
        # Replay the original receiving state exactly, including that displacement.
        catalog = shared_pick_catalog() if stage == "PickBolt" else _shared_receiving_catalog()[stage]
        preset = draw.request.get("preset")
        if not isinstance(preset, str) or preset not in catalog["presets"]:
            raise UnavailableLayout("Recorded replay requires a public preset")
        draw.used.add("preset")
        draw.applied["preset"] = preset
        from copy import deepcopy
        return deepcopy(catalog["layouts"][catalog["presets"][preset]])
    if component != "table":
        raise UnavailableLayout("Unknown nut and bolt component")
    row, outlines = {}, {}
    if stage == "PickBolt":
        xy = draw.xy("bolt", BOLT)
        yaw = draw.parameter("bolt_yaw_deg", -30, 30)
        row.update(bolt_spawn_xy_m=xy.tolist(), bolt_spawn_yaw_deg=yaw)
        # At the native 90-degree spawn tilt the bolt's local axis is horizontal.
        radius = NutBoltLongEnv.hex_head_circumradius
        # The head ends at -height/2. Only the tapered tip extends beyond +height/2.
        half = NutBoltLongEnv.bolt_height / 2
        outlines["bolt"] = footprint(xy, yaw, [-half,-radius,half + NutBoltLongEnv.bolt_tip_height,radius])
    else:
        source = donor_row(stage, draw)
        bounds = AXIS if profile == "rectangular" else [CENTER - RADIUS, CENTER + RADIUS]
        xy = draw.xy("axis", bounds)
        if not axis_inside(profile, xy):
            raise UnavailableLayout("Bolt head extends outside the receiving disc", "axis_disc")
        row.update(upright_bolt_xy_m=xy.tolist(), upright_bolt_yaw_deg=source["upright_bolt_yaw_deg"])
        r = NutBoltLongEnv.hex_head_circumradius
        outlines["axis"] = footprint(xy, 0, [-r,-r,r,r])
        if stage == "TurnNut":
            row["threaded_nut_relative_yaw_deg"] = source["threaded_nut_relative_yaw_deg"]
    if stage in ("PickBolt","SeatNut"):
        xy = draw.xy("nut", NUT)
        row["table_nut_xy_m"] = xy.tolist()
        if stage == "PickBolt":
            row["free_nut_yaw_deg"] = draw.parameter("nut_yaw_deg", -30, 30)
        else:
            # XY may move; height, quaternion and both velocities remain the exact donor state.
            row["free_nut_yaw_deg"] = source["free_nut_yaw_deg"]
            row["free_nut_handoff"] = list(source["free_nut_handoff"])
        r = NutBoltLongEnv.nut_circumradius
        outlines["nut"] = footprint(xy, 0, [-r,-r,r,r])
    clear_table(outlines, TABLE)
    return row


def overview_layout(profile, draw, row):
    if draw.applied["component"] == "recorded":
        raise UnavailableLayout("Recorded presets belong to individual short tasks")
    other = layout("TurnNut", profile, draw)
    axis = np.array(other["upright_bolt_xy_m"])
    nut = np.array(row["table_nut_xy_m"])
    if np.linalg.norm(axis - nut) <= 2 * NutBoltLongEnv.nut_circumradius:
        raise UnavailableLayout("Loose nut overlaps the example assembly")
    if np.linalg.norm(axis - row["bolt_spawn_xy_m"]) <= .055 + NutBoltLongEnv.nut_circumradius:
        raise UnavailableLayout("Loose bolt overlaps the example assembly")
    return other


def transfer_channels(source, target, candidate):
    from .handoff import physical_objects
    state, channels = physical_objects(source, candidate)
    lock = source._bolt_lock_pose[0, :2].detach().cpu().numpy()
    if not bool(source._bolt_locked[0]) or not axis_inside(source.profile, lock):
        raise UnavailableLayout("Donor lock is outside the receiver domain")
    actual = source.bolt.pose.raw_pose[0].detach().cpu().numpy()
    locked = source._bolt_lock_pose[0].detach().cpu().numpy()
    rotation_error = min(np.linalg.norm(actual[3:] - locked[3:]), np.linalg.norm(actual[3:] + locked[3:]))
    if not (np.linalg.norm(actual[:3] - locked[:3]) <= 2e-5 and rotation_error <= 2e-5):
        raise UnavailableLayout("Measured bolt no longer occupies its locked pose")
    if target.stage == "SeatNut":
        xy = source.nut.pose.p[0,:2].detach().cpu().numpy()
        if np.any(xy < np.array(NUT[0]) - .001) or np.any(xy > np.array(NUT[1]) + .001):
            raise UnavailableLayout("Loose nut left its spawn domain by more than 1 mm")
        pose = source.nut.pose
        # Reuse the native support-plane window. Both faces of the measured
        # bottom ring must stay inside it, so a nut balanced on one edge fails.
        frame = pose.to_transformation_matrix()[0].detach().cpu().numpy()
        vertices = source._nut_local_vertices.reshape(-1, 3).detach().cpu().numpy()
        bottom = vertices[vertices[:, 2] < 0]
        heights = bottom @ frame[2, :3] + frame[2, 3]
        if not (frame[2, 2] >= source.nut_tilt_cos_threshold and
                np.all((heights >= source.bolt_bottom_min_z) & (heights <= source.bolt_bottom_max_z))):
            raise UnavailableLayout("Loose nut support requires a flat bottom ring on the table")
        if not (source.nut.get_linear_velocity().norm().item() < source.nut_static_threshold and
                source.nut.get_angular_velocity().norm().item() < source.nut_angular_static_threshold):
            raise UnavailableLayout("Loose nut motion exceeds the receiving rest limits")
    elif not bool(source._nut_engaged[0]):
        raise UnavailableLayout("Threaded nut must be engaged before turning")
    else:
        pose = source._nut_pose()
        radial = np.linalg.norm(pose.p[0, :2].detach().cpu().numpy() - lock)
        gap = abs(float(source._nut_lowest_z(pose).item()) - source.platform_start_z)
        if not (radial < source.nut_xy_align_threshold and gap < source.nut_seat_z_window
                and source._nut_orientation().item() > source.nut_tilt_cos_threshold):
            raise UnavailableLayout("Engaged nut must still be seated on the receiving axis")
    # Keep receiver phase, elapsed-clock bookkeeping and stage-local success counters.
    physical = candidate["screwing_task_state"]
    physical[:,2:4] = state["screwing_task_state"][:,2:4]
    physical[:,6:21] = state["screwing_task_state"][:,6:21]
    physical[:,22] = state["screwing_task_state"][:,22]
    return channels + [("screwing_task_state", None)], "Physical lock, loose or engaged nut, joint and velocities; receiver phase and clock retained."


class ApplyLayout:
    def _load_scene(self, options):
        super()._load_scene(options)
        if self.overview:
            from .preview import visual_copy
            self.example_bolt = visual_copy(self, self.bolt, "assembly_bolt")
            self.example_nut = visual_copy(self, self.nut, "assembly_nut")

    def _initialize_episode(self, env_idx, options):
        super()._initialize_episode(env_idx, options)
        if self.overview and self.profile_rows:
            from .preview import upright
            row = self.profile_rows[0]
            xy, yaw = row["upright_bolt_xy_m"], row["upright_bolt_yaw_deg"]
            self.example_bolt.set_pose(upright(xy, self.bolt_height/2, yaw))
            self.example_nut.set_pose(upright(xy, self.platform_start_z + self.nut_half_height,
                                               yaw + row["threaded_nut_relative_yaw_deg"]))

    def _requested_position_layout(self, indices, options):
        if not self.profile_rows:
            return super()._requested_position_layout(indices, options)
        rows = [self.profile_rows[i] for i in indices]
        return {k: [math.radians(r[k]) if k.endswith("_deg") else r[k] for r in rows] for k in rows[0]}

    def _forget_native_profile_record(self, i):
        self._nut_workspace.records[i] = None

    def _publish_profile_record(self, i, record, info):
        self._nut_workspace.records[i] = {k: record[k] for k in ("profile","seed","draw_index","mode","layout")}
        self._nut_workspace.records[i].update(version="position-profile-1", env_idx=i)

    def profile_objects(self, i):
        objects = {k: (getattr(self, k, None), i) for k in ("bolt","nut","threaded_nut","platform")}
        if self.overview:
            objects.update(assembly_bolt=(self.example_bolt,i), assembly_nut=(self.example_nut,i))
        return objects
