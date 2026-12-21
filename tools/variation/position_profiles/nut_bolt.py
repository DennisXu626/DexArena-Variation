"""Free-object centres and the shared pick/seat/turn receiving domain."""
import math
import json
from hashlib import sha256
from pathlib import Path
from .review import evidence_directory
from ..rectangular_audit import GAP_MM, SUPPORT_MM
from numbers import Integral

import numpy as np

from tasks.nut_bolt import nut_bolt_pick_bolt, nut_bolt_seat_nut, nut_bolt_turn_nut
from tasks.nut_bolt.workspace import _shared_receiving_catalog, shared_pick_catalog
from tasks.nut_bolt.nut_bolt_long import NutBoltLongEnv
from .geometry import UnavailableLayout, clear_table, footprint
from .nut_boundary import approved_boxes
from .nut_geometry import check_placement_gap, validate_rectangles

CUDA_HANDOFF = True
STAGES = {s: f"NutBolt{s}-Sharpa-v1" for s in ("PickBolt", "SeatNut", "TurnNut", "Long")}
LEGACY_TASK_WIDTHS = (19, 20, 22)
OVERVIEW = "PickBolt"
REQUEST_FIELDS = {'component', 'preset', 'donor_index'} | {
    role + suffix for role in ('bolt', 'nut', 'axis') for suffix in ("_xy_m", "_uv", "_yaw_deg")
}


def review_config():
    """Validate the live range against the archived operator preview and signed screening."""
    path = Path(__file__).with_name("nut_review_bounds.json")
    conf = json.loads(path.read_bytes())
    raw = path.with_name("nut_preview.json").read_bytes()
    if conf.get("preview_sha256") != sha256(raw).hexdigest():
        raise ValueError("Unrecognized Nut and Bolt preview")
    approved = approved_boxes(evidence_directory("nut_bolt"))
    preview = validate_rectangles(json.loads(raw), approved, "manual-review")
    boxes = validate_rectangles(conf, preview, "teleoperation-final")
    check_placement_gap(boxes, 1000 * NutBoltLongEnv.bolt_place_center_xy[1],
                        1000 * NutBoltLongEnv.bolt_place_radius, GAP_MM)
    return conf


CONFIG = review_config()
BOLT, NUT = [np.asarray(CONFIG["world_mm"][k], float).reshape(2,2)/1000 for k in ("bolt","nut")]
CENTER = np.asarray(NutBoltLongEnv.bolt_place_center_xy)
RADIUS = NutBoltLongEnv.bolt_place_radius
TABLE = np.array([[-.4245,-1.209],[.7845,1.209]])
NUT_R = np.hypot(NutBoltLongEnv.nut_circumradius*np.cos(np.pi/6) +
                 NutBoltLongEnv.nut_wall_thickness/2, NutBoltLongEnv.nut_circumradius*.55)


def workspace_mode(stage):
    return None if stage == "Long" else "shared_table"


def axis_inside(xy, yaw_deg):
    angles = np.deg2rad(yaw_deg) + np.arange(6)*np.pi/3
    vertices = np.asarray(xy) + NutBoltLongEnv.hex_head_circumradius * np.c_[np.cos(angles),np.sin(angles)]
    return bool(np.max(np.linalg.norm(vertices-CENTER,axis=1)) <= RADIUS + 1e-9)


def loose_clearance(xy, axis, yaw_deg, radius=NUT_R):
    """Distance to the actual hex head. The shaft lies inside its projection.

    The platform begins at 54 mm, above the free resting nut's top + 20 mm.
    If the nut moves, the substep monitor must check its 3-D distances anew.
    """
    t = np.deg2rad(yaw_deg) + np.arange(6)*np.pi/3
    a = np.asarray(axis) + NutBoltLongEnv.hex_head_circumradius * np.c_[np.cos(t),np.sin(t)]
    e = np.roll(a,-1,axis=0)-a
    d = np.asarray(xy)-a
    if np.all(e[:,0]*d[:,1]-e[:,1]*d[:,0]>=0):
        return -radius
    u = np.clip((e*d).sum(axis=1)/(e*e).sum(axis=1),0,1)
    return np.linalg.norm(d-u[:,None]*e,axis=1).min()-radius


def seat_nut_replay(record):
    """Return (seed, reset options) for a single-scene SeatNut profile record.

    Only the requested yaw is limited to ±30°. The settled donor quaternion is
    measured state. Never convert it to a new request, even when just in range.
    """
    from copy import deepcopy

    if record.get("profile") != "rectangular" or record.get("stage") != "SeatNut":
        raise ValueError("Expected a rectangular SeatNut reset record")
    seed = record.get("native_reset_seed")
    if isinstance(seed, bool) or not isinstance(seed, Integral):
        raise ValueError("Expected a single-scene reset with native_reset_seed")
    request = record["request"]
    resolved = record["coordinates"]
    replay = deepcopy(request if record["mode"] == "fixed" else resolved)
    if replay.get("component", "table") == "table":
        if replay.get("donor_index") is None:
            replay["donor_index"] = resolved["donor_index"]
        if "nut_yaw_deg" not in request:
            replay.pop("nut_yaw_deg", None)
    return int(seed), {"profile_layout": {"0": replay}}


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
    if profile != "rectangular":
        raise ValueError("Only rectangular is supported")
    if stage == "Long":
        stage = "PickBolt"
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
        row = deepcopy(catalog["layouts"][catalog["presets"][preset]])
        for field, domain in (("bolt_spawn_xy_m",BOLT),("table_nut_xy_m",NUT)):
            if field in row and (np.any(row[field]<domain[0]) or np.any(row[field]>domain[1])):
                raise UnavailableLayout(f"Archived {field} is outside the current rectangle")
        if "upright_bolt_xy_m" in row and not axis_inside(row["upright_bolt_xy_m"],row["upright_bolt_yaw_deg"]):
            raise UnavailableLayout("Archived lock is outside the disc","axis_disc")
        return row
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
        # Union of three axial sections. One full-width box around the tip
        # would spuriously reject legal positions on the closest shared edge.
        for part,lo,hi,width in (("head",-half,-half+NutBoltLongEnv.hex_head_height,radius),
                                 ("shaft",-half,half,.015),
                                 ("tip",half,half+NutBoltLongEnv.bolt_tip_height,.012)):
            section=footprint(xy,yaw,[lo,-width,hi,width])
            outlines[part]=section
    else:
        source = donor_row(stage, draw)
        # The enclosing square is only a proposal for joint rejection sampling.
        xy = draw.xy("axis", [CENTER - RADIUS, CENTER + RADIUS])
        yaw = (draw.parameter("axis_yaw_deg",-180.,180.) if "axis_yaw_deg" in draw.request
               else source["upright_bolt_yaw_deg"])
        if not axis_inside(xy, yaw):
            raise UnavailableLayout("Head vertex beyond native placement circle", "axis_disc")
        row.update(upright_bolt_xy_m=xy.tolist(), upright_bolt_yaw_deg=yaw)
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
            if "nut_yaw_deg" in draw.request:
                # Rotate the donor about world Z. Preserve measured tilt and rotate
                # the horizontal components of both physical velocity vectors.
                from scipy.spatial.transform import Rotation
                yaw = draw.parameter("nut_yaw_deg", -30, 30)
                handoff = row["free_nut_handoff"]
                initial = Rotation.from_quat(np.roll(handoff[1:5],-1))
                change = Rotation.from_euler("z", yaw-initial.as_euler("xyz",degrees=True)[2],degrees=True)
                handoff[1:5] = np.roll((change*initial).as_quat(),1).tolist()
                handoff[5:8] = change.apply(handoff[5:8]).tolist()
                handoff[8:11] = change.apply(handoff[8:11]).tolist()
                row["free_nut_yaw_deg"] = yaw
            if loose_clearance(xy,row["upright_bolt_xy_m"],row["upright_bolt_yaw_deg"]) < GAP_MM/1000:
                raise UnavailableLayout("Nut too close to the assembly", "clearance:axis/nut")
        r = NUT_R
        outlines["nut"] = footprint(xy, 0, [-r,-r,r,r])
    table=TABLE+np.array([[1],[-1]])*SUPPORT_MM/1000
    if "head" in outlines:
        for part in ("head","shaft","tip"):
            clear_table({part:outlines[part],"nut":outlines["nut"]},table,gap=GAP_MM/1000)
    else:
        clear_table(outlines,table,gap=GAP_MM/1000)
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


def validate_donor(source, slot, receiver_stage):
    """Verify physical support and locking for the selected live scene."""
    lock = source._bolt_lock_pose[slot, :2].detach().cpu().numpy()
    frame = source.bolt.pose.to_transformation_matrix()[slot].detach().cpu().numpy()
    yaw = np.rad2deg(np.arctan2(frame[1,0],frame[0,0]))
    if not bool(source._bolt_locked[slot]) or not axis_inside(lock, yaw):
        raise UnavailableLayout("Donor lock is outside the receiver domain")
    actual = source.bolt.pose.raw_pose[slot].detach().cpu().numpy()
    locked = source._bolt_lock_pose[slot].detach().cpu().numpy()
    rotation_error = min(np.linalg.norm(actual[3:] - locked[3:]), np.linalg.norm(actual[3:] + locked[3:]))
    if not (np.linalg.norm(actual[:3] - locked[:3]) <= 2e-5 and rotation_error <= 2e-5):
        raise UnavailableLayout("Measured bolt no longer occupies its locked pose")
    if receiver_stage == "SeatNut":
        xy = source.nut.pose.p[slot,:2].detach().cpu().numpy()
        pose = source.nut.pose
        # Reuse the native support-plane window. Both faces of the measured
        # bottom ring must stay inside it, so a nut balanced on one edge fails.
        frame = pose.to_transformation_matrix()[slot].detach().cpu().numpy()
        vertices = source._nut_local_vertices.reshape(-1, 3).detach().cpu().numpy()
        bottom = vertices[vertices[:, 2] < 0]
        heights = bottom @ frame[2, :3] + frame[2, 3]
        if not (frame[2, 2] >= source.nut_tilt_cos_threshold and
                np.all((heights >= source.bolt_bottom_min_z) & (heights <= source.bolt_bottom_max_z))):
            raise UnavailableLayout("Loose nut support requires a flat bottom ring on the table")
        projected = vertices @ frame[:2,:3].T
        top = (vertices @ frame[2,:3] + frame[2,3]).max()
        if (loose_clearance(xy,lock,yaw,np.linalg.norm(projected,axis=1).max())<GAP_MM/1000 or
                source.platform_start_z-2*source.platform_half_height-top<GAP_MM/1000):
            raise UnavailableLayout("Loose nut too close to the locked assembly")
        if not (source.nut.get_linear_velocity()[slot].norm().item() < source.nut_static_threshold and
                source.nut.get_angular_velocity()[slot].norm().item() < source.nut_angular_static_threshold):
            raise UnavailableLayout("Loose nut motion exceeds the receiving rest limits")
    elif not bool(source._nut_engaged[slot]):
        raise UnavailableLayout("Threaded nut must be engaged before turning")
    else:
        pose = source._nut_pose()
        radial = np.linalg.norm(pose.p[slot, :2].detach().cpu().numpy() - lock)
        gap = abs(float(source._nut_lowest_z(pose).reshape(-1)[slot].item()) - source.platform_start_z)
        if not (radial < source.nut_xy_align_threshold and gap < source.nut_seat_z_window
                and source._nut_orientation().reshape(-1)[slot].item() > source.nut_tilt_cos_threshold):
            raise UnavailableLayout("Engaged nut must still be seated on the receiving axis")


def copy_mechanism(state, candidate):
    # Keep receiver phase, elapsed-clock bookkeeping and stage-local success counters.
    physical = candidate["screwing_task_state"]
    physical[:,2:4] = state["screwing_task_state"][:,2:4]
    physical[:,6:21] = state["screwing_task_state"][:,6:21]
    physical[:,22] = state["screwing_task_state"][:,22]


def transfer_channels(source, target, candidate):
    from .handoff import physical_objects
    state, channels = physical_objects(source, candidate)
    validate_donor(source, 0, target.stage)
    copy_mechanism(state, candidate)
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
        if self._nut_workspace is not None:
            self._nut_workspace.records[i] = None

    def _publish_profile_record(self, i, record, info):
        if self._nut_workspace is None:
            return
        self._nut_workspace.records[i] = {k: record[k] for k in ("profile","seed","draw_index","mode","layout")}
        self._nut_workspace.records[i].update(version="position-profile-1", env_idx=i)

    def profile_objects(self, i):
        objects = {k: (getattr(self, k, None), i) for k in ("bolt","nut","threaded_nut","platform")}
        if self.overview:
            objects.update(assembly_bolt=(self.example_bolt,i), assembly_nut=(self.example_nut,i))
        return objects


class LONG_LAYOUT(ApplyLayout):
    """Supply the two free poses through the native placement hooks on full reset."""
    def _initialize_episode(self, env_idx, options):
        if options.get("task_phase","full") != "full":
            raise ValueError("Long requires a full native episode")
        self._long_start = (self._requested_position_layout(env_idx.tolist(), options)
                            if self.profile_rows else None)
        try:
            super()._initialize_episode(env_idx, options)
        finally:
            self._long_start = None

    def _place_bolt(self, env_idx, b, already_placed=False, layout=None):
        super()._place_bolt(env_idx, b, already_placed, layout=self._long_start)

    def _place_nut_on_table(self, env_idx, b, layout=None):
        super()._place_nut_on_table(env_idx, b, layout=self._long_start)
