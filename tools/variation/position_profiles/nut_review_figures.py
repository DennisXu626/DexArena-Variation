"""Regenerate orthographic placement plots from the checked support envelopes."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from scipy.optimize import brentq
from shapely.geometry import Point

from ..rectangular_audit import GAP_MM
from .nut_geometry import check_placement_gap, pick_distance
from .nut_screen import ARMS, measure, shapes

ROOT = Path(__file__).resolve().parents[3]/"docs/variation/position_profiles/nut_bolt"
OUT = ROOT/"manual"
SOURCE = Path(__file__).with_name("nut_review_bounds.json")
PALETTE = {"bolt":("#08776e","#d6f1e9"),"nut":("#a74a18","#ffead6")}


def figure(rects, name):
    # +Y to the viewer's left and +X away from the robot, as in the task camera.
    def point(x,y):
        return (538-.49*y,236-.49*x)
    def box(r):
        x,y,X,Y=r
        l,t=point(X,Y)
        return f'x="{l:.3f}" y="{t:.3f}" width="{(Y-y)*.49:.3f}" height="{(X-x)*.49:.3f}"'
    def path(poly):
        return ' '.join('%.3f,%.3f'%point(x,y)for x,y in poly.exterior.coords)
    out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 540" width="1080" height="540" font-family="Arial,sans-serif" fill="#19384b">',
         '<rect width="1080" height="540" fill="#fbfcfd"/>']
    for y in range(-900,901,150):
        x,_=point(0,y)
        out.append(f'<path d="M{x} 39V444" stroke="#d8e1e5"/><text x="{x}" y="469" text-anchor="middle" font-size="16">{y}</text>')
    for x in range(-400,401,100):
        _,y=point(x,0)
        out.append(f'<path d="M80 {y}H992" stroke="#d8e1e5"/><text x="69" y="{y+5}" text-anchor="end" font-size="16">{x}</text>')
    out.append('<g font-size="17"><text x="37" y="24">+X ↑</text><text x="898" y="24">← +Y  (mm)</text></g>')
    out.append('<path d="M80 444H992" stroke="#536c80" stroke-width="2"/><text x="536" y="437" text-anchor="middle" font-size="14">table edge</text>')
    for key,(stroke,fill) in PALETTE.items():
        rect=rects[key]
        poly=shapes(key,tuple(rect))[0]
        out.append(f'<polygon points="{path(poly)}" fill="{fill}" stroke="{stroke}" stroke-width="2.5" stroke-dasharray="6 4"/>')
        out.append(f'<rect {box(rect)} fill="white" fill-opacity=".65" stroke="{stroke}" stroke-width="3"/>')
        a,b,c,d=rect
        u,v=point((a+c)/2,(b+d)/2)
        label="Bolt" if key=="bolt" else "Free nut"
        out.append(f'<g fill="{stroke}" text-anchor="middle"><text x="{u}" y="{v-25}" font-size="26" font-weight="bold">{label}</text><text x="{u}" y="{v+6}" font-size="20">X   {a} … {c}</text><text x="{u}" y="{v+34}" font-size="20">Y   {b} … {d}</text></g>')
    u,v=point(-120,0)
    out.append(f'<circle cx="{u}" cy="{v}" r="49" fill="#a7ca54" fill-opacity=".18" stroke="#5b7626" stroke-width="2"/>')
    out.append(f'<circle cx="{u}" cy="{v}" r="3" fill="#5b7626"/><text x="{u}" y="{v+24}" font-size="15" text-anchor="middle">lock</text>')
    out.append('<g font-size="18"><path d="M95 509h48" stroke="#223f4b" stroke-width="3"/><text x="158" y="515">Centre rectangle</text><path d="M395 509h48" stroke="#223f4b" stroke-dasharray="6 4" stroke-width="3"/><text x="457" y="515">Swept envelope</text><circle cx="723" cy="509" r="9" stroke="#5b7626" fill="#e4edd2"/><text x="744" y="515">Native placement circle</text></g></svg>')
    (OUT/(name+".svg")).write_text("\n".join(out),encoding="utf-8",newline="\n")


def reach_line(role, envelope):
    """Solve the calibrated screening distance at each lateral coordinate."""
    base, budget = ARMS["left" if role == "bolt" else "right"]
    for y in np.linspace(envelope.bounds[1], envelope.bounds[3], 81):
        def residual(x):
            return pick_distance(role, np.asarray(x), np.asarray(y), base) - budget

        yield brentq(residual, -400., 500.), y


def final_svg(rects):
    """Use the Office Desk robot view, axis scale and colours."""
    def screen(x, y):
        return 605-.49*y, 298-.49*x

    def line(points):
        return " ".join("%.2f,%.2f" % screen(*point) for point in points)

    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1210 549" font-family="sans-serif" font-size="19">',
           '<title>螺栓螺母的根位置、扫掠包络、伸距粗筛上限与放置圆，世界坐标毫米</title>',
           '<rect width="1210" height="549" rx="14" fill="#f7f9fb"/>']
    for y in range(-1000, 1001, 200):
        u = screen(0, y)[0]
        svg.append(f'<path d="M{u} 25V509" stroke="#dbe3e9"/><text x="{u}" y="535" text-anchor="middle" fill="#526476">{y}</text>')
    for x in range(-400, 501, 100):
        v = screen(x, 0)[1]
        svg.append(f'<path d="M70 {v}H1160" stroke="#dbe3e9"/><text x="57" y="{v+6}" text-anchor="end" fill="#526476">{x}</text>')
    svg.append('<text x="20" y="29">+X</text><text x="25" y="535">+Y</text>')
    for role, label, ink in (("bolt", "螺栓", "#10685c"), ("nut", "螺母", "#564495")):
        x, y, X, Y = rects[role]
        envelope = shapes(role, tuple(rects[role]))[0]
        a, b = screen(X, Y)
        w, h = .49*(Y-y), .49*(X-x)
        svg += [f'<polygon points="{line(envelope.exterior.coords)}" fill="{ink}" fill-opacity=".07" stroke="{ink}" stroke-width="2"/>',
                f'<polyline points="{line(reach_line(role, envelope))}" fill="none" stroke="{ink}" stroke-width="3" stroke-dasharray="8 6"/>',
                f'<rect x="{a:.2f}" y="{b:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{ink}" rx="1"/>',
                f'<text x="{a+w/2:.2f}" y="{b+h/2+8:.2f}" font-size="23" fill="white" text-anchor="middle">{label}</text>']
    u, v = screen(-120, 0)
    svg += [f'<circle cx="{u}" cy="{v}" r="49" fill="#f6e8d8" stroke="#995010" stroke-width="2"/>',
            f'<text x="{u}" y="{v+8}" font-size="23" fill="#80410a" text-anchor="middle">放置圆</text>']
    return "\n".join([*svg, "</svg>\n"])


def final_report():
    rects = json.loads(SOURCE.read_bytes())["world_mm"]
    result = measure(rects)
    if result["failure"]:
        raise ValueError(result["failure"])
    check_placement_gap(rects, 0, 100, GAP_MM)
    for role, rect in rects.items():
        envelope = shapes(role, tuple(rect))[0]
        gap = envelope.distance(Point(-120, 0)) - 100
        if gap < GAP_MM:
            raise ValueError(f"{role} swept envelope too close to the placement disc")
        result["metrics"][role+"/placement"] = {"gap_mm": gap}
    return dict(source_sha256=sha256(SOURCE.read_bytes()).hexdigest(), world_mm=rects, **result)


def historical():
    OUT.mkdir(exist_ok=True)
    data={}
    for name,path in (("coarse",ROOT/"screening.json"),("review",SOURCE.with_name("nut_preview.json"))):
        rects=json.loads(path.read_bytes())["world_mm"]
        result=measure(rects)
        if result['failure']:raise ValueError(result["failure"])
        figure(rects,name)
        data[name]=dict(source_sha256=sha256(path.read_bytes()).hexdigest(),**result)
    (OUT/"geometry.json").write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8",newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--historical", action="store_true", help="Regenerate the archived coarse and preview plots")
    if parser.parse_args().historical:
        historical()
    else:
        report = final_report()
        (ROOT/"final/rectangles.svg").write_bytes(final_svg(report["world_mm"]).encode())
        (ROOT/"final/geometry.json").write_bytes((json.dumps(report, indent=2)+"\n").encode())
        coarse = json.loads((ROOT/"screening.json").read_bytes())["world_mm"]
        (ROOT/"final/coarse.svg").write_bytes(final_svg(coarse).encode())
