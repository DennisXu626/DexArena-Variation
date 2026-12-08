"""Rebuild Office centre regions from native collision shapes, key locations and the lid sweep."""
from pathlib import Path
import json
import numpy as np
import torch

from tasks.office_desk.office_desk_long import LAPTOP_X, KEYBOARD_X, MOUSE_X, MOUSE_Y
from .position_grid import body_vertices, prepare, turn, unique_hull

FAMILY="office"
DATA=Path(__file__).with_suffix(".npz")
SCENES={"OpenLaptop":["right"],"TypeKeys":["left"],"ClickMouse":["right"],"Long":["left","right"]}
POSE=dict(laptop_xy_m=[-.05,-.18],keyboard_xy_m=[-.145,.42],mouse_xy_m=[-.2,-.65],
          laptop_yaw_deg=0.,keyboard_yaw_deg=0.,mouse_yaw_deg=0.)
CALIBRATION={stage:POSE for stage in SCENES}
NOMINAL = {"laptop": [LAPTOP_X, 0., 0.], "keyboard": [KEYBOARD_X, 0., 0.], "mouse": [MOUSE_X, MOUSE_Y, 0.]}
NEIGHBOURS = {role: {other: pose for other, pose in NOMINAL.items() if other != role} for role in NOMINAL}
FRAMES=Path(__file__).resolve().parents[3]/"docs/variation/evidence/office_workspace/frames"


def calibration_scene(stage):
    """Measure the native asset and camera at a known pose before solving any bounds."""
    from mani_skill.utils.registration import REGISTERED_ENVS
    from . import office

    native = REGISTERED_ENVS[office.LONG if stage == "Long" else office.STAGES[stage]]
    mixin = office.ApplyLong if stage == "Long" else office.ApplyLayout
    poses = {role: [*POSE[role + "_xy_m"], POSE[role + "_yaw_deg"]] for role in NOMINAL}
    attributes = {"profile_rows": {0: poses}}
    kwargs = {**native.default_kwargs, "obs_mode": "state", "control_mode": "pd_joint_pos",
              "sim_backend": "physx_cpu", "render_backend": "none", "reconfiguration_freq": 0}
    if stage != "Long":
        attributes["stage"] = stage
        kwargs["position_workspace"] = True
    scene = type("OfficeCalibration" + stage, (mixin, native.cls), attributes)
    return scene(**kwargs)


def measured(base):
    rows={}
    for role,stage,side,span in (("laptop","OpenLaptop","right",.025),("keyboard","TypeKeys","left",.011),
                                 ("mouse","ClickMouse","right",.018)):
        actor=getattr(base,role)
        root=actor.pose.p[0].cpu().numpy()
        geom=body_vertices(actor)
        skin=0.
        data=json.loads((FRAMES/(stage+".json")).read_bytes())
        offset=np.r_[np.asarray(data["origin"])[:2],0.]
        reach=np.array(list(data["controls"]["targets_xyz_m"].values()))-offset
        if role=="laptop":
            hinge=actor.get_active_joints()[int(base.laptop_cfg["hinge_joint_index"])]
            original=actor.qpos.clone()
            saved=float(original[0,0])
            lo,hi=actor.get_qlimits()[0,0,:].cpu().tolist()
            angles=np.linspace(lo,hi,int(np.ceil(abs(hi-lo)/np.deg2rad(3)))+1)
            radius=max(np.linalg.norm(v-hinge.global_pose.p[0].cpu().numpy(),axis=1).max() for v in geom)
            for angle in angles:
                actor.set_qpos(torch.full_like(original,float(angle)))
                geom.extend(body_vertices(actor))
            actor.set_qpos(torch.full_like(original,saved))
            skin=float(radius*(1-np.cos(np.max(np.diff(angles))/2)))+1e-7
            reach=np.array(data["controls"]["lid"]["edge_sweep_xyz_m"])-offset
        # Both native entries use the same zero-offset device orientations,
        # including the inverted mouse. Keep the tabletop heights in world Z.
        vertices=unique_hull(geom)-np.r_[root[:2],0.]
        visible=[(p,span) for p in reach]
        rows[role]=dict(vertices=vertices,skin=skin,tasks=[(stage,side),("Long",side)],angles=np.linspace(-30,30,25),
                        conditions={"all":dict(reach=reach,visible=visible)},gap=.001)
    return rows


if __name__=="__main__":
    from argparse import ArgumentParser
    import sys
    p=ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,default=Path("docs/variation/position_profiles/office/screen"))
    p.add_argument("--mask", type=Path, default=DATA, help="Destination for the public whole-cell mask.")
    a = p.parse_args()
    prepare(sys.modules[__name__], a.output / "geometry.json", a.mask, a.output / "coarse.png")
