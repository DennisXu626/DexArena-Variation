"""Plot the conditional geometry and the tested office rectangles in the same world frame."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.colors import to_rgba
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle
import numpy as np


ROOT = Path(__file__).resolve().parents[3]
SCREEN = ROOT / "docs/variation/position_profiles/office/screen"
MODULE = Path(__file__).resolve().parent
COLORS = {"laptop": "#884137", "keyboard": "#276777", "mouse": "#69518a"}
STAGES = {"laptop": "OpenLaptop", "keyboard": "TypeKeys", "mouse": "ClickMouse"}


def edges(mask, x, y):
    padded = np.pad(mask, 1)
    pieces = []
    for dj, di, a, b in ((-1, 0, (0, 0), (1, 0)), (1, 0, (0, 1), (1, 1)),
                          (0, -1, (0, 0), (0, 1)), (0, 1, (1, 0), (1, 1))):
        neighbours = padded[1+dj:1+dj+len(y)-1, 1+di:1+di+len(x)-1]
        j, i = np.nonzero(mask & ~neighbours)
        pieces.extend(np.stack((np.column_stack((x[i+a[0]], y[j+a[1]])),
                                np.column_stack((x[i+b[0]], y[j+b[1]]))), axis=1))
    return pieces


def outline(axis, bounds, color, linestyle="-"):
    x, y, x1, y1 = bounds
    axis.add_patch(Rectangle((x, y), x1-x, y1-y, fill=False, edgecolor=color,
                             linewidth=1.9, linestyle=linestyle, zorder=4))


def draw(output):
    with np.load(MODULE / "office_screen.npz", allow_pickle=False) as archive:
        data = dict(archive)
    geometry = json.loads(data["metadata"].item())
    bounds = json.loads((MODULE / "office_rectangles.json").read_bytes())["rectangles_mm"]
    regular = json.loads((SCREEN / "regular/short-actions.json").read_bytes())["cases"]
    cases = json.loads((SCREEN / "long/manifest.json").read_bytes())["cases"]
    x, y = data["x"], data["y"]
    limits = []
    for role in COLORS:
        j, i = np.nonzero(data[f"{role}_all_fixed"].any(axis=0))
        limits.append([x[i.min()], x[i.max()+1], y[j.min()], y[j.max()+1]])
    domain = np.array(limits)
    xlim = (domain[:, 0].min()-55, domain[:, 1].max()+55)
    ylim = (domain[:, 2].min()-60, domain[:, 3].max()+60)
    output.mkdir(parents=True, exist_ok=True)
    for coarse in (True, False):
        fig, axes = plt.subplots(1, 3, figsize=(11.9, 7.8), sharex=True, sharey=True)
        fig.subplots_adjust(top=.87, bottom=.16, wspace=.13, left=.077, right=.975)
        for ax, (role, color) in zip(axes, COLORS.items()):
            mask = data[f"{role}_all_fixed"]
            if coarse:
                for region, alpha in ((mask.any(axis=0), .18), (mask.all(axis=0), .44)):
                    rgba = np.zeros((*region.shape, 4))
                    rgba[region] = to_rgba(color, alpha)
                    ax.imshow(rgba, extent=[x[0], x[-1], y[0], y[-1]], origin="lower",
                              interpolation="nearest", zorder=2)
                    ax.add_collection(LineCollection(edges(region, x, y), colors=color, linewidths=.68, zorder=3))
                outline(ax, geometry["roles"][role]["rectangle_mm"], "#263339", "--")
            else:
                outline(ax, bounds[role], color)
                points = sorted({tuple(np.round(np.array(c["point"][role+"_xy_m"])*1000, 7))
                                 for c in regular.values() if c["stage"] == STAGES[role]})
                ax.scatter(*np.transpose(points), s=11, c=color, linewidths=0, zorder=5)
                labels = defaultdict(list)
                for letter, case in zip("ABCD", cases.values()):
                    labels[tuple(np.round(np.array(case["point"][role+"_xy_m"])*1000, 6))].append(letter)
                for (px, py), letters in labels.items():
                    ax.scatter(px, py, marker="D", s=28, facecolor="white", edgecolor="#151e23", zorder=6)
                    ax.annotate("/".join(letters), (px, py), xytext=(4, 7), textcoords="offset points",
                                fontsize=9, fontweight="bold", va="bottom", zorder=7)
            ax.set(xlim=xlim, ylim=ylim, aspect="equal", title=role.capitalize(), xlabel="World X (mm)")
            ax.tick_params(labelsize=8)
            ax.grid(color="#dce3e4", linewidth=.55)
            ax.spines[["top", "right"]].set_visible(False)
        axes[0].set_ylabel("World Y (mm)")
        if coarse:
            title = "Placement geometry at the fixed neighbouring device poses"
            legend = [Patch(color="#c1c7ca", label="Admitted at some headings"),
                      Patch(color="#79888c", label="Admitted over the full yaw interval"),
                      Line2D([], [], color="#263339", ls="--", label="Maximum whole-cell rectangle")]
        else:
            title = "Tested device-centre ranges and four continuous episodes"
            legend = [Line2D([], [], color="#455657", label="Tested envelope and final rectangle coincide"),
                      Line2D([], [], marker="o", ls="", ms=4, color="#455657", label="Sampled XY"),
                      Line2D([], [], marker="D", ls="", mfc="white", mec="#151e23", label="A–D  Long layouts")]
        fig.suptitle(title, fontsize=15, y=.96)
        fig.legend(handles=legend, ncol=3, frameon=False, loc="lower center", bbox_to_anchor=(.5,.055), fontsize=9)
        fig.savefig(output / ("coarse.png" if coarse else "fine.png"), dpi=165)
        plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=SCREEN)
    draw(parser.parse_args().output)
