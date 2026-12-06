"""Shared-table rack, supported panel receiving poses and the two native rail mechanisms."""
from functools import lru_cache
from itertools import product
from numbers import Integral
import math

import numpy as np
import sapien
import torch
from scipy.spatial import ConvexHull
from mani_skill.utils.structs import Pose

from tasks.furniture_assembly import furniture_assembly_fasten_screw, furniture_assembly_insert_rail
from tasks.furniture_assembly import furniture_assembly_lay_flat_panel as lay
from tasks.furniture_assembly.workspace import workspace
from .geometry import UnavailableLayout, clear_table, footprint, rotation

STAGES = {s: f"FurnitureAssembly{s}-Sharpa-v1" for s in ("LayFlatPanel", "InsertRail", "FastenScrew")}
OVERVIEW = "LayFlatPanel"
REQUEST_FIELDS = {'component', 'cell'} | {
    role + suffix for role in ('rack', 'panel', 'rail', 'rail_local', 'assembly', 'insert_rail') for suffix in ("_xy_m", "_uv", "_yaw_deg")
}
RACK = [[-.195,.225],[.035,.670]]
RAIL = [[-.270,-.695],[-.025,-.300]]
CENTER = np.asarray(lay.PLACE_CENTER)
PANEL = np.array(lay.PANEL_HALF[:2])
ZONE = np.asarray(lay.PLACE_REGION_HALF_SIZE)
TABLE = [[-.4245,-1.209],[.7845,1.209]]
RECTANGLE_ANGLE = 7.0  # Native independent insert and fasten panel heading limits.


def workspace_mode(stage):
    return "shared_table" if stage == "LayFlatPanel" else True


def panel_half(mode, yaw):
    angle = RECTANGLE_ANGLE if mode == "rectangular" else yaw
    return ZONE - np.abs(rotation(angle)) @ PANEL


@lru_cache(maxsize=3)
def cells(stage):
    return [(angles, center, half) for angles, centers, half in workspace(stage)[1] for center in centers]


def layout(stage, profile, draw):
    component = draw.request.get("component")
    draw.used.add("component")
    if component is None:
        component = ("native_cell" if profile == "wide" and not draw.request and draw.rng.integers(2)
                     else "table")
    draw.applied["component"] = component
    bounds = {"rack": RACK, "rail": RAIL}
    fixed_angles = {}
    local = None
    if component == "native_cell" and profile == "wide":
        catalog = cells(stage)
        index = draw.request.get("cell")
        draw.sampled |= index is None
        index = int(draw.rng.integers(len(catalog))) if index is None else index
        if isinstance(index, bool) or not isinstance(index, Integral) or not 0 <= index < len(catalog):
            raise UnavailableLayout("Unknown furniture cell")
        draw.used.add("cell")
        draw.applied["cell"] = int(index)
        angles, center, half = catalog[index]
        main = "rack" if stage == "LayFlatPanel" else "panel"
        bounds[main] = np.stack([center[:2]-half[:2], center[:2]+half[:2]])
        fixed_angles[main] = float(angles[0])
        if stage == "InsertRail":
            local = np.stack([center[2:]-half[2:], center[2:]+half[2:]])
            fixed_angles["rail"] = float(angles[1])
    elif component != "table":
        raise UnavailableLayout("Unknown furniture component")
    roles = ["rack"]
    if stage != "LayFlatPanel":
        roles.append("panel")
    if stage != "FastenScrew":
        roles.append("rail")
    poses, outlines = {}, {}
    for role in roles:
        limit = (math.degrees(lay.PANEL_YAW_TOL) if profile == "wide" else RECTANGLE_ANGLE) if role == "panel" else 30.
        lo, hi = (fixed_angles[role],)*2 if role in fixed_angles else (-limit, limit)
        yaw = draw.parameter(role + "_yaw_deg", lo, hi)
        if role == "panel":
            half = panel_half(profile, yaw)
            box = np.stack((CENTER-half, CENTER+half))
            if role in bounds:
                box[0] = np.maximum(box[0], bounds[role][0])
                box[1] = np.minimum(box[1], bounds[role][1])
            xy = draw.xy(role, box)
        elif role == "rail" and local is not None:
            delta = draw.xy("rail_local", local)
            xy = poses["panel"][:2] + rotation(poses["panel"][2]) @ delta
        else:
            xy = draw.xy(role, bounds[role])
        poses[role] = [*xy.tolist(), yaw]
        half = {"rack": lay.RACK_BASE_HALF[:2], "panel": PANEL,
                "rail": furniture_assembly_insert_rail.RAIL_HALF[:2]}[role]
        outlines[role] = footprint(xy, yaw, [-half[0],-half[1],*half])
    if stage == "LayFlatPanel":
        outlines["receiving zone"] = footprint(CENTER, 0, [-ZONE[0],-ZONE[1],*ZONE])
    clear_table(outlines, TABLE)
    return poses


def overview_layout(profile, draw, row):
    limit = RECTANGLE_ANGLE if profile == "rectangular" else math.degrees(lay.PANEL_YAW_TOL)
    yaw = draw.parameter("assembly_yaw_deg", -limit, limit)
    half = panel_half(profile, yaw)
    xy = draw.xy("assembly", [CENTER-half, CENTER+half])
    insert_yaw = draw.parameter("insert_rail_yaw_deg", -30, 30)
    insert_xy = draw.xy("insert_rail", RAIL)
    rail_half = furniture_assembly_insert_rail.RAIL_HALF[:2]
    outlines = {}
    for name, center, heading, size in (
        ("loose wing rail", row["rail"][:2], row["rail"][2], rail_half),
        ("cross-slot rail", insert_xy, insert_yaw, rail_half),
        ("seated panel", xy, yaw, PANEL),
        ("rack", row["rack"][:2], row["rack"][2], lay.RACK_BASE_HALF[:2]),
    ):
        hx, hy = size
        outlines[name] = footprint(center, heading, [-hx, -hy, hx, hy])
    clear_table(outlines, TABLE)
    return {"assembly": [*xy.tolist(), yaw], "insert_rail": [*insert_xy.tolist(), insert_yaw]}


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
    corners = bottom @ mat[:3, :3].T + mat[:3, 3]
    xy = loose_rail_outline(source.rail)
    lo, hi = np.asarray(TABLE)
    if not np.isfinite(mat).all() or not ((xy >= lo - 1e-7) & (xy <= hi + 1e-7)).all():
        raise UnavailableLayout("Loose rail footprint extends beyond the tabletop")
    if mat[2, 2] < native.RAIL_SEAT_UP_COS or abs(corners[:, 2]).max() > native.SEAT_DEPTH_TOL:
        raise UnavailableLayout("Loose rail support requires its base flat on the tabletop")
    heading = math.degrees(math.atan2(mat[1, 0], mat[0, 0]))
    if abs(heading) > 30 + 1e-3:
        raise UnavailableLayout("Loose rail heading is outside the receiving range")
    speeds = [float(v.norm().item()) for v in (source.rail.root_linear_velocity, source.rail.root_angular_velocity)]
    if not (speeds[0] <= native.RAIL_SEAT_LIN_VEL_TOL and speeds[1] <= native.RAIL_SEAT_ANG_VEL_TOL):
        raise UnavailableLayout("Loose rail motion exceeds the receiving rest limits")
    # Test the measured neighbours, including a panel that moved during the action.
    outlines = {"rail": xy}
    for name, actor, size in (("panel", source.panel, PANEL), ("rack", source.rack, lay.RACK_BASE_HALF[:2])):
        frame = actor.pose.to_transformation_matrix()[0].detach().cpu().numpy()
        angle = math.degrees(math.atan2(frame[1, 0], frame[0, 0]))
        outlines[name] = footprint(frame[:2, 3], angle, [-size[0], -size[1], *size])
    try:
        clear_table(outlines, TABLE)
    except UnavailableLayout as exc:
        raise UnavailableLayout(f"Loose rail clearance: {exc}") from exc


def transfer_channels(source, target, candidate):
    # The three assets deliberately use a wing, cross-slot and wing rail. Only
    # common rigid frames can be carried across this mechanical interface.
    state = source.get_state_dict()
    mat = source.panel.pose.to_transformation_matrix()[0].detach().cpu().numpy()
    yaw = math.degrees(math.atan2(mat[1,0],mat[0,0]))
    half = panel_half(source.profile,yaw)
    limit = RECTANGLE_ANGLE if source.profile == "rectangular" else math.degrees(lay.PANEL_YAW_TOL)
    if abs(yaw) > limit + 1e-5 or np.any(np.abs(mat[:2,3]-CENTER) > half + 2e-6):
        raise UnavailableLayout("Measured panel is outside the receiving centre region")
    if source.stage == "LayFlatPanel":
        check_loose_rail(source)
        if not bool(source._task_quantities()["placed_now"].item()):
            raise UnavailableLayout("Measured panel must still be placed at transfer")
    elif not bool(source._task_quantities()["seated_now"].item()):
        raise UnavailableLayout("Measured rail must still be seated in the panel")
    rack = source.rack if source.stage == "LayFlatPanel" else source.profile_rack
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
                for i in env_idx.tolist()]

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
            rows = [self.profile_rows[i]["rack"] for i in env_idx.tolist()]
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
