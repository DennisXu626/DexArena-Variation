"""Generate per-variable views of the measured rectangular starts. All geometry in world mm."""
import argparse
import csv
import json
from xml.etree import ElementTree

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Polygon, Rectangle
import numpy as np

from . import families
from .request_audit import rectangles
from .review import evidence_directory
from .verify_boundaries import TABLE


ORDER = {"furniture": ("rack", "rail"), "office": ("keyboard", "laptop", "mouse"),
         "pipette": ("rack", "stand", "cup"), "nut_bolt": ("bolt", "nut")}
NAMES = dict(rack="板架", rail="散轨", laptop="笔记本", keyboard="键盘", mouse="鼠标",
             stand="枪架", cup="样品杯", bolt="螺栓", nut="螺母")
BLUE, GREEN, DARK = "#1564a9", "#007464", "#19394a"


def nominal(family):
    if family == "furniture":
        from tasks.furniture_assembly.furniture_assembly_long import SHARED_RACK_CENTER, SHARED_RAIL_PICK_CENTER
        return dict(rack=SHARED_RACK_CENTER, rail=SHARED_RAIL_PICK_CENTER)
    if family == "office":
        from tasks.office_desk.office_desk_long import LAPTOP_X, KEYBOARD_X, MOUSE_X, MOUSE_Y
        return dict(laptop=(LAPTOP_X, 0), keyboard=(KEYBOARD_X, 0), mouse=(MOUSE_X, MOUSE_Y))
    if family == "pipette":
        from tasks.pipette_transfer.pipette_transfer_long import PipetteConfig
        cfg = PipetteConfig()
        return dict(rack=cfg.rack_xy, stand=cfg.pipette_stand_xy, cup=cfg.cup_xy)
    from tasks.nut_bolt.nut_bolt_long import NutBoltLongEnv
    return dict(bolt=NutBoltLongEnv.bolt_spawn_xy, nut=NutBoltLongEnv.nut_spawn_xy)


def frame(ax, bounds, **style):
    (x, y), (X, Y) = bounds
    ax.add_patch(Rectangle((y, x), Y-y, X-x, **style))


def render(family, output):
    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": [
        "Microsoft YaHei", "Noto Sans CJK SC", "SimHei", "DejaVu Sans"],
        "axes.unicode_minus": False, "text.color": DARK, "axes.labelcolor": DARK,
        "axes.edgecolor": "#9aacb5", "xtick.color": DARK, "ytick.color": DARK})
    folder = evidence_directory(family) / "final"
    audit = folder / "current/audit"
    order = ORDER[family]
    names = dict(NAMES)
    actors = {k: k for k in order}
    if family == "pipette":
        names["rack"] = "试管架"
        actors.update(rack="tube_rack", stand="pipette_stand", cup="sample_cup")
    limits = {k: np.array(v)*1000 for k, v in rectangles(family).items()}
    origin = nominal(family)
    # The family SVGs use the same robot-view transform. Validate every root box
    # before reusing their collision envelope paths, which include the yaw sweep.
    coarse = folder / "coarse.svg"
    if family == "office":
        coarse = folder.parents[2] / "evidence/office_workspace/boundary-review/preview/original.svg"
    shapes = {}
    for path in (coarse, folder / "rectangles.svg"):
        svg = ElementTree.parse(path)
        boxes = [el for el in svg.findall("{*}rect") if el.get("rx") == "1"]
        outlines = svg.findall("{*}polygon")
        if not len(outlines) == len(boxes) == len(order):
            raise ValueError(path)
        for key, box, hull in zip(order, boxes, outlines):
            u, v, w, h = (float(box.get(k)) for k in ("x", "y", "width", "height"))
            world = np.rint(np.array([[298-v-h, 605-u-w], [298-v, 605-u]]) / .49)
            if path == coarse:
                shapes[key] = {"coarse": world}
            else:
                np.testing.assert_allclose(limits[key], world, atol=.001)
                vertices = np.array([[float(a) for a in p.split(",")] for p in hull.get("points").split()])
                shapes[key]["envelope"] = ([605, 298] - vertices) / .49
    with (audit / "points.csv").open(encoding="utf-8", newline="") as f:
        xy_rows = [r for r in csv.DictReader(f) if r["stage"] == "Long" and r["backend"] == "cpu"]
    yaw_rows = json.loads((audit / "angles.json").read_bytes())["checks"]
    prop = yaw_rows[0]["request"]
    fixed = "   /   ".join(f"{names[k]} ({prop[k+'_xy_m'][0]*1000:g}, {prop[k+'_xy_m'][1]*1000:g})"
                           f"  {prop.get(k+'_yaw_deg', 0):g}°" for k in order)
    output.mkdir(parents=True, exist_ok=True)
    table = TABLE * 1000
    for role in order:
        actor = actors[role]
        (x, y), (X, Y) = limits[role]
        middle = (limits[role][0] + limits[role][1])/2
        contour = shapes[role]["envelope"]
        edge = min(np.min(contour - table[0, ::-1]), np.min(table[1, ::-1] - contour))
        points = [json.loads(r["poses_xyz_wxyz"])[actor][:2] for r in xy_rows
                  if r["case"].startswith((role + ".corner.", role + ".edge."))]
        if len(points) != 8:
            raise ValueError(role)
        for mode in (("xy",) if role == "cup" else ("xy", "yaw")):
            angle = mode == "yaw"
            fig = plt.figure(figsize=(12.8, 6.5))
            fig.text(.052, .913, names[role] + ("   /   偏航角" if angle else "   /   中心位置"),
                     size=20, weight="bold")
            fig.text(.947, .923, "LONG    /    SEED 717    /    " + ("CPU" if angle else "CPU + CUDA"),
                     size=10, ha="right", color=GREEN)
            fig.text(.052, .843, "参考布局（仅改变标题所示变量）    " + fixed, size=10)
            left = fig.add_axes([.065, .25, .495, .45])
            right = fig.add_axes([.626, .20, .33, .535])
            for ax in (left, right):
                ax.set_aspect("equal", adjustable="box")
                ax.tick_params(labelsize=8)
                ax.set_xlabel("Y  (mm)", fontsize=9)
                ax.set_ylabel("X  (mm)", fontsize=9)
                frame(ax, table, fc="#faf5e9", ec=DARK, lw=1.5, zorder=-2)
                ax.grid(lw=.45, color="#b4c0c4", alpha=.5, zorder=-1)
            left.set_xlim(1240, -1240)
            left.set_ylim(-458, 818)
            left.set_title("桌面全景  ·  原生标称位置（红）与当前中心（蓝）", size=10, pad=9)
            for key in order:
                color = BLUE if role == key else "#8899a1"
                frame(left, shapes[key]["coarse"], fc="none", ec="#77848f", lw=1, ls="--")
                left.add_patch(Polygon(shapes[key]["envelope"], ec=color, fc="none", lw=1))
                frame(left, limits[key], fc=color, alpha=.19, ec=color)
                x0, y0 = limits[key].mean(axis=0)
                left.text(y0, max(shapes[key]["envelope"][:, 1]) + 36, names[key], ha="center",
                          va="bottom", fontsize=9, color=color, weight="bold")
                left.scatter(y0, x0, s=21, color=color, zorder=5)
            if family == "furniture":
                zone = json.loads((folder.parent / "rectangular/reserved-zone-certificate.json").read_bytes())
                frame(left, np.reshape(zone["zone_xyxy_mm"], (2, 2)), ec="#945813", fc="#ffe0a0", alpha=.75)
                left.text(-60, -130, "铺板区", ha="center", size=8)
            if family == "nut_bolt":
                from tasks.nut_bolt.nut_bolt_long import NutBoltLongEnv as task
                left.add_patch(Circle(np.asarray(task.bolt_place_center_xy)[::-1]*1000,
                                      task.bolt_place_radius*1000, ec="#945813", fc="#ffe0a0"))
            ox, oy = np.asarray(origin[role])*1000
            left.scatter(oy, ox, marker="o", s=45, color="#c23741", ec="white", zorder=6)
            if angle:
                clouds = []
                for row, color, style in zip((yaw_rows[0], *[r for r in yaw_rows if r["case"].startswith(role+".")]),
                                             (DARK, GREEN, "#be5c1d"), ("-", "--", "-.")):
                    outline = np.array(row["reset_state"]["geometry"][actor]["footprint_mm"])[:, ::-1]
                    clouds.extend(outline)
                    right.add_patch(Polygon(outline, ec=color, ls=style, lw=1.6, fc="none",
                                            label=f'{row["request"][role+"_yaw_deg"]:g}°'))
                right.scatter(middle[1], middle[0], c=BLUE, s=26)
                right.legend(frameon=False, loc="lower center", ncol=3, fontsize=9, bbox_to_anchor=(.5, .995))
                points_yx = np.array(clouds)
                caption = "实线和虚线为三次复位读取的碰撞体水平投影凸包。角度使用请求基准。"
            else:
                frame(right, limits[role], fc="#c8e4f8", ec=BLUE, lw=1.3)
                samples = np.array(points)[:, ::-1]*1000
                right.scatter(*middle[::-1], c=BLUE, s=35)
                for i, (u, v) in enumerate(samples, 1):
                    right.scatter(u, v, s=182, fc="white", ec=BLUE, zorder=4)
                    right.text(u, v, str(i), ha="center", va="center", size=8, zorder=5)
                right.set_title("四角与四边中点  ·  编号按逐点表行序", size=10, pad=9)
                points_yx = samples
                caption = f"中心域    X [{x:g}, {X:g}] mm    Y [{y:g}, {Y:g}] mm       1 – 8 为实测点，蓝点为中心对照。"
            span = np.ptp(points_yx, axis=0)
            lo, hi = points_yx.min(axis=0) - span.max()*.16, points_yx.max(axis=0) + span.max()*.16
            right.set_xlim(hi[0], lo[0])
            right.set_ylim(lo[1], hi[1])
            fig.text(.052, .104, caption, size=10, weight="bold")
            fig.text(.052, .047, f"左图灰虚线为粗筛域，外轮廓为扫掠包络。{names[role]}包络到桌边约 {edge:.1f} mm"
                     "（静态图估算）。两图均为等比例世界坐标。", size=9, color="#475d6a")
            fig.savefig(output / f"{role}-{mode}.png", dpi=120)
            plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=families())
    parser.add_argument("output")
    args = parser.parse_args()
    from pathlib import Path
    render(args.family, Path(args.output))
