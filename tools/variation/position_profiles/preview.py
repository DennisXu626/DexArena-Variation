"""Visual-only duplicates for displaying multiple moments of one assembly on the same table."""
import sapien
from mani_skill.utils.structs import Pose


def visual_copy(env, original, name):
    builder = env.scene.create_actor_builder()
    builder.initial_pose = sapien.Pose([0, 0, -1])
    actor = builder.build_kinematic(name=name)
    for dest, raw in zip(actor._objs, original._objs, strict=True):
        src = raw.entity if hasattr(raw, "entity") else raw
        body = src.find_component_by_type(sapien.render.RenderBodyComponent)
        if body is not None:
            dest.add_component(body.clone())
        elif env.scene.can_render():
            raise ValueError(f"Missing visible geometry for {name}")
    return actor


def upright(xy, z, yaw):
    import math
    angle = math.radians(yaw) / 2
    return Pose.create_from_pq(p=[*xy,z], q=[math.cos(angle),0,0,math.sin(angle)])
