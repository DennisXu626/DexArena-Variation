"""Build the offline stage page from checked runtime bounds, collision geometry and native reset frames."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

import numpy as np
from scipy.optimize import brentq
from shapely.geometry import MultiPoint
from .position_profiles.pipette_candidate import current, BOUNDS, HISTORY
from .position_profiles.pipette_screen import (
    Geometry, GRIP_AXIS_RADIUS, GRIP_HEIGHT, ROLES, SOURCE, limits_for_rack,
)
from .rectangular_audit import GAP_MM, SUPPORT_MM

DOC = SOURCE.parents[3]
OUTPUT = DOC / "evidence/pipette_workspace/boundary-review"
STAGE = OUTPUT / "stage"
SCOPE = SOURCE.parent / "global-coarse/edge-coverage/reset-safe"
LINK = "../../../position_profiles/pipette/"
COLORS = {"stand":"#af492c", "cup":"#087363", "rack":"#355caa"}
NAMES = {"stand":"Stand", "cup":"Sample cup", "rack":"Tube rack"}


def read(path):
    return json.loads(path.read_bytes())


def charts(bounds, geometry):
    import matplotlib as mpl
    mpl.use("Agg")
    from matplotlib import pyplot as plt
    from matplotlib.patches import Rectangle
    from matplotlib.colors import to_rgb
    from matplotlib.lines import Line2D

    cells = np.load(SCOPE / "cells.npz", allow_pickle=False)
    x, y = cells["x_5"], cells["y_5"]
    xmin, ymin, xmax, ymax = geometry.table.bounds
    for coarse in (True, False):
        fig, ax = plt.subplots(figsize=(10.4, 6.45), dpi=175)
        fig.subplots_adjust(left=.088, right=.984, bottom=.128, top=.88)
        ax.set_aspect("equal")
        ax.set(xlim=(1280,-1280), ylim=(-475,835), xlabel="World Y (mm)", ylabel="World X (mm)")
        ax.set_xticks(np.arange(-1200,1201,300))
        ax.set_yticks(np.arange(-400,801,200))
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, labelsize=9, colors="#44525d")
        ax.grid(color="#81929a", alpha=.2, linewidth=.6)
        ax.add_patch(Rectangle((ymin,xmin),ymax-ymin,xmax-xmin, facecolor="#eff1f2" if coarse else "#fbfbfa",
                               edgecolor="#647481",linewidth=1.2,zorder=-3))
        if coarse:
            allowed = np.stack([cells[k + "_5"] == 1 for k in ROLES], axis=2)
            color = np.array([to_rgb(COLORS[k]) for k in ROLES])
            shade = (allowed @ color) / np.maximum(1, allowed.sum(axis=2)[:,:,None])
            ax.imshow(np.dstack([shade,allowed.any(axis=2)*.19]),extent=(y[0],y[-1],x[0],x[-1]),
                      origin="lower",interpolation="nearest",zorder=-1)
        for role in ROLES:
            color = COLORS[role]
            rect = tuple(bounds["rect_mm"][role])
            a,b,c,d = rect
            border = geometry.station(role,rect)[0]
            xx, yy = border.exterior.xy
            ax.plot(yy,xx,color=color,linewidth=1.5,linestyle=(0,(4,2)))
            if role != "cup":
                offsets = np.concatenate(geometry.parts["collision_hulls"][role][1:])[:,:2]
                shell = MultiPoint(np.concatenate([offsets+[i,j] for i,j in product((a,c),(b,d))])).convex_hull
                xx, yy = shell.exterior.xy
                ax.plot(yy,xx,color=color,linewidth=1,linestyle=":")
            ax.add_patch(Rectangle((b,a),d-b,c-a,color=color,alpha=.16))
            ax.add_patch(Rectangle((b,a),d-b,c-a,edgecolor=color,facecolor="none",linewidth=1.8))
            anchor = bounds["review_anchor_mm"][role]
            ax.scatter(anchor[1],anchor[0],s=26,c=color,edgecolor="white",zorder=6)
            ax.annotate(NAMES[role],xy=((b+d)/2,c),xytext=((b+d)/2,100),ha="center",
                        fontsize=10,fontweight="bold",color=color,arrowprops=dict(arrowstyle="-",color=color,lw=.9))
        title = "Coarse screen" if coarse else "Stage rectangles"
        ax.set_title(title + "    /    world XY",loc="left",fontweight="bold",fontsize=15,color="#1b353e",pad=13)
        legend = [Line2D([],[],lw=2,color="#253f4a",label="Centre rectangle"),
                  Line2D([],[],lw=1.6,ls="--",color="#253f4a",label="Swept assembly"),
                  Line2D([],[],lw=1.4,ls=":",color="#253f4a",label="Pipette or tube"),
                  Line2D([],[],marker="o",ms=5,ls="none",color="#253f4a",label="Anchor")]
        ax.legend(handles=legend,loc="upper center",frameon=False,ncol=2,fontsize=9,bbox_to_anchor=(.5,.96))
        note = ("Shading shows individually valid 5 mm cells. Grey includes exclusions and unresolved cells."
                if coarse else "The joint coarse edges are retained. No approved fine insets.")
        ax.text(0,455,note,ha="center",fontsize=8.6,color="#52646b")
        fig.savefig(STAGE / ("coarse.png" if coarse else "rectangles.png"), facecolor="white")
        plt.close(fig)


def reach_x(role, y, roots):
    """Project the same 900 mm reach limit used in Geometry.station onto world X."""
    if role == "rack":
        root = roots["left"]
        return brentq(lambda x: limits_for_rack((x, y), root) - 900, root[0], root[0]+900)

    def limit(root, z, extra):
        radius = np.sqrt(900**2 - (z-root[2])**2) - extra
        return root[0] + np.sqrt(radius**2 - (y-root[1])**2)

    if role == "cup":
        return limit(roots["right"], 30, 0)
    # Both arms must reach the shared stand.
    return min(limit(roots[side], GRIP_HEIGHT, GRIP_AXIS_RADIUS) for side in ("left", "right"))


def final_svg(spec, geometry):
    """World XY in the same first-person view and scale as Office Desk."""
    def screen(x, y):
        return 605-.49*y, 298-.49*x

    def line(points):
        return " ".join("%.2f,%.2f" % screen(*point) for point in points)

    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1210 549" font-family="sans-serif" font-size="19">',
           '<title>移液器支架、样品杯和试管架的根位置矩形、碰撞体扫掠包络与粗筛伸距上限，世界坐标毫米</title>',
           '<rect width="1210" height="549" rx="14" fill="#f7f9fb"/>']
    for y in range(-1000, 1001, 200):
        u = screen(0, y)[0]
        svg.append(f'<path d="M{u} 25V509" stroke="#dbe3e9"/><text x="{u}" y="535" text-anchor="middle" fill="#526476">{y}</text>')
    for x in range(-400, 501, 100):
        v = screen(x, 0)[1]
        svg.append(f'<path d="M70 {v}H1160" stroke="#dbe3e9"/><text x="57" y="{v+6}" text-anchor="end" fill="#526476">{x}</text>')
    svg.append('<text x="20" y="29">+X</text><text x="25" y="535">+Y</text>')
    for role, label, ink in (("rack", "试管架", "#10685c"), ("stand", "枪架", "#995010"),
                             ("cup", "样品杯", "#564495")):
        x, y, X, Y = spec["rect_mm"][role]
        envelope = geometry.station(role, (x, y, X, Y))[0]
        hull = np.asarray(envelope.exterior.coords)[:-1]
        ys = np.linspace(hull[:, 1].min(), hull[:, 1].max(), 160)
        reach = [(reach_x(role, v, geometry.roots), v) for v in ys]
        a, b = screen(X, Y)
        w, h = .49*(Y-y), .49*(X-x)
        svg += [f'<polygon points="{line(hull)}" fill="{ink}" fill-opacity=".07" stroke="{ink}" stroke-width="2"/>',
                f'<polyline points="{line(reach)}" fill="none" stroke="{ink}" stroke-width="3" stroke-dasharray="8 6"/>',
                f'<rect x="{a:.2f}" y="{b:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{ink}" rx="1"/>',
                f'<text x="{a+w/2:.2f}" y="{b+h/2+8:.2f}" font-size="23" fill="white" text-anchor="middle">{label}</text>']
    return "\n".join([*svg, "</svg>\n"])


def build():
    spec = current()
    certificate = read(SCOPE / "certificate.json")
    proof = read(SCOPE / "proof/review.json")
    if (spec["rect_mm"] != certificate["rect_mm"] or certificate["gap_mm6"] != 0
            or read(HISTORY)["records"] or any(read(HISTORY)["counts"].values())
            or any(sha256((SCOPE / filename).read_bytes()).hexdigest() != proof[key]
                   for filename,key in [("certificate.json","certificate_sha256"),("cells.npz","cells_sha256")])):
        raise ValueError("This stage display requires the original reset-safe certificate and zero insets")
    geometry = Geometry(read(SOURCE))
    frames = read(STAGE / "frames.json")
    resets = read(STAGE / "resets.json")
    for data in [resets,frames]:
        if (data["current"] != spec or data["bounds_sha256"] != sha256(BOUNDS.read_bytes()).hexdigest()
                or data["history_sha256"] != sha256(HISTORY.read_bytes()).hexdigest()):
            raise ValueError("Unexpected reset scope")
    cases = frames["stages"]["Long"]["accepted"]
    for case in cases:
        if sha256((STAGE / (case+".png")).read_bytes()).hexdigest() != cases[case]["main_camera"]["sha256"]:
            raise ValueError("Image changed")
    charts(spec, geometry)
    (SOURCE.parents[1] / "final/rectangles.svg").write_bytes(final_svg(spec, geometry).encode())

    def number(x):
        return f"{x:.3f}".rstrip("0").rstrip(".")
    rows = []
    for role in ("rack","stand","cup"):
        a,b,c,d = spec["rect_mm"][role]
        x,y = spec["review_anchor_mm"][role]
        yaw = {"stand":"60° to 120°", "rack":"−30° to +30°", "cup":"Fixed"}[role]
        rows.append(f'<tr><th style="color:{COLORS[role]}">{NAMES[role]}</th><td>{a} … {c}</td>'
                    f'<td>{b} … {d}</td><td>{c-a} × {d-b}</td><td>{yaw}</td><td>{number(x)}, {number(y)}</td></tr>')
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Pipette Transfer · Final ranges</title>
<style>
*{{box-sizing:border-box}}body{{margin:auto;padding:30px 4%;max-width:1260px;background:#f4f3ef;color:#1d3038;font:16px/1.55 system-ui,sans-serif}}
h1,h2,p,figure{{margin:0}}h1{{font:normal clamp(38px,6vw,64px)/1.15 Georgia,serif;margin:8px 0}}
h2{{font-size:22px;margin:24px 0 10px}}p{{max-width:95ch;margin:10px 0}}
small{{font-size:13px;color:#874127;font-weight:bold;letter-spacing:.08em}}
a{{color:#0a665e}}img{{display:block;width:100%;height:auto}}figcaption{{padding:12px 18px 16px;font-size:14px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(380px,100%),1fr));gap:16px}}
figure,.table{{background:white;border-radius:12px;overflow:auto;border:1px solid #d9dfdc}}
table{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;white-space:nowrap}}
th,td{{padding:10px 15px;text-align:left;border-bottom:1px solid #e4ebea}}thead{{background:#e3ebe8}}
pre{{overflow:auto;font-size:14px;background:#1d3038;color:#edf6f2;padding:14px 18px;border-radius:10px}}
</style></head><body>
<small>RECTANGULAR · FINAL RANGES · PR 44</small>
<h1>Pipette Transfer</h1>
<p><strong>CPU</strong> · 48 / 48 reset checks　<a href="{LINK}final/README.md">Review guide</a>　<a href="{LINK}operator_points.csv">Operator sheet</a>　<a href="{LINK}final/points.csv">Original readbacks</a></p>
<p>The VR review retained all three world XY ranges. The left arm’s farthest stand corner was checked offline only.
Full motion qualification and continuous dual-arm handoffs remain open.</p>
<figure><a href="{LINK}final/rectangles.svg"><img src="{LINK}final/rectangles.svg" alt="Final root positions and swept envelopes in world XY"></a>
<figcaption>Solid rectangles show root positions. Outlines show swept collision envelopes. Dashed curves mark the 900 mm reach screen.</figcaption></figure>
<p>All coordinates are in millimetres.</p>
<div class="table"><table><thead><tr><th>Station</th><th>X (mm)</th><th>Y (mm)</th><th>Size X × Y (mm)</th><th>World yaw</th>
<th>Anchor XY (mm)</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
<h2>Original placement and reach checks</h2>
<div class="grid"><figure><a href="stage/coarse.png"><img src="stage/coarse.png" alt="Coarse screen and swept collision envelopes"></a>
<figcaption>Individual 5 mm cells precede the joint solve at 1 mm resolution. Constraints include table support
({SUPPORT_MM:g} mm), camera visibility, initial hand clearance and 900 mm reach. The stand must serve both arms.</figcaption></figure>
<figure><a href="stage/rectangles.png"><img src="stage/rectangles.png" alt="Current centre rectangles with the same swept envelopes"></a>
<figcaption>The final rectangles retain the certified edges.
Dashed envelopes include the stand and supported pipette, cup, and rack with every rotated tube position.</figcaption></figure></div>
<p>Keep {GAP_MM:g} mm between unrelated solids. Only the prescribed fits are allowed. The tube may approach its own rack feet and posts
while both guides retain it. No penetration is allowed. Once clear of the guides the normal gap applies.</p>
<h2>Native dual-arm resets</h2>
<div class="grid"><figure><a href="stage/anchor.png"><img src="stage/anchor.png" alt="Both arms observing the three stations at the anchor"></a>
<figcaption>Anchor · hole 4 · stand 90° · rack 0°</figcaption></figure>
<figure><a href="stage/outer.png"><img src="stage/outer.png" alt="Tube placed in the rotated outer aperture"></a>
<figcaption>Outer · hole 8 · stand 105° · rack −15°</figcaption></figure></div>
<p>Both 1024 × 1024 main-camera frames are from step zero of Long, seed 717, PhysX CPU. Select a figure to open its original file.</p>
<h2>Teleoperation checks</h2>
<pre>python -m tools.variation.position_profiles pipette rectangular Long --case anchor</pre>
<p>Use <code>--case outer</code> for the rotated rack or omit <code>--case</code> and press Space for another random layout.
The viewer shows resets. Register the same environment in the operator client for control.
The rack accepts holes 0–8, row-major in local XY at 35 mm pitch.</p>
<p>Check right-hand lift through the lower guide and clearance from the crossbar. Confirm real support, plunger release and hand withdrawal
before left-hand pickup. At an outer hole, verify the actual mouth position before pressing. Native success alone can miss these faults.</p>
<p><a href="{LINK}README.md">Operator guide</a> · <a href="stage/resets.json">54 resets and 60 rejections</a> ·
<a href="stage/frames.json">Camera records</a> · <a href="{LINK}screen/global-coarse/edge-coverage/reset-safe/certificate.json">Coarse certificate</a>
· <a href="{LINK}RECOVERY.md">Recovery and limits</a></p></body></html>
"""
    (OUTPUT / "index.html").write_bytes(html.encode())


if __name__ == "__main__":
    build()
