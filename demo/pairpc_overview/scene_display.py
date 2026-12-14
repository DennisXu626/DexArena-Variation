"""World-space placement guides and entity picking for the single-environment meeting view."""
import numpy as np
from PIL import Image, ImageDraw

# RGB matches the legend in the meeting page.
COLORS = {
    "cabinet": (57, 144, 246), "shelf": (209, 132, 255),
    "capped": (48, 200, 108), "open_bottle": (29, 215, 225),
    "cap": (255, 173, 75), "bowl": (244, 111, 148),
}


def meeting_task(demo, gym):
    """Capture the exact open-door geometry used by the original shelf sampler."""
    original = gym.spec(demo.register())
    task_id = "CabinetPouringOverview-Meeting-v1"
    if task_id not in gym.registry:
        class MeetingOverview(demo.CabinetPouringOverview):
            def _shelf_geometry(self, cabinet_pose):
                shelf, obstacles = super()._shelf_geometry(cabinet_pose)
                self.display_shelf = (shelf.copy(), obstacles.copy())
                return shelf, obstacles
        gym.register(task_id, entry_point=MeetingOverview, kwargs=dict(original.kwargs),
                     disable_env_checker=original.disable_env_checker)
    return task_id


def shelf_guide(env, demo):
    """Return points on the live shelf after the same four screens as the original sampler."""
    shelf, obstacles = env.display_shelf
    pose = env.cabinet.pose.sp
    transform = pose.to_transformation_matrix().astype(float)
    base = env.agent.robot.pose.sp.to_transformation_matrix().astype(float)
    arm = demo.collision_boxes(env.agent.robot.get_links())
    closed = demo.link_piece_bounds(env._cabinets[0].links_map["link_0"], relative_to=pose)
    base_from_cabinet = np.linalg.solve(base, transform)
    low, high = shelf[0] + env._source_bottom_support_radius + .0001, shelf[1] - env._source_bottom_support_radius - .0001
    mouth = shelf[0, 0] - .065
    origin_z = env.shelf_ceiling_z - pose.p[2] - env.source_z_lo + .001
    accepted = []
    # A fixed grid visualizes feasible placements without consuming the scene's RNG.
    xs, ys = (np.linspace(a, b, max(2, int(np.ceil((b-a)/.025))+1)) for a,b in zip(low, high))
    for x in xs:
        for y in ys:
            origin = np.array([x, y, origin_z])
            world = transform[:3,:3] @ origin + transform[:3,3]
            sweep = env.bottle_box + origin
            sweep[0,0] = mouth + env.bottle_box[0,0]
            sweep[1,2] += .015
            if (demo.separated(env.bottle_box[None] + world, arm)
                    and demo.separated(env.bottle_box[None] + origin, closed)
                    and demo.separated(sweep[None], obstacles)
                    and env.arm_reach.path(base_from_cabinet, obstacles, origin + [0.,0.,.01], mouth)):
                accepted.append(world[:2])
    placed = env.source.pose.p[0,:2].cpu().numpy()
    return np.vstack([*accepted, placed]), len(xs)*len(ys)


def selectable(env):
    import sapien.render as sr
    cab = env._cabinets[0].links_map
    groups = {
        "柜门": [cab["link_0"]], "柜身": [v for k,v in cab.items() if k != "link_0"],
        "层板瓶": [env.source], "层板瓶盖": [env.cap],
        "桌面带盖瓶": [env.source_fixed], "桌面瓶上的盖": [env.cap_fixed],
        "开口瓶": [env.source_open], "独立瓶盖": [env.cap_twin], "碗": [env.target],
        "机械臂": env.agent.robot.get_links(), "工作台": [env.table_scene.table],
    }
    for label, beads in zip(("层板瓶内液滴","带盖瓶内液滴","开口瓶内液滴"), (env.particles, *env.table_fills)):
        groups[label] = beads
    objects, lookup = {}, {}
    for name,bodies in groups.items():
        parts = []
        for body in bodies:
            obj = body._objs[0]
            entity = getattr(obj, "entity", obj)
            rb = entity.find_component_by_type(sr.RenderBodyComponent)
            if rb is not None:
                entity_id = int(entity.per_scene_id)
                lookup[entity_id] = name
                parts.append((entity_id, rb))
        objects[name] = parts
    return objects, lookup


def capture(env, camera, stride=1):
    env.scene.update_render(update_sensors=False, update_human_render_cameras=True)
    camera.capture()
    obs = camera.get_obs(rgb=True, segmentation=True, depth=True, position=False)
    def array(key):
        return obs[key][0, ::stride, ::stride].detach().contiguous().cpu().numpy().copy()
    return array("rgb")[...,:3], array("segmentation")[...,0], array("depth")[...,0]


def cutaway(env, camera, front, parts, stride=1):
    """Reveal the actual scene behind precisely the selected foreground pixels."""
    rgb, ids, depth = front
    mask = np.isin(ids,[i for i,_ in parts])
    if not mask.any():
        return rgb, depth, {}
    saved = [(rb, rb.visibility) for _,rb in parts]
    try:
        for rb,_ in saved:
            rb.visibility = 0.
        behind, behind_ids, back_depth = capture(env,camera,stride)
    finally:
        for rb,value in saved:
            rb.visibility = value
    rgb[mask] = np.rint(rgb[mask]*.28 + behind[mask]*.72).astype(np.uint8)
    depth[mask] = back_depth[mask]
    values, counts = np.unique(behind_ids[mask],return_counts=True)
    return rgb, depth, dict(zip(values.tolist(), counts.tolist()))


def rings(env, demo):
    radius = env.place_radius - env._source_bottom_support_radius
    return {"capped": (env.place_center_xy, radius), "open_bottle": (env.place_center_xy, radius),
            "cap": (env.cap_place_center_xy,env.cap_place_radius),
            "bowl": (env.target_center_xy,env.bowl_center_radius)}


def paint_ranges(rgb, depth_mm, camera, env, demo, shelf, stride=1):
    """Project guides onto their support plane; foreground geometry occludes the guides."""
    params = camera.get_params()
    K = params["intrinsic_cv"][0].cpu().numpy().copy()
    K[:2] /= stride
    extr = params["extrinsic_cv"][0].cpu().numpy()
    rot, trans = extr[:3,:3], extr[:3,3]
    normal = rot[:,2]
    height, width = depth_mm.shape
    counts = {}
    def layer_for(name, xy, z, style):
        pts = np.column_stack([xy, np.full(len(xy),z)])
        cam = pts @ rot.T + trans
        if np.any(cam[:,2]<=.01):
            counts[name]=0
            return
        projected = cam @ K.T
        uv = [tuple(p) for p in np.rint(projected[:,:2]/projected[:,2:]).astype(int).tolist()]
        layer=Image.new("L",(width,height))
        draw=ImageDraw.Draw(layer)
        if style=="points":
            for x,y in uv:draw.ellipse((x-2,y-2,x+2,y+2),fill=220)
        elif style in ("even","odd"):
            # Both tabletop bottles have the same center domain. Interleave exact-radius arc segments.
            for start in range(0 if style=="even" else 6,120,12):
                draw.line(uv[start:start+7],fill=235,width=3)
        else:
            draw.polygon(uv,fill=45)
            draw.line(uv+[uv[0]],fill=226,width=2)
        alpha=np.asarray(layer)
        ys,xs=np.nonzero(alpha)
        rays=np.stack([(xs-K[0,2])/K[0,0],(ys-K[1,2])/K[1,1],np.ones(len(xs))],axis=1)
        denom=rays@normal
        denom[np.abs(denom)<1e-8]=np.nan
        distance=(z+normal@trans)/denom
        real_depth=depth_mm[ys,xs]*.001
        visible=(distance>0)&((real_depth<=0)|(real_depth+.006>=distance))
        ys,xs=ys[visible],xs[visible]
        a=alpha[ys,xs,None].astype(float)/255.
        rgb[ys,xs]=np.rint(rgb[ys,xs]*(1-a)+np.asarray(COLORS[name])*a).astype(np.uint8)
        counts[name]=len(xs)
    layer_for("cabinet",demo.ROOT_POLYGON_M,.002,"polygon")
    angles=np.linspace(0,2*np.pi,121)
    unit=np.stack([np.cos(angles),np.sin(angles)],axis=1)
    for key,(center,radius) in rings(env,demo).items():
        style={"capped":"even","open_bottle":"odd"}.get(key,"polygon")
        layer_for(key,np.asarray(center)+radius*unit,.002,style)
    layer_for("shelf",shelf,float(env.shelf_ceiling_z)+.002,"points")
    return counts
