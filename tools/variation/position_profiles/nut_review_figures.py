"""Regenerate orthographic placement plots from the checked support envelopes."""
from hashlib import sha256
import json
from pathlib import Path

from .nut_screen import measure, shapes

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


if __name__=="__main__":
    OUT.mkdir(exist_ok=True)
    data={}
    for name,path in (("coarse",ROOT/"screening.json"),("review",SOURCE)):
        rects=json.loads(path.read_bytes())["world_mm"]
        result=measure(rects)
        if result['failure']:raise ValueError(result["failure"])
        figure(rects,name)
        data[name]=dict(source_sha256=sha256(path.read_bytes()).hexdigest(),**result)
    (OUT/"geometry.json").write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8",newline="\n")
