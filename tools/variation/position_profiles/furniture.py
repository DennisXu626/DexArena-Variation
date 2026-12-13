"""Shared-table rack, supported panel receiving poses and the two native rail mechanisms."""
from pathlib import Path
import json
from itertools import product
import math
from functools import partial
from types import FunctionType

import numpy as np
import sapien
import torch
from scipy.spatial import ConvexHull
from mani_skill.utils.structs import Pose

from tasks.furniture_assembly import furniture_assembly_fasten_screw, furniture_assembly_insert_rail, furniture_assembly_long
from tasks.furniture_assembly import furniture_assembly_lay_flat_panel as lay
from tools.variation.rectangular_audit import GAP_MM, SUPPORT_MM
from .furniture_candidate import operator_rectangles
from .furniture_distance import classify, native_parts, pair_distance, world_parts
from .furniture_slot import slot_pose
from .furniture_joint_checks import polygon_gap
from .furniture_reserved_zone import corners, native_zone_mm, pose_gap_mm
from .furniture_receiving import verify_panel, verify_pair
from .geometry import UnavailableLayout, rotation

CUDA_HANDOFF = True
STAGES = {s: f"FurnitureAssembly{s}-Sharpa-v1" for s in ("LayFlatPanel", "InsertRail", "FastenScrew", "Long")}
OVERVIEW = "LayFlatPanel"
SLOT = {"panel_slot_along_m": .012, "panel_slot_cross_m": .001, "panel_slot_lean_deg": 1.5}
REQUEST_FIELDS = set(SLOT) | {"component"} | {
    role + suffix for role in ("rack", "rail", "panel", "assembly", "insert_rail")
    for suffix in ("_xy_m", "_uv", "_yaw_deg")
}
_DATA = Path(__file__).resolve().parents[3] / "docs/variation/position_profiles/furniture/rectangular"
_CERTIFICATE = json.loads((_DATA / "reserved-zone-certificate.json").read_bytes())
_GEOMETRY = _CERTIFICATE["best"]
_PAINT = native_zone_mm()
if (not _CERTIFICATE["closed"] or _CERTIFICATE["required_gap_mm"] != GAP_MM
        or not np.array_equal(_PAINT, _CERTIFICATE["zone_xyxy_mm"])):
    raise RuntimeError("Furniture reserve differs from the native painted area")


def runtime_ranges(approval=None):
    bounds = operator_rectangles(approval)
    return tuple(np.array(bounds[name]).reshape(2, 2) / 1000 for name in ("rack", "rail"))


RACK, RAIL = runtime_ranges()
CENTER = np.asarray(lay.PLACE_CENTER)
PANEL = np.array(lay.PANEL_HALF[:2])
ZONE = np.asarray(lay.PLACE_REGION_HALF_SIZE)
TABLE = np.array([[-.4245, -1.209], [.7845, 1.209]])


def workspace_mode(stage):
    if stage == "Long":
        return None
    return "shared_table" if stage == "LayFlatPanel" else True


def panel_half(mode, yaw):
    """Legal centres for this heading: all four panel corners must be in the painted area."""
    return ZONE - np.abs(rotation(yaw)) @ PANEL


def panel_pose(draw, role):
    # A requested heading may be reversed. Random headings use the native near-zero working side.
    key = role + "_yaw_deg"
    limit = 180 if key in draw.request else math.degrees(lay.PANEL_YAW_TOL)
    yaw = draw.parameter(key, -limit, limit)
    half = panel_half("rectangular", yaw)
    if (half < 0).any():
        raise UnavailableLayout(f"{role} corners extend beyond the painted area at {yaw:g} degrees")
    xy = draw.xy(role, [CENTER-half, CENTER+half])
    return [*xy.tolist(), yaw]


def check_reserved_station(role, xy, yaw):
    kind = "loaded-rack" if role == "rack" else "wing-rail"
    half = _CERTIFICATE["materials"][kind]["half_mm"]
    gap = pose_gap_mm(1000*np.asarray(xy), yaw, half, _PAINT)
    if not gap >= GAP_MM:
        raise UnavailableLayout(f"{role} leaves {gap:.9f} mm to the native painted area")


def layout(stage, profile, draw):
    if profile != "rectangular":
        raise UnavailableLayout("Furniture position variation requires rectangular")
    if "component" in draw.request:
        if draw.request["component"] != "table":
            raise UnavailableLayout("Furniture has one rectangular tabletop component")
        draw.used.add("component")
    poses = {}
    for role, bounds in (("rack", RACK), ("rail", RAIL)):
        if role == "rail" and stage == "FastenScrew":
            continue
        yaw = draw.parameter(role+"_yaw_deg", -30., 30.)
        xy = draw.xy(role, bounds)
        check_reserved_station(role, xy, yaw)
        poses[role] = [*xy.tolist(), yaw]
    if stage in ("LayFlatPanel", "Long"):
        poses["slot"] = slot_pose(draw, SLOT)
    else:
        try:
            poses["panel"] = panel_pose(draw, "panel")
            verify_panel(stage, poses, poses["panel"])
        except UnavailableLayout:
            if any(key in draw.request for key in ("panel_xy_m", "panel_uv", "panel_yaw_deg")):
                raise
            # The joint certificate supplies a legal receiver even at the tightest
            # joint layout. Explicit panel requests always keep their own geometry.
            x,y = np.asarray(_GEOMETRY["panel_xy_mm"])/1000
            poses["panel"]=[float(x),float(y),0.]
            half=panel_half("rectangular",0.)
            draw.bounds["panel"]=[(CENTER-half).tolist(),(CENTER+half).tolist()]
            draw.applied["panel_yaw_deg"]=0.
            draw.applied["panel_uv"]=((np.array([x,y])-CENTER+half)/(2*half)).tolist()
            verify_panel(stage, poses, poses["panel"])
    return poses


def overview_layout(profile, draw, row):
    panel = panel_pose(draw, "assembly")
    yaw = draw.parameter("insert_rail_yaw_deg", -30, 30)
    xy = draw.xy("insert_rail", RAIL)
    check_reserved_station("rail", xy, yaw)
    return {"assembly": panel, "insert_rail": [*xy.tolist(), yaw]}


def loose_rail_outline(rail):
    """Project the web, flanges and moving wing head using their live link frames."""
    cloud = []
    corners = np.asarray(list(product((-1., 1.), repeat=3)))
    angle = 2 * np.pi / 256
    normal = np.column_stack((np.cos(np.arange(256) * angle), np.sin(np.arange(256) * angle)))
    tangent = np.column_stack((-normal[:, 1], normal[:, 0]))
    for link in rail.links:
        link_frame = link.pose.to_transformation_matrix()[0].detach().cpu().numpy()
        for shape in link._objs[0].get_collision_shapes():
            frame = link_frame @ shape.local_pose.to_transformation_matrix()
            if isinstance(shape, sapien.physx.PhysxCollisionShapeBox):
                xy = (corners * shape.half_size) @ frame[:2, :3].T + frame[:2, 3]
            elif isinstance(shape, sapien.physx.PhysxCollisionShapeCylinder):
                # A native cylinder runs along local X. Intersect neighbouring support
                # lines to enclose its projection. The four table normals occur exactly.
                axial = normal @ frame[:2, 0]
                support = shape.half_length * np.abs(axial) + shape.radius * np.sqrt(np.maximum(0., 1 - axial**2))
                along = (np.roll(support, -1) - np.cos(angle) * support) / np.sin(angle)
                xy = frame[:2, 3] + support[:, None] * normal + along[:, None] * tangent
            else:
                raise UnavailableLayout("Loose rail has an unmeasured collision shape")
            cloud.append(xy)
    points = np.vstack(cloud)
    if not np.isfinite(points).all():
        raise UnavailableLayout("Loose rail collision pose must be finite")
    return points[ConvexHull(points).vertices]


def check_loose_rail(source):
    """The web's four bottom corners must rest on the tabletop at the receiving step."""
    native = furniture_assembly_insert_rail
    mat = source.rail.pose.to_transformation_matrix()[0].detach().cpu().numpy()
    hx, hy, hz = native.RAIL_HALF
    bottom = np.asarray([[x, y, -hz] for x in (-hx, hx) for y in (-hy, hy)])
    bottom_corners = bottom @ mat[:3, :3].T + mat[:3, 3]
    xy = loose_rail_outline(source.rail)
    if polygon_gap(xy*1000, corners(_PAINT)) < GAP_MM:
        raise UnavailableLayout("Waiting rail intrudes on the native painted area reserve")
    lo, hi = np.asarray(TABLE)
    inset = SUPPORT_MM / 1000
    if not np.isfinite(mat).all() or not ((xy >= lo + inset) & (xy <= hi - inset)).all():
        raise UnavailableLayout(f"Loose rail requires {SUPPORT_MM:g} mm of tabletop support margin")
    if mat[2, 2] < native.RAIL_SEAT_UP_COS or abs(bottom_corners[:, 2]).max() > native.SEAT_DEPTH_TOL:
        raise UnavailableLayout("Loose rail support requires its base flat on the tabletop")
    speeds = [float(v.norm().item()) for v in (source.rail.root_linear_velocity, source.rail.root_angular_velocity)]
    if not (speeds[0] <= native.RAIL_SEAT_LIN_VEL_TOL and speeds[1] <= native.RAIL_SEAT_ANG_VEL_TOL):
        raise UnavailableLayout("Loose rail motion exceeds the receiving rest limits")


def check_transfer_clearances(rack, panel, rail, seated):
    """Validate free solid pairs at the measured transfer frames, including the wing."""
    parts = {k: world_parts(native_parts(a)) for k, a in (("rack", rack), ("rail", rail), ("panel", panel))}
    pairs = [("rack", "rail"), ("rack", "panel")]
    if not seated:
        pairs.append(("panel", "rail"))
    for a, b in pairs:
        verify_pair(parts[a],parts[b],a+"/"+b)


def transfer_channels(source, target, candidate):
    # The three assets deliberately use a wing, cross-slot and wing rail. Only
    # common rigid frames can be carried across this mechanical interface.
    state = source.get_state_dict()
    mat = source.panel.pose.to_transformation_matrix()[0].detach().cpu().numpy()
    projection = np.abs(mat[:2, :2]) @ PANEL
    if np.any(np.abs(mat[:2, 3] - CENTER) + projection > ZONE + 2e-7):
        raise UnavailableLayout("Measured panel is outside the painted receiving area")
    if source.stage == "LayFlatPanel":
        check_loose_rail(source)
        if not bool(source._task_quantities()["placed_now"].item()):
            raise UnavailableLayout("Measured panel must still be placed at transfer")
    elif not bool(source._task_quantities()["seated_now"].item()):
        raise UnavailableLayout("Measured rail must still be seated in the panel")
    rack = source.rack if source.stage == "LayFlatPanel" else source.profile_rack
    check_transfer_clearances(rack, source.panel, source.rail, seated=source.stage == "InsertRail")
    channels = []
    for actor, receiver in ((rack,target.profile_rack),(source.panel,target.panel)):
        key = receiver.name
        # The receiving panel is kinematic. It receives the measured frame.
        candidate["actors"][key][:,:7] = actor.pose.raw_pose
        channels.append(("actors",key))
    rail = candidate["articulations"][target.rail.name]
    rail[:,:7] = source.rail.pose.raw_pose
    if source.stage == "LayFlatPanel":
        rail[:,7:13] = state["articulations"][source.rail.name][:,7:13]
    channels.append(("articulations",target.rail.name))
    return channels, "Rack, panel and rail world frames transferred. Native receiver screw geometry, joint and drive retained."


def check_received_scene(target):
    """The receiver may use a differently shaped screw, so measure its actual bodies again."""
    check_transfer_clearances(target.profile_rack, target.panel, target.rail,
                              seated=target.profile_stage == "FastenScrew")
    if target.profile_stage == "InsertRail":
        check_loose_rail(target)


class ApplyLayout:
    def _load_scene(self, options):
        super()._load_scene(options)
        if self.stage != "LayFlatPanel":
            self.profile_rack = lay.build_panel_rack(self.scene, name="profile_rack")
        if self.overview:
            from .preview import visual_copy
            self.example_insert_rail = furniture_assembly_insert_rail.build_slider_rail(
                self.scene, name="overview_cross_slot_rail", kinematic=True,
                visual_detail=self.visual_detail,
            )
            self.example_panel = visual_copy(self, self.panel, "assembly_panel")
            self.example_rail = {link.name: visual_copy(self, link, "assembly_" + link.name)
                                 for link in self.rail.links if link.name in ("rail_body","screw_head")}

    def _resolved_furniture_rows(self, env_idx):
        if not self.profile_rows:
            return super()._resolved_furniture_rows(env_idx)
        return [{name: [x,y,math.radians(yaw)] for name,(x,y,yaw) in self.profile_rows[i].items()}
                for i in map(int, env_idx)]

    def _initialize_episode(self, env_idx, options):
        super()._initialize_episode(env_idx, options)
        if self.overview and self.profile_rows:
            from .preview import upright
            x, y, yaw = self.profile_rows[0]["insert_rail"]
            self.example_insert_rail.set_pose(upright([x, y], furniture_assembly_insert_rail.RAIL_REST_Z, yaw))
            x, y, yaw = self.profile_rows[0]["assembly"]
            plane = upright([x,y], lay.PANEL_HALF[2], yaw)
            self.example_panel.set_pose(plane)
            native = furniture_assembly_fasten_screw
            seat = plane * Pose.create_from_pq(p=[native.RAIL_SEATED_X_LOCAL,0,native.RAIL_SEATED_Z_LOCAL])
            for name, actor in self.example_rail.items():
                offset = self.rail.pose.inv() * self.rail.links_map[name].pose
                actor.set_pose(seat * offset)
        if self.stage != "LayFlatPanel" and self.profile_rows:
            rows = [self.profile_rows[i]["rack"] for i in map(int, env_idx)]
            values = self.agent.robot.qpos.new_tensor(rows)
            pos = values.clone()
            pos[:,2] = 0
            self.profile_rack.set_pose(Pose.create_from_pq(p=pos, q=lay.yaw_to_quat_wxyz(torch.deg2rad(values[:,2]))))

    def _forget_native_profile_record(self, i):
        self.workspace_records.pop(i, None)

    def _publish_profile_record(self, i, record, info):
        native = {key: record[key] for key in ("profile","seed","draw_index","mode")}
        native["layout"] = {}
        for role, (x, y, deg) in record["layout"].items():
            if role == "slot":
                native["layout"].update(dict(zip(SLOT, (x, y, deg))))
            else:
                native["layout"].update({role + "_xy_m": [x,y], role + "_yaw_deg": deg})
        self.workspace_records[i] = dict(version="position-profile-1", **native)

    def profile_objects(self, i):
        objects = {"rack": (self.rack if self.stage == "LayFlatPanel" else self.profile_rack, i),
                   "panel": (self.panel, i), "rail": (self.rail, i)}
        if self.overview:
            objects["insert_rail"] = (self.example_insert_rail, i)
            objects["insert_screw"] = (self.example_insert_rail.links_map["screw_head"], i)
            objects["assembly_panel"] = (self.example_panel, i)
            objects.update({"assembly_" + k:(a,i) for k,a in self.example_rail.items()})
        return objects


class LONG_LAYOUT:
    """Expose initial placement through the original dual-arm Long task's single reset."""
    def _refresh_hold_state(self):
        if not self.gpu_sim_enabled:
            return super()._refresh_hold_state()
        if not hasattr(self, "stage"):
            return
        from tasks.nut_bolt.gpu_hold import _publish, require_native_gpu_lock

        for actor, mask, lock_pose in self._hold_bodies():
            for env_id, body in zip(actor._scene_idxs.tolist(), actor._bodies):
                want = bool(mask[env_id])
                if list(body.get_locked_motion_axes()) == [want] * 6:
                    continue
                require_native_gpu_lock()
                if want:
                    # The native predicate captured this CUDA pose at the stage flip.
                    # Publish only this panel's row, exactly once at acquisition.
                    pose = lock_pose[env_id:env_id + 1]
                    state = torch.cat((pose, pose.new_zeros((1, 6))), dim=-1)
                    indices = torch.tensor([env_id], dtype=torch.long, device=self.device)
                    actor.set_state(state, env_idx=indices)
                body.set_locked_motion_axes([want] * 6)
                if want:
                    _publish(self, rigid_indices=[body.gpu_index])
                if list(body.get_locked_motion_axes()) != [want] * 6:
                    raise RuntimeError("Furniture panel six-axis lock readback differs from the request")

    def _load_scene(self, options):
        native_load=super()._load_scene
        if not self.gpu_sim_enabled:
            return native_load(options)
        # The native Long uses a module-local builder directly. Bind a copy of that
        # same function to the CUDA-safe builder for this scene only. Other threads
        # and the original Gym ID retain their own function and module globals.
        fn=native_load.__func__
        builder=fn.__globals__["build_wing_screw_rail"]
        scene_globals={**fn.__globals__,"build_wing_screw_rail":partial(builder,defer_drive_target=True)}
        load=FunctionType(fn.__code__,scene_globals,fn.__name__,fn.__defaults__,fn.__closure__)
        load(self,options)

    def _after_reconfigure(self, options):
        super()._after_reconfigure(options)
        if self.gpu_sim_enabled:
            # Identical to the native InsertRail and FastenScrew CUDA timing.
            self.screw_joint.set_drive_velocity_target(0.)

    def _initialize_episode(self, env_idx, options):
        super()._initialize_episode(env_idx, options)
        if self.gpu_sim_enabled:
            # Release a held panel before the next layout's initial pose is published.
            self._refresh_hold_state()
        if not self.profile_rows:
            return
        rows = [self.profile_rows[i] for i in map(int, env_idx)]
        as_tensor = self.panel.pose.raw_pose.new_tensor
        rack = as_tensor([row["rack"] for row in rows])
        rail = as_tensor([row["rail"] for row in rows])
        slot = as_tensor([row["slot"] for row in rows])
        rack_yaw = torch.deg2rad(rack[:, 2])
        rack_xyz = rack.clone()
        rack_xyz[:, 2] = 0
        self.rack.set_pose(Pose.create_from_pq(p=rack_xyz, q=lay.yaw_to_quat_wxyz(rack_yaw)))
        panel_xyz = rack_xyz.clone()
        panel_xyz[:, 0] += torch.cos(rack_yaw)*slot[:, 0] - torch.sin(rack_yaw)*slot[:, 1]
        panel_xyz[:, 1] += torch.sin(rack_yaw)*slot[:, 0] + torch.cos(rack_yaw)*slot[:, 1]
        panel_xyz[:, 2] = lay.PANEL_IN_SLOT_Z
        quaternion = lay.quat_mul(lay.yaw_to_quat_wxyz(rack_yaw),
                                  lay.axis_to_quat_wxyz(torch.deg2rad(90 + slot[:, 2]), axis=0))
        self.panel.set_pose(Pose.create_from_pq(p=panel_xyz, q=quaternion))
        rail_xyz = rail.clone()
        rail_xyz[:, 2] = furniture_assembly_insert_rail.RAIL_REST_Z
        self.rail.set_pose(Pose.create_from_pq(p=rail_xyz, q=lay.yaw_to_quat_wxyz(torch.deg2rad(rail[:, 2]))))
        self.panel_lock_pose[env_idx] = self.panel.pose.raw_pose[env_idx]
        self.rail_lock_pose[env_idx] = self.rail.pose.raw_pose[env_idx]

    def _forget_native_profile_record(self, i):
        pass

    def _publish_profile_record(self, i, record, info):
        pass

    def profile_objects(self, i):
        return {"rack": (self.rack,i), "panel": (self.panel,i), "rail": (self.rail,i)}
