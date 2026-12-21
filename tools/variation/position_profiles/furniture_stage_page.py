"""Render the final XY ranges and verify the historical preview and camera stills."""
from argparse import ArgumentParser
from hashlib import sha256
from math import hypot
import json

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.patches import Rectangle,Polygon,FancyBboxPatch
import numpy as np
from PIL import Image

from .furniture_candidate import ROOT, COARSE, current, operator_rectangles, preview_rectangles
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
    if records["stage"]!=preview_rectangles() or records["coarse"]!=current()["original"]:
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


def final_svg(*, coarse=False):
    """Robot view in world mm, matching the Office Desk axes and scale."""
    cert = read(COARSE)
    boxes = cert["best"] if coarse else operator_rectangles()

    def screen(x, y):
        return 605-.49*y, 298-.49*x

    def line(points):
        return " ".join("%.2f,%.2f" % screen(*point) for point in points)

    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1210 549" font-family="sans-serif" font-size="19">',
           '<title>家具中心矩形、全偏航扫掠包络、远角姿态的伸距上限与铺板区，世界坐标毫米</title>',
           '<rect width="1210" height="549" rx="14" fill="#f7f9fb"/>']
    for y in range(-1000, 1001, 200):
        u = screen(0, y)[0]
        svg.append(f'<path d="M{u} 25V509" stroke="#dbe3e9"/><text x="{u}" y="535" text-anchor="middle" fill="#526476">{y}</text>')
    for x in range(-400, 501, 100):
        v = screen(x, 0)[1]
        svg.append(f'<path d="M70 {v}H1160" stroke="#dbe3e9"/><text x="57" y="{v+6}" text-anchor="end" fill="#526476">{x}</text>')
    svg.append('<text x="20" y="29">+X</text><text x="25" y="535">+Y</text>')
    for role, material, label, ink in (("rack", "loaded-rack", "板架", "#10685c"),
                                       ("rail", "wing-rail", "散轨", "#564495")):
        x, y, X, Y = boxes[role]
        hull = outline(boxes[role], cert["materials"][material]["half_mm"])
        hull = np.vstack([arc[np.linspace(0, len(arc)-1, 64, dtype=int)] for arc in np.split(hull, 4)])
        # Project the certified reach sphere onto the centre plane at the far-corner grip pose.
        grip = cert["grips"][role]
        dx, dy, dz = np.asarray(grip["target_world_mm"]) - np.r_[grip["corner_mm"], 0] - grip["root_mm"]
        ys = np.linspace(hull[:,1].min(), hull[:,1].max(), 160)
        xs = np.sqrt(grip["radius_mm"]**2 - dz**2 - (ys+dy)**2) - dx
        reach = np.column_stack((xs, ys))
        a, b = screen(X, Y)
        w, h = .49*(Y-y), .49*(X-x)
        svg += [f'<polygon points="{line(hull)}" fill="{ink}" fill-opacity=".07" stroke="{ink}" stroke-width="2"/>',
                f'<polyline points="{line(reach)}" fill="none" stroke="{ink}" stroke-width="3" stroke-dasharray="8 6"/>',
                f'<rect x="{a:.2f}" y="{b:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{ink}" rx="1"/>',
                f'<text x="{a+w/2:.2f}" y="{b+h/2+8:.2f}" font-size="23" fill="white" text-anchor="middle">{label}</text>']
    x, y, X, Y = cert["zone_xyxy_mm"]
    a, b = screen(X, Y)
    w, h, gap = .49*(Y-y), .49*(X-x), .49*cert["required_gap_mm"]
    svg += [f'<rect x="{a:.2f}" y="{b:.2f}" width="{w:.2f}" height="{h:.2f}" fill="#f6e8d8" stroke="#995010" stroke-width="2"/>',
            f'<rect x="{a-gap:.2f}" y="{b-gap:.2f}" width="{w+2*gap:.2f}" height="{h+2*gap:.2f}" rx="{gap}" fill="none" stroke="#995010" stroke-width="2" stroke-dasharray="2 4"/>',
            f'<text x="{a+w/2:.2f}" y="{b+h/2+8:.2f}" font-size="23" fill="#80410a" text-anchor="middle">铺板区</text>']
    return "\n".join([*svg, "</svg>\n"])


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--historical", action="store_true", help="Regenerate the archived preview charts and stills index")
    if parser.parse_args().historical:
        evidence=stills()
        (ROOT/"stage/stills.json").write_bytes((json.dumps(evidence,indent=2)+"\n").encode())
        chart("coarse",current()["original"])
        chart("operator",preview_rectangles())
    else:
        (ROOT.parent/"final/rectangles.svg").write_bytes(final_svg().encode())
        (ROOT.parent/"final/coarse.svg").write_bytes(final_svg(coarse=True).encode())
