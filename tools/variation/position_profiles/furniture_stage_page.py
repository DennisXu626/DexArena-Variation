"""Render the two XY sweep diagrams and verify archived zero-control main-camera stills."""
from hashlib import sha256
from math import hypot
import json

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.patches import Rectangle,Polygon,FancyBboxPatch
import numpy as np
from PIL import Image

from .furniture_candidate import ROOT, COARSE, current, operator_rectangles
from .furniture_reserved_zone import extreme


def read(path):
    return json.loads(path.read_bytes())


def outline(box,half):
    """Translate the full ±30° sweep of the supporting rectangle over all centres."""
    x,y,X,Y=box
    vertical,offset=extreme(half)
    if X-x<2*offset or Y-y<2*vertical:
        raise ValueError("The extreme supporting arcs do not meet")
    t=np.linspace(0,vertical,400)
    z=np.sqrt(hypot(*half)**2-t*t)
    return np.column_stack((np.r_[X+z,x-z[::-1],x-z,X+z[::-1]],
                            np.r_[Y+t,Y+t[::-1],y-t,y-t[::-1]]))


def stills():
    records=read(ROOT/"stage/physx_cpu.json")
    if records["stage"]!=operator_rectangles() or records["coarse"]!=current()["original"]:
        raise ValueError("Outdated reset evidence")
    shots=records["resets"]["Long"]["shots"]
    if len(shots)!=4:
        raise ValueError("Four existing main-camera frames required")
    results={}
    for name,record in shots.items():
        folder=ROOT/"receipts/framing"/name
        original=read(folder/"trial.json")
        frame=read(folder/"step-0000.json")
        png=folder/"step-0000.png"
        with Image.open(png) as image:
            if image.size!=(1024,1024):
                raise ValueError("Unexpected original resolution")
            image.verify()
        digest=sha256(png.read_bytes()).hexdigest()
        if (frame["kind"]!="still" or frame["step"]!=0 or frame["sha256"]!=digest
                or frame["calibration"]["expected"]["vertical_fov_deg"]!=90
                or original["samples"]["0"]["sha256"]!=digest
                or record["request"]!=original["applied"]["request"]
                or any(not np.allclose(record["poses_xyz_wxyz"][k],v,rtol=0,atol=1e-6)
                       for k,v in original["applied"]["poses_xyz_wxyz"].items())):
            raise ValueError("Frame, camera or measured configuration mismatch")
        results[name]=dict(sha256=digest,scene=record["request"],seed=record["seed"],
                           backend=frame["backend"],frame=png.relative_to(ROOT).as_posix())
    return results


def chart(name,boxes):
    cert=read(COARSE)
    original=current()["original"]
    fig,ax=plt.subplots(figsize=(6.15,7.4),layout="constrained")
    fig.set_facecolor("#f7faf9")
    ax.set_facecolor("#ffffff")
    ax.set(xlim=(-465,730),ylim=(-955,985),aspect="equal",xlabel="World X (mm)",ylabel="World Y (mm)")
    ax.set_xticks([-400,-200,0,200,400,600])
    ax.set_yticks(np.arange(-900,901,150))
    ax.grid(alpha=.18)
    for spine in ax.spines.values():
        spine.set_color("#c5d2d4")
    ax.tick_params(colors="#3e5d66",labelsize=8)
    ax.axvline(-424.5,color="#85999e",lw=.9,ls=":")
    x,y,X,Y=cert["zone_xyxy_mm"]
    g=cert["required_gap_mm"]
    ax.add_patch(Rectangle((x,y),X-x,Y-y,fc="#efe6ff",ec="#8566af",lw=1.2))
    ax.add_patch(FancyBboxPatch((x-g,y-g),X-x+2*g,Y-y+2*g,boxstyle=f"round,pad=0,rounding_size={g}",
                 fill=False,ec="#78549c",lw=1.2,ls=":"))
    ax.text(-130,-60,"Panel zone",color="#5b3479",ha="center",va="center",fontsize=9,weight="bold")
    for role,material,c in (("rack","loaded-rack","#137267"),("rail","wing-rail","#215ba2")):
        box=boxes[role]
        x,y,X,Y=box
        path=outline(box,cert["materials"][material]["half_mm"])
        ax.add_patch(Polygon(path,fc=c+"18",ec=c,lw=1.3,ls="--"))
        if name=="operator":
            a,b,A,B=original[role]
            ax.add_patch(Rectangle((a,b),A-a,B-b,fill=False,ec="#cf672e",lw=1.4,ls=":"))
        ax.add_patch(Rectangle((x,y),X-x,Y-y,fc=c+"18",ec=c,lw=1.5))
        ax.text((x+X)/2,(y+Y)/2,role.capitalize()+"\ncentres",fontsize=9,color=c,
                weight="bold",ha="center",va="center")
        gap=cert["materials"][material]["nearest"]["distance_mm"]
        ax.text(405,(y+Y)/2,f"{X-x} × {Y-y} mm\n{gap:.3f} mm\nto zone",fontsize=8,color=c,va="center")
    ax.text(170,-60,"20 mm offset",color="#78549c",fontsize=8,va="center")
    fig.savefig(ROOT/"stage"/(name+".png"),dpi=176)
    plt.close(fig)


if __name__=="__main__":
    evidence=stills()
    (ROOT/"stage/stills.json").write_bytes((json.dumps(evidence,indent=2)+"\n").encode())
    chart("coarse",current()["original"])
    chart("operator",operator_rectangles())
