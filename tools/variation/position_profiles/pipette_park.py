"""Measure the real gun against both native stand bores and its circular tip support."""
import json
import numpy as np
from scipy.spatial.transform import Rotation


def rotation(q):
    return Rotation.from_quat(np.asarray(q)[[1,2,3,0]]).as_matrix()


def measure_park(meta, poses, contacts, frame):
    names=meta["bodies"]
    shapes=meta["collision_shapes"]
    stand=poses[names.index("pipette_stand")]
    inverse=rotation(stand[3:]).T
    rings={}
    support=None
    for s in shapes["pipette_stand"]:
        pos=np.asarray(s["pose"][:3])
        if s["kind"]=="Cylinder":
            axis=rotation(s["pose"][3:])[:,0]
            if abs(axis[2])<.99999:raise ValueError("Expected a horizontal circular tip rest")
            support=(pos,pos[2]+s["half_length"],s["radius"])
            continue
        if s["kind"]!="Box":raise ValueError("Unsupported stand primitive")
        half=np.asarray(s["half_size"])
        if not (.01<np.linalg.norm(pos[:2])<.03 and half[0]<.01 and half[1]<.01):
            continue
        normal=pos[:2]/np.linalg.norm(pos[:2])
        inward=pos[:2]@normal-np.abs(rotation(s["pose"][3:]).T@np.r_[normal,0])@half
        rings.setdefault((float(pos[2]-half[2]),float(pos[2]+half[2])),[]).append((normal,inward))
    if support is None or len(rings)!=2 or any(len(v)!=20 for v in rings.values()):
        raise ValueError("Expected one original tip support and two 20-segment guide bores")
    cylinders=[]
    for name in ("pipette/base","pipette/tip","pipette/plunger"):
        pose=poses[names.index(name)]
        body_R=inverse@rotation(pose[3:])
        body_p=inverse@(pose[:3]-stand[:3])
        for i,s in enumerate(shapes[name]):
            if s["kind"]!="Cylinder":raise ValueError("Unmeasured gun primitive")
            centre=body_p+body_R@np.asarray(s["pose"][:3])
            axis=body_R@rotation(s["pose"][3:])[:,0]
            radius=s["radius"];half=s["half_length"]
            height=abs(axis[2])*half+radius*np.sqrt(max(0.,1-axis[2]**2))
            cylinders.append((name,i,centre,axis,radius,half,centre[2]-height,centre[2]+height))
    bores=[]
    for (low,high),planes in sorted(rings.items()):
        minimum=np.inf
        centre_margin=np.inf
        for name,i,c,u,r,half,zlo,zhi in cylinders:
            a,b=max(low,zlo),min(high,zhi)
            if a>b:continue
            if abs(u[2])<1e-8:
                minimum=-np.inf
                continue
            slope=u[:2]/u[2]
            for n,k in planes:
                radial=r*np.sqrt(1+(n@slope)**2)
                # An infinite-cylinder cross section contains the finite cylinder's clipped end face.
                projected=max(n@(c[:2]+(height-c[2])*slope) for height in (a,b))
                centre_margin=min(centre_margin,k-projected)
                minimum=min(minimum,k-projected-radial)
        bores.append(dict(slab_z_mm=[low*1000,high*1000],intersects_gun=np.isfinite(minimum).item(),
                          axis_margin_mm=float(centre_margin*1000) if np.isfinite(centre_margin) else None,
                          signed_containment_lower_bound_mm=float(minimum*1000) if np.isfinite(minimum) else None))
    name,i,centre,axis,radius,half,low,high=next(c for c in cylinders if c[0]=="pipette/tip")
    end=centre-np.sign(axis[2])*half*axis
    centre_rest,rest_top,rest_radius=support
    circular_margin=rest_radius-(np.linalg.norm(end[:2]-centre_rest[:2])+radius)
    tip_ids=[i for i,pair in enumerate(meta["contact_pairs"]) if set(pair)=={"pipette/tip","pipette_stand"}]
    native=contacts[(contacts[:,0]==frame)&np.isin(contacts[:,1],tip_ids),2]
    return dict(bores=bores,tip_support_lower_margin_mm=float(1000*circular_margin),
                tip_surface_minus_rest_z_mm=float(1000*(low-rest_top)),
                positive_tip_stand_impulse_Ns=float(native.max()) if len(native) else 0.)


def at_end(trace):
    with np.load(trace,allow_pickle=False) as archive:
        poses=archive["poses"]
        return measure_park(json.loads(archive["metadata"].item()),poses[-1],archive["contacts"],len(poses)-1)


def native_support_candidate(reading, contact_offset_m):
    """Admission for a physical handoff. Signed substep geometry is adjudicated independently."""
    return bool(reading["positive_tip_stand_impulse_Ns"]>0 and reading["tip_support_lower_margin_mm"]>=0
                and abs(reading["tip_surface_minus_rest_z_mm"])<=1000*contact_offset_m
                and all(v["intersects_gun"] and v["axis_margin_mm"] is not None and v["axis_margin_mm"]>=0
                        for v in reading["bores"]))


def live(base,row=0):
    from .pipette_trace import primitive
    objs={"pipette_stand":base.pipette_stand,**{"pipette/"+link.name:link for link in base.pipette.links}}
    shapes={k:[primitive(s) for s in v._bodies[row].get_collision_shapes()] for k,v in objs.items()}
    meta=dict(bodies=list(objs),collision_shapes=shapes,contact_pairs=[["pipette/tip","pipette_stand"]])
    poses=np.asarray([obj.pose.raw_pose[row].detach().cpu().numpy() for obj in objs.values()])
    impulses=base.scene.get_pairwise_contact_impulses(objs["pipette/tip"],base.pipette_stand)
    value=float(impulses[row].norm().item())
    return measure_park(meta,poses,np.asarray([[0.,0.,value]]),0)
