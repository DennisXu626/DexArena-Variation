"""Draw a separate XY or yaw boundary sheet for each controllable stage frame."""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Circle, Polygon, Rectangle
import numpy as np

from .geometry import rotation

BLUE, RED, GREY = "#206797", "#a33236", "#88919a"


def sheet(directory, pdf, geo, prior, role, visible, positions, yaw_only):
    stage, mode = geo["stage"], geo["profile"]
    xy0 = np.asarray(positions[role][:2]) * 1000
    q0 = positions[role][2]
    low, high = np.asarray(geo["nominal"]["bounds_m"][role]) * 1000
    lo, hi = np.asarray(geo["table"]) * 1000
    shapes = {k: np.asarray(vertices) * 1000 for k, vertices in geo["shapes"].items()}
    reference = prior["reference"].get(role)
    historical = [s["poses"][role] for s in prior["samples"] if role in s["poses"]]
    fig, (full, zoom) = plt.subplots(1, 2, figsize=(11.6, 7), gridspec_kw={"width_ratios": [1, 1.35]})
    fig.subplots_adjust(top=.865, bottom=.20, left=.08, right=.98, wspace=.32)
    variable = "Yaw" if yaw_only else "XY"
    fig.suptitle(f"{stage}  /  {mode}  /  {role} {variable}", y=.975, fontsize=16)
    fig.text(.5, .927, "Nominal table layout and world-frame measurements after Gym reset", ha="center", fontsize=10)
    local = []
    for ax in (full, zoom):
        ax.add_patch(Rectangle(lo, *(hi-lo), facecolor="#f6f4ea", edgecolor="#454741", lw=1.2))
        for k, (x, y, angle) in positions.items():
            shape = shapes[k] @ rotation(angle).T + 1000*np.array([x, y])
            ax.add_patch(Polygon(shape, closed=True, facecolor=BLUE if k == role else GREY, alpha=.20, edgecolor="#354753"))
            if k == role:
                local.extend(shape)
            if ax is full:
                ax.annotate(k, (x*1000, y*1000), xytext=(5, 2), textcoords="offset points", fontsize=8)
        if stage == "LayFlatPanel":
            ax.add_patch(Rectangle((-355, -195), 450, 270, fill=False, ec="#8b5d35", ls=":"))
        if not yaw_only:
            ax.add_patch(Rectangle(low, *(high-low), fill=False, edgecolor=BLUE, ls="--", lw=1.1))
            if role == "axis" and mode == "wide":
                ax.add_patch(Circle((low+high)/2, (high[0]-low[0])/2, fill=False, ec=BLUE, lw=1.2))
            if historical:
                previous = np.asarray(historical)[:, :2]*1000
                ax.scatter(previous[:, 0], previous[:, 1], s=9, color=GREY, alpha=.75)
        for idx, row in enumerate(visible):
            accepted = row["accepted"] == "True"
            request = json.loads(row["reset"])["options"]["profile_layout"]["0"]
            if yaw_only:
                angle = request[role + "_yaw_deg"] + (180 if role == "mouse" else 0)
                shape = shapes[role] @ rotation(angle).T + xy0
                local.extend(shape)
                ax.add_patch(Polygon(shape, closed=True, fill=False, ec=BLUE if accepted else RED,
                                     ls=("-", ":", "--")[idx % 3], lw=1.1))
                vertex = np.argmax(shapes[role][:, 0] + .12*shapes[role][:, 1])
                pt = shape[vertex]
                label = f'{row["case"]} {request[role + "_yaw_deg"]:g}°'
            else:
                uv = request[role + "_uv"]
                pt = (np.asarray(json.loads(row["actual_xy_m_yaw_deg"])[role][:2]) * 1000 if accepted
                      else low + np.asarray(uv)*(high-low))
                local.append(pt)
                label = row["case"]
            if accepted:
                ax.scatter(*pt, s=24, facecolor="white", edgecolor=BLUE, zorder=5)
            else:
                ax.scatter(*pt, s=25, marker="x", color=RED, zorder=5)
            if ax is zoom:
                ax.annotate(label, pt, xytext=(3, 4 if idx != 1 or not yaw_only else -12),
                            textcoords="offset points", fontsize=8, zorder=7)
        if reference is not None:
            ref = 1000*np.asarray(reference[:2])
            ax.scatter(*ref, s=32, marker="o", color=RED, zorder=6)
        ax.scatter(*xy0, s=22, marker="+", color=BLUE, zorder=7)
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlabel("World X (mm)")
        ax.set_ylabel("World Y (mm)")
        ax.grid(ls=":", alpha=.23)
    full.set(xlim=(lo[0]-60, hi[0]+60), ylim=(lo[1]-60, hi[1]+60), title="Whole table")
    extent = np.asarray(local)
    mn, mx = extent.min(0), extent.max(0)
    pad = np.maximum((mx-mn)*.15, 15)
    zoom.set(xlim=(mn[0]-pad[0], mx[0]+pad[0]), ylim=(mn[1]-pad[1], mx[1]+pad[1]), title="Equal-scale detail")
    tight = min((r for r in visible if r["projected_gap_m"]), key=lambda r: float(r["projected_gap_m"]))
    fixed = "   ".join(f"{k} ({p[0]*1000:.1f}, {p[1]*1000:.1f}, {p[2]:.1f}°)" for k, p in positions.items())
    fig.text(.06, .127, "Scene centres (mm) and world headings at X9:   " + fixed, fontsize=9)
    fig.text(.06, .091, f'Tightest accepted projected gap: {float(tight["projected_gap_m"])*1000:.2f} mm at {tight["case"]}'
             f' ({tight["nearest_pair"]}).  CSV IDs share this stage, profile and role.', fontsize=9)
    fig.text(.06, .051, "Grey dots: prior workspace draws    Red: prior reference when present    Blue +: profile centre    "
             "White: accepted    Red ×: refused", fontsize=8.5)
    if yaw_only:
        fig.text(.06, .022, "Outlines rotate one collision envelope at fixed XY. Labels follow the same hull vertex.", fontsize=8.5)
    filename = f"{stage}-{mode}-{role}-{variable.lower()}.png"
    fig.savefig(directory / filename, dpi=108)
    pdf.savefig(fig)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    directory = parser.parse_args().directory
    with (directory / "points.csv").open() as f:
        rows = list(csv.DictReader(f))
    geometry = json.loads((directory / "geometry.json").read_text())
    native = json.loads((directory / "native-reference.json").read_text())
    figures = directory / "figures"
    figures.mkdir(exist_ok=True)
    count = 0
    with PdfPages(directory / "boundaries.pdf") as out:
        for uid, geo in geometry.items():
            for role in geo["groups"]:
                controls = [r for r in rows if r["uid"] == uid and r["role"] == role]
                nominal = next(r for r in controls if r["case"] == "X9")
                poses = json.loads(nominal["actual_xy_m_yaw_deg"])
                positions = {role: poses[role] for role in geo["groups"]}
                for kind in ("xy_only", "yaw_only"):
                    visible = [r for r in controls if r["kind"] == kind]
                    if visible:
                        sheet(figures, out, geo, native[geo["stage"]], role, visible, positions, kind == "yaw_only")
                        count += 1
    print("Boundary sheets", count)


if __name__ == "__main__":
    main()
