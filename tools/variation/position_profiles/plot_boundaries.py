"""Render one reproducible boundary sheet per stage, profile and independently moved group."""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Polygon, Rectangle
import numpy as np

from .geometry import rotation


def draw(out, rows, geo, uid, role):
    controls = [r for r in rows if r["uid"] == uid and r["role"] == role]
    xy = [r for r in controls if r["kind"] == "xy_only"]
    angles = [r for r in controls if r["kind"] == "yaw_only"]
    nominal = next(r for r in xy if r["case"] == "X9")
    positions = json.loads(nominal["actual_xy_m_yaw_deg"])
    low, high = np.array(geo["nominal"]["bounds_m"][role]) * 1000
    table_low, table_high = np.array(geo["table"]) * 1000
    outlines = {}
    for k, (x, y, heading) in positions.items():
        outlines[k] = (np.asarray(geo["shapes"][k]) @ rotation(heading).T + [x, y]) * 1000
    fig = plt.figure(figsize=(11.7, 8.3), layout="constrained")
    grid = fig.add_gridspec(2, 2, width_ratios=[1, 1.25], height_ratios=[3, 1])
    full, zoom, yaw_ax = fig.add_subplot(grid[:, 0]), fig.add_subplot(grid[0, 1]), fig.add_subplot(grid[1, 1])
    tone = "#066a70"
    fig.suptitle(f'{geo["stage"]}   /   {geo["profile"]}   /   {role}', fontsize=18)
    for ax in (full, zoom):
        ax.add_patch(Rectangle(table_low, *(table_high-table_low), fc="#f4f4ed", ec="#aaa99b"))
        for k, vertices in outlines.items():
            ax.add_patch(Polygon(vertices, closed=True, fc=tone if k == role else "#82939d", alpha=.35))
        if geo["stage"] == "LayFlatPanel":
            ax.add_patch(Rectangle((-355, -195), 450, 270, fc="none", ec="#8b5d35", ls=":"))
        ax.add_patch(Rectangle(low, *(high-low), fill=False, ec=tone, ls="--", lw=1))
        for row in xy:
            accepted = row["accepted"] == "True"
            uv = json.loads(row["reset"])["options"]["profile_layout"]["0"][role + "_uv"]
            pt = (np.array(json.loads(row["actual_xy_m_yaw_deg"])[role][:2])*1000 if accepted else
                  low + np.array(uv) * (high - low))
            ax.scatter(*pt, s=23, marker="o" if accepted else "x", color=tone if accepted else "#ab493a", zorder=5)
            if ax is zoom:
                ax.annotate(row["case"], pt, xytext=(4, 4), textcoords="offset points", fontsize=8)
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlabel("World X (mm)")
        ax.set_ylabel("World Y (mm)")
        ax.grid(ls=":", alpha=.25)
    for k, (x, y, _) in positions.items():
        full.annotate(k, (1000*x, 1000*y), xytext=(5, 4), textcoords="offset points", fontsize=9)
    margin = np.maximum((high-low)*.19, 12)
    zoom.set(xlim=(low[0]-margin[0], high[0]+margin[0]), ylim=(low[1]-margin[1], high[1]+margin[1]),
             title="XY at the nominal heading")
    full.set(xlim=(table_low[0]-65, table_high[0]+65), ylim=(table_low[1]-65, table_high[1]+65),
             title="Table and nominal collision projections")
    if angles:
        for j, row in enumerate(angles):
            value = json.loads(row["reset"])["options"]["profile_layout"]["0"][role + "_yaw_deg"]
            accepted = row["accepted"] == "True"
            yaw_ax.scatter(value, 0, marker="o" if accepted else "x", color=tone if accepted else "#ab493a", s=40)
            yaw_ax.annotate(f'{row["case"]} ({value:g}°)', (value, 0), xytext=(0, 8), ha="center",
                            textcoords="offset points", fontsize=8)
        yaw_ax.margins(x=.24)
        yaw_ax.set(ylim=(-.6, .6), yticks=[], xlabel="Requested heading (degrees), centre fixed")
        yaw_ax.grid(axis="x", alpha=.25)
    else:
        yaw_ax.axis("off")
        yaw_ax.text(.5, .5, "Heading follows the fixture or receiving state.", transform=yaw_ax.transAxes, ha="center")
    gaps = [float(r["projected_gap_m"])*1000 for r in xy if r["projected_gap_m"]]
    yaw_ax.set_title(f"Smallest projected clearance on accepted XY samples: {min(gaps):.2f} mm", fontsize=10)
    fig.text(.025, .013, "Dots: accepted    Crosses: expected refusals    Dashed box: requested centre envelope    X9: nominal centre",
             fontsize=8)
    out.savefig(fig)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    with (args.directory / "points.csv").open() as f:
        rows = list(csv.DictReader(f))
    geometry = json.loads((args.directory / "geometry.json").read_text())
    with PdfPages(args.directory / "boundaries.pdf") as out:
        for uid, geo in geometry.items():
            for role in geo["groups"]:
                draw(out, rows, geo, uid, role)
    print("Boundary sheets", sum(len(g["groups"]) for g in geometry.values()))
