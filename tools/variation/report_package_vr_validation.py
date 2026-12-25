"""Validate and render the Package Opening finite operator-evidence bundle.

All charts are geometry summaries. They do not certify a continuous task domain.
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
from fractions import Fraction as F
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path

import numpy as np

LABELS = {
    "box": "\u7bb1\u4f53\uff08\u4e16\u754c\u5750\u6807\uff09", "plate": "\u63a5\u6536\u76d8\uff08\u4e16\u754c\u5750\u6807\uff09", "apple_local": "\u82f9\u679c\uff08\u7bb1\u4f53\u6839\u5c40\u90e8\u5750\u6807\uff09",
    "envelope": "\u672c\u8f6e\u6700\u5927\u652f\u6301\u5305\u7edc", "rectangle": "\u6700\u5927\u8f74\u5bf9\u9f50\u5185\u63a5\u77e9\u5f62", "native": "\u539f\u4ee3\u7801\u4f4d\u7f6e\u5206\u5e03",
    "native_point": "\u539f\u914d\u7f6e\u56fa\u5b9a\u4f4d\u7f6e", "nominal": "\u6807\u79f0\u4f4d\u7f6e N0", "proposal": "PR58 \u521d\u59cb\u63a2\u7d22\u77e9\u5f62",
    "v1": "\u65e7 v1 \u6709\u9650\u4eff\u771f\u652f\u6301\u533a\u57df", "pass": "\u4eba\u5de5\u4e25\u683c\u901a\u8fc7", "failed": "\u4eba\u5de5\u672a\u5b8c\u6210",
    "drop": "\u4ec5\u629b\u843d\u5b8c\u6210\uff0c\u5e73\u7a33\u653e\u7f6e\u672a\u5b8c\u6210", "unknown": "\u672a\u660e\u786e\u53cd\u9988", "joint_line": "\u8d77\u59cb\u82f9\u679c\u4e0e\u76d8\u5b50\u7684\u8fde\u7ebf\uff08\u975e\u8f68\u8ff9\uff09",
}
COLORS = {"operator_strict_pass": "#23834b", "operator_failed": "#bd3c3c", "operator_drop_only": "#d99025", "not_reported": "#8a8a8a"}


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=True, allow_nan=False) + "\n", encoding="utf-8")


def cm(points):
    return np.asarray(points, float) * 100


def inside(point, vertices):
    p = np.asarray(point, float)
    a = np.asarray(vertices, float)
    b = np.roll(a, -1, axis=0)
    cross = (b[:, 0] - a[:, 0]) * (p[1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (p[0] - a[:, 0])
    return bool(np.all(cross >= -1e-9))


def read_rows(path):
    with Path(path).open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        for key in ("box_x_m", "box_y_m", "plate_x_m", "plate_y_m", "apple_local_x_m", "apple_local_y_m", "box_yaw_deg", "apple_relative_yaw_deg", "plate_yaw_deg"):
            row[key] = float(row[key])
    return rows


def verify(data, output):
    regions = load(data / "REGIONS.json")
    rows = read_rows(data / "VR_TEST_HISTORY.csv")
    key_rows = {(r["stage"], r["point_id"]): r for r in rows}
    assert len(rows) == len(key_rows) == 50
    counts = dict(Counter(r["outcome"] for r in rows))
    assert counts == {"operator_strict_pass": 31, "not_reported": 14, "operator_failed": 4, "operator_drop_only": 1}
    module_path = Path(__file__).resolve().with_name("package_xy_rectangle.py")
    spec = importlib.util.spec_from_file_location("rectangle_independent_check", module_path)
    rectangle_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rectangle_module)
    rectangle_checks = {}
    for name, entry in regions["objects"].items():
        polygon = cm(entry["polygon"]["vertices"])
        requested = cm(entry["rectangle"]["vertices"])
        numerical = rectangle_module.inscribed_rectangle(polygon, margin=0)
        declared_area = entry["rectangle"]["area_m2"] * 10000
        assert abs(numerical["area"] - declared_area) <= 1e-6
        assert all(inside(p, polygon) for p in requested)
        rectangle_checks[name] = dict(area_cm2=declared_area, numerical_optimum_cm2=numerical["area"],
                                      containment=True, x_cm=cm(entry["rectangle"]["x"]).tolist(),
                                      y_cm=cm(entry["rectangle"]["y"]).tolist())
    plate = regions["objects"]["plate"]
    assert np.allclose(cm(plate["polygon"]["vertices"]), [[-29, 23], [3, 23], [-5, 39], [-29, 45]], atol=1e-10)
    assert np.allclose(cm(plate["rectangle"]["vertices"]), [[-29, 23], [-5, 23], [-5, 39], [-29, 39]], atol=1e-10)
    # Exact KKT certificate for max log(width)+log(height) on a convex set.
    # Constraints: xmin>=-29, ymin>=23, 2*xmax+ymax<=29, xmax+4*ymax<=151.
    multipliers = [F(1, 24), F(1, 16), F(5, 336), F(1, 84)]
    assert all(v >= 0 for v in multipliers)
    assert 2 * multipliers[2] + multipliers[3] == F(1, 24)
    assert multipliers[2] + 4 * multipliers[3] == F(1, 16)
    certificate = dict(units="cm", axis_alignment="world X/Y", objective="maximum area, equivalent to maximum log(width)+log(height)",
        rectangle=dict(x=[-29, -5], y=[23, 39], area_cm2=384), polygon_area_cm2=520,
        active_constraints=["xmin >= -29", "ymin >= 23", "2*xmax + ymax <= 29", "xmax + 4*ymax <= 151"],
        nonnegative_log_area_kkt_multipliers=[str(v) for v in multipliers], stationarity_exact=True,
        complementary_slackness_exact=True, global_optimum_reason="Concave log-area objective over convex linear constraints, with an exact feasible KKT certificate.",
        scope="A mathematical maximum inside the supplied envelope; not a global physical task maximum.",
        independent_numerical_checks=rectangle_checks)
    write(output / "MAX_RECTANGLE_CERTIFICATE.json", certificate)
    closing = [("extract", "close_plate_edge_1"), ("extract", "close_plate_edge_2"), ("long", "N0"), ("long", "J1"), ("long", "close_long_reach"), ("long", "close_long_transfer")]
    yaw = [("open", "yaw_box_pos30"), ("open", "yaw_box_neg30"), ("extract", "yaw_apple_pos30"), ("extract", "yaw_apple_neg30")]
    assert all(key_rows[key]["outcome"] == "operator_strict_pass" for key in closing + yaw)
    failures = [r for r in rows if r["outcome"] in ("operator_failed", "operator_drop_only")]
    assert len(failures) == 5
    assert all(not inside(cm([r["plate_x_m"], r["plate_y_m"]]), cm(plate["polygon"]["vertices"])) for r in failures)
    readbacks = load(data / "INITIAL_POSE_READBACKS.json")["records"]
    assert len(readbacks) == 36
    assert len({(r["stage"], r["point_id"]) for r in readbacks}) == 36
    for r in readbacks:
        point = key_rows[r["stage"], r["point_id"]]
        angle = math.radians(point["box_yaw_deg"])
        ax, ay = point["apple_local_x_m"], point["apple_local_y_m"]
        expected_xy = dict(box=[point["box_x_m"], point["box_y_m"]], plate=[point["plate_x_m"], point["plate_y_m"]],
                           apple=[point["box_x_m"] + math.cos(angle) * ax - math.sin(angle) * ay,
                                  point["box_y_m"] + math.sin(angle) * ax + math.cos(angle) * ay])
        expected_yaw = dict(box=point["box_yaw_deg"], apple=point["box_yaw_deg"] + point["apple_relative_yaw_deg"], plate=0.0)
        expected_names = {"box"} if point["stage"] == "open" else {"box", "apple", "plate"}
        assert set(r["initial_poses_xyz_wxyz"]) == expected_names
        for name, pose in r["initial_poses_xyz_wxyz"].items():
            assert max(abs(a - b) for a, b in zip(pose[:2], expected_xy[name])) <= 1e-6
            theta = math.radians(expected_yaw[name])
            q = [math.cos(theta / 2), 0, 0, math.sin(theta / 2)]
            assert min(math.dist(pose[3:], q), math.dist(pose[3:], [-v for v in q])) <= 1e-6
    memberships = []
    for r in rows:
        entries = [("box", [r["box_x_m"], r["box_y_m"]])]
        if r["stage"] != "open":
            entries += [("plate", [r["plate_x_m"], r["plate_y_m"]]), ("apple_local", [r["apple_local_x_m"], r["apple_local_y_m"]])]
        memberships.append(dict(plot_id=r["plot_id"], stage=r["stage"], point_id=r["point_id"], outcome=r["outcome"],
            xy_in_supported_envelopes=all(inside(cm(p), cm(regions["objects"][name]["polygon"]["vertices"])) for name, p in entries),
            xy_in_selected_rectangles=all(inside(cm(p), cm(regions["objects"][name]["rectangle"]["vertices"])) for name, p in entries),
            membership_ignores_yaw=True))
    with (output / "HISTORY_MEMBERSHIP.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(memberships[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(memberships)
    checks = dict(history_rows="50/50", reported_point_count=36, outcome_counts=counts,
        operator_closing_report_references="6/6", operator_yaw_report_references="4/4",
        maximum_rectangle_checks="3/3", prior_failed_or_drop_cases_excluded="5/5", saved_initial_pose_readback_checks="36/36",
        scope="Input consistency, report references, polygon membership and rectangle optimization; not independent task-success measurements.")
    write(output / "REPORT_CHECKS.json", checks)
    print("REPORT_CHECKS " + json.dumps(checks), flush=True)
    return regions, rows


def configure_fonts():
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import font_manager
    selected = None
    for family in ("WenQuanYi Micro Hei", "Noto Sans CJK SC", "Noto Sans CJK JP", "Microsoft YaHei", "SimHei"):
        try:
            selected = font_manager.findfont(font_manager.FontProperties(family=family), fallback_to_default=False)
            break
        except ValueError:
            pass
    if selected is None:
        raise RuntimeError("A Chinese-capable font is required for the requested plots")
    family = font_manager.FontProperties(fname=selected).get_name()
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": family, "font.size": 10, "axes.unicode_minus": False, "pdf.fonttype": 42, "ps.fonttype": 42})
    return selected


def decorate(ax, name, points):
    p = np.asarray(points)
    span = np.maximum(p.max(0) - p.min(0), 1)
    ax.set_xlim(p[:, 0].min() - span[0] * .15, p[:, 0].max() + span[0] * .15)
    ax.set_ylim(p[:, 1].min() - span[1] * .15, p[:, 1].max() + span[1] * .15)
    ax.set_aspect("equal")
    ax.set_xlabel("\u5c40\u90e8 X\uff08\u5398\u7c73\uff09" if name == "apple_local" else "\u4e16\u754c X\uff08\u5398\u7c73\uff09")
    ax.set_ylabel("\u5c40\u90e8 Y\uff08\u5398\u7c73\uff09" if name == "apple_local" else "\u4e16\u754c Y\uff08\u5398\u7c73\uff09")
    ax.grid(alpha=.18)


def shared_legend(fig, axes, columns=3):
    handles = {}
    for ax in np.asarray(axes).ravel():
        for handle, label in zip(*ax.get_legend_handles_labels()):
            handles.setdefault(label, handle)
    fig.legend(list(handles.values()), list(handles), loc="lower center", ncol=columns, frameon=False, fontsize=9)


def native_vertices(native, name):
    entry = native[name]
    if "fixed_xy" in entry:
        return cm([entry["fixed_xy"]])
    c = np.asarray(entry["center_xy"])
    h = np.asarray(entry["half_range_xy"])
    return cm([c - h, c + [h[0], -h[1]], c + h, c + [-h[0], h[1]]])


def range_figure(regions, legacy, history=False, rows=None):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon
    fig, axes = plt.subplots(1, 3, figsize=(16.8, 6.7))
    fig.subplots_adjust(bottom=.24, top=.80, wspace=.32)
    for ax, name in zip(axes, ("box", "plate", "apple_local")):
        entry = regions["objects"][name]
        envelope, rect = cm(entry["polygon"]["vertices"]), cm(entry["rectangle"]["vertices"])
        proposal = cm(legacy["vr_proposal_v2"]["objects"][name]["candidate_rectangle"]["vertices"])
        ax.add_patch(Polygon(envelope, fc="#52a779", ec="#2e8153", alpha=.18, lw=2, label=LABELS["envelope"]))
        ax.add_patch(Polygon(rect, fc="none", ec="#75529e", hatch="//", lw=1.6, label=LABELS["rectangle"]))
        ax.add_patch(Polygon(proposal, fc="none", ec="#888", ls="--", lw=1.1, label=LABELS["proposal"]))
        if not history:
            previous = native_vertices(legacy["native"], name)
            if len(previous) == 1:
                ax.scatter(*previous[0], marker="o", s=130, facecolors="none", edgecolors="#2674b3", lw=2, label=LABELS["native_point"])
            else:
                ax.add_patch(Polygon(previous, fc="#4e9bd1", ec="#2674b3", ls=":", alpha=.35, lw=1.7, label=LABELS["native"]))
            ax.scatter(*cm(entry["nominal_xy"]), marker="*", s=100, c="#222", zorder=6, label=LABELS["nominal"])
            xr, yr = cm(entry["rectangle"]["x"]), cm(entry["rectangle"]["y"])
            ax.text(.03, .035, f"\u77e9\u5f62\uff1aX [{xr[0]:g},{xr[1]:g}]\uff1bY [{yr[0]:g},{yr[1]:g}] \u5398\u7c73",
                    transform=ax.transAxes, fontsize=8.5, bbox=dict(fc="white", ec="none", alpha=.8, pad=2))
        else:
            if name == "box":
                selected = [r for r in rows if r["stage"] == "open" and (r["point_id"] == "N0" or r["point_id"].startswith("box_"))]
            elif name == "apple_local":
                selected = [r for r in rows if r["stage"] == "extract" and (r["point_id"] == "N0" or r["point_id"].startswith("apple_"))]
            else:
                selected = [r for r in rows if r["stage"] == "extract" and (r["point_id"] == "N0" or r["point_id"].startswith(("plate_", "close_plate_")))]
            for r in selected:
                x, y = 100 * r[name + "_x_m"], 100 * r[name + "_y_m"]
                status = r["outcome"]
                style = {"operator_strict_pass": ("o", LABELS["pass"]), "operator_failed": ("x", LABELS["failed"]), "operator_drop_only": ("D", LABELS["drop"]), "not_reported": ("o", LABELS["unknown"])}[status]
                kwargs = dict(marker=style[0], s=52 if status != "not_reported" else 30, zorder=6, label=style[1])
                if status == "not_reported":
                    kwargs.update(facecolors="none", edgecolors=COLORS[status], alpha=.7)
                else:
                    kwargs.update(c=COLORS[status])
                ax.scatter(x, y, **kwargs)
                if status != "not_reported":
                    offset = (4, 6)
                    if name == "plate":
                        offset = (5, -13) if y >= 44 else (5, 6)
                        if r["point_id"] == "close_plate_edge_1": offset = (-8, -14)
                        if r["point_id"] == "plate_reach_xneg5_y31": offset = (-21, 7)
                        if r["point_id"] == "plate_right_y39": offset = (5, -13)
                    ax.annotate(r["plot_id"], (x, y), xytext=offset, textcoords="offset points", fontsize=8)
        area = entry["polygon"]["area_m2"] * 10000
        rarea = entry["rectangle"]["area_m2"] * 10000
        ax.set_title(f"{LABELS[name]}\n\u5305\u7edc {area:g} \u5e73\u65b9\u5398\u7c73\uff1b\u77e9\u5f62 {rarea:g} \u5e73\u65b9\u5398\u7c73", fontsize=11)
        decorate(ax, name, proposal)
    fig.suptitle("\u5386\u53f2\u5355\u53d8\u91cf\u6d4b\u8bd5\u70b9\uff1a\u901a\u8fc7\u3001\u672a\u901a\u8fc7\u3001\u629b\u843d\u4e0e\u672a\u53cd\u9988" if history else "Package Opening\uff1a\u672c\u8f6e\u652f\u6301\u5305\u7edc\u3001\u6700\u5927\u5185\u63a5\u77e9\u5f62\u4e0e\u539f\u4f4d\u7f6e\u5206\u5e03", fontsize=16)
    fig.text(.5, .115, "\u56fe\u4e2d\u7d22\u5f15\u5bf9\u5e94\u5386\u53f2 CSV \u7684 plot_id\uff1b\u8054\u5408\u5e03\u5c40\u53ca yaw \u5355\u5217\uff0c\u4e0d\u6df7\u4f5c\u5355\u53d8\u91cf\u70b9\u3002" if history else "\u5305\u7edc\u6765\u81ea\u6709\u9650\u4eba\u5de5\u53cd\u9988\uff1b\u5185\u63a5\u77e9\u5f62\u4e3a\u51e0\u4f55\u63a8\u5bfc\u3002\u539f\u5206\u5e03\u8bfb\u53d6\u81ea\u6d4b\u8bd5\u6e90\u7801\uff0c\u975e\u91c7\u6837\u7edf\u8ba1\u56fe\u3002", ha="center", fontsize=9)
    shared_legend(fig, axes, columns=4 if history else 3)
    return fig


def legacy_figure(regions, legacy):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon
    fig, axes = plt.subplots(1, 3, figsize=(16.8, 6.5))
    fig.subplots_adjust(bottom=.22, top=.8, wspace=.32)
    for ax, name in zip(axes, ("box", "plate", "apple_local")):
        old = cm(legacy["simulation_v1"]["objects"][name]["polygon"]["vertices"])
        proposal = cm(legacy["vr_proposal_v2"]["objects"][name]["candidate_rectangle"]["vertices"])
        final = cm(regions["objects"][name]["polygon"]["vertices"])
        rect = cm(regions["objects"][name]["rectangle"]["vertices"])
        ax.add_patch(Polygon(old, fc="#8fc4e1", ec="#367da5", alpha=.55, label=LABELS["v1"]))
        ax.add_patch(Polygon(proposal, fc="none", ec="#cc8a32", ls="--", lw=2, label=LABELS["proposal"]))
        ax.add_patch(Polygon(final, fc="none", ec="#2e8153", lw=2.3, label=LABELS["envelope"]))
        ax.add_patch(Polygon(rect, fc="none", ec="#75529e", lw=1.4, hatch="//", label=LABELS["rectangle"]))
        ax.set_title(LABELS[name])
        decorate(ax, name, proposal)
    fig.suptitle("\u65b9\u6848\u6cbf\u9769\uff1a\u65e7\u4eff\u771f\u533a\u57df \u2192 PR58 \u63a2\u7d22\u8303\u56f4 \u2192 \u672c\u8f6e\u9065\u64cd\u6536\u675f", fontsize=16)
    fig.text(.5, .12, "\u65e7 v1 \u4e3a\u6709\u9650\u4eff\u771f\u8bc1\u636e\uff1b\u672c\u8f6e\u4e3a\u4eba\u5de5\u9065\u64cd\u53cd\u9988\u3002\u4e24\u7c7b\u8bc1\u636e\u4fdd\u6301\u5206\u5f00\u3002", ha="center", fontsize=9)
    shared_legend(fig, axes, columns=2)
    return fig


def joint_figure(rows):
    import matplotlib.pyplot as plt
    keys = [("extract", "J1"), ("extract", "J2"), ("extract", "J3"), ("long", "N0"), ("long", "J1"), ("long", "close_long_reach"), ("long", "close_long_transfer")]
    lookup = {(r["stage"], r["point_id"]): r for r in rows}
    fig, axes = plt.subplots(2, 4, figsize=(16, 11.5))
    fig.subplots_adjust(bottom=.20, top=.84, hspace=.43, wspace=.25)
    for ax, key in zip(axes.ravel(), keys):
        r = lookup[key]
        b = cm([r["box_x_m"], r["box_y_m"]])
        p = cm([r["plate_x_m"], r["plate_y_m"]])
        a = b + cm([r["apple_local_x_m"], r["apple_local_y_m"]])
        color = COLORS[r["outcome"]]
        ax.plot([a[0], p[0]], [a[1], p[1]], ls="--", c=color, alpha=.75, lw=1.4)
        ax.scatter(*b, marker="s", s=130, facecolors="none", edgecolors="#986a40", lw=1.8, label="\u7bb1\u4f53\u6839\u4f4d\u7f6e")
        ax.scatter(*a, c="#bb4b3f", s=35, label="\u82f9\u679c\u8d77\u59cb\u6839\u4f4d\u7f6e", zorder=5)
        ax.scatter(*p, marker="o", s=110, facecolors="none", edgecolors="#357ba7", lw=2, label="\u76d8\u5b50\u6839\u4f4d\u7f6e")
        ax.annotate("\u76d8", p, xytext=(5, 6), textcoords="offset points", fontsize=9)
        ax.annotate("\u7bb1/\u82f9\u679c" if np.linalg.norm(a - b) < .01 else "\u7bb1", b, xytext=(5, -13), textcoords="offset points", fontsize=8)
        stage = "\u53d6\u653e" if r["stage"] == "extract" else "\u957f\u7a0b"
        status = LABELS["pass"] if r["outcome"] == "operator_strict_pass" else LABELS["failed"]
        ax.set_title(f"{stage} \xb7 {r['plot_id']} \xb7 {status}\n{r['point_id']}\n\u8d77\u59cb XY \u76f4\u7ebf\u8ddd\u79bb {np.linalg.norm(p-a):.1f} \u5398\u7c73", fontsize=9, color=color)
        ax.set(xlim=(-36, 10), ylim=(-44, 55), xlabel="\u4e16\u754c X\uff08\u5398\u7c73\uff09", ylabel="\u4e16\u754c Y\uff08\u5398\u7c73\uff09")
        ax.set_aspect("equal")
        ax.grid(alpha=.18)
    for ax in axes.ravel()[len(keys):]: ax.axis("off")
    fig.suptitle("\u8054\u5408\u5e03\u5c40\u5386\u53f2\uff1a\u65e7\u672a\u901a\u8fc7\u70b9\u4e0e\u672c\u8f6e\u957f\u7a0b\u901a\u8fc7\u70b9", fontsize=16)
    fig.text(.5, .095, "\u865a\u7ebf\u4ec5\u8fde\u63a5\u8d77\u59cb\u82f9\u679c\u4e0e\u76d8\u5b50\u6839\u4f4d\u7f6e\uff0c\u8868\u793a\u76f4\u7ebf\u8ddd\u79bb\uff0c\u4e0d\u662f\u8fd0\u52a8\u8f68\u8ff9\u3002\u539f J2/J3 \u4e0e\u65b0\u957f\u7a0b\u8054\u5408\u70b9\u4fdd\u7559\u4e0d\u540c ID\u3002", ha="center", fontsize=10)
    shared_legend(fig, axes, columns=3)
    return fig


def yaw_figure(rows):
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8))
    fig.subplots_adjust(bottom=.24, top=.72, wspace=.25)
    for ax, stage, prefix, title in ((axes[0], "open", "yaw_box_", "\u7bb1\u4f53\u4e16\u754c yaw\uff1a\u53cc\u624b\u5f00\u7bb1"), (axes[1], "extract", "yaw_apple_", "\u82f9\u679c\u76f8\u5bf9\u7bb1\u4f53 yaw\uff1a\u53f3\u624b\u53d6\u653e")):
        ax.plot([-30, 30], [0, 0], c="#aaa", lw=1)
        ax.scatter(0, 0, marker="*", c="#2674b3", s=120, label="\u539f\u914d\u7f6e\u4e0e N0\uff1a0 \u5ea6")
        selected = [r for r in rows if r["stage"] == stage and r["point_id"].startswith(prefix)]
        for r in selected:
            angle = r["box_yaw_deg"] if stage == "open" else r["apple_relative_yaw_deg"]
            ax.scatter(angle, 0, c=COLORS[r["outcome"]], s=100, label="N0 \u7aef\u70b9\uff1a\u4eba\u5de5\u4e25\u683c\u901a\u8fc7")
            ax.annotate(f"{angle:+g} \u5ea6\n{r['plot_id']}", (angle, 0), xytext=(0, 12), ha="center", textcoords="offset points", fontsize=11)
        ax.set(xlim=(-38, 38), ylim=(-.4, .6), yticks=[], xticks=[-30, -15, 0, 15, 30], xlabel="yaw\uff08\u5ea6\uff0c\u7ed5 +Z\uff1b\u4ece\u4e0a\u65b9\u770b\u6b63\u503c\u9006\u65f6\u9488\uff09", title=title)
        ax.grid(axis="x", alpha=.2)
    fig.suptitle("N0 \u5355\u53d8\u91cf yaw \u5feb\u6d4b\uff1a\xb130 \u5ea6\u7aef\u70b9\u901a\u8fc7", fontsize=16)
    fig.text(.5, .115, "\u4f4d\u7f6e\u4e0e\u539f\u751f\u9ad8\u5ea6\u4fdd\u6301 N0\uff1b\u5f00\u7bb1\u573a\u666f\u4e0d\u52a0\u8f7d\u82f9\u679c\u3002\u8fde\u7eed\u533a\u95f4\u3001XY\xd7yaw \u4e0e\u957f\u7a0b yaw \u7ec4\u5408\u672a\u7a77\u4e3e\u3002", ha="center", fontsize=10)
    shared_legend(fig, axes, columns=2)
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    default = Path(__file__).resolve().parents[2] / "docs/variation/evidence/package_vr_validated_v3"
    parser.add_argument("--data", type=Path, default=default)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    data = args.data.resolve()
    output = (args.output or data).resolve()
    output.mkdir(parents=True, exist_ok=True)
    regions, rows = verify(data, output)
    if args.verify_only:
        return
    os.environ.setdefault("MPLCONFIGDIR", str(output / ".mpl_cache"))
    font = configure_fonts()
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    legacy = load(data / "LEGACY_BASELINES.json")
    figures = [("01_RANGES_ZH.png", range_figure(regions, legacy)),
               ("02_TEST_HISTORY_ZH.png", range_figure(regions, legacy, history=True, rows=rows)),
               ("03_LEGACY_COMPARISON_ZH.png", legacy_figure(regions, legacy)),
               ("04_JOINT_HISTORY_ZH.png", joint_figure(rows)), ("05_YAW_QUICK_ZH.png", yaw_figure(rows))]
    with PdfPages(output / "PACKAGE_VR_REVIEW_ZH.pdf", metadata={"Title": "Package Opening VR range and history review", "Author": "Package Opening operator validation", "CreationDate": None, "ModDate": None}) as pdf:
        for name, fig in figures:
            fig.savefig(output / name, dpi=180, bbox_inches="tight")
            pdf.savefig(fig, bbox_inches="tight")
            plt.close(fig)
    write(output / "FIGURE_MANIFEST.json", dict(font_family="Chinese-capable system font", font_file_name=Path(font).name,
        pages=5, png_files=[name for name, _ in figures],
        input_sha256={name: hashlib.sha256((data / name).read_bytes()).hexdigest() for name in ("REGIONS.json", "VR_TEST_HISTORY.csv", "LEGACY_BASELINES.json", "OPERATOR_REPORTS.json")},
        scope="Chinese geometry and operator-history figures, not simulator renderings or recording certification."))
    print("CHINESE_REPORT_FIGURES 5/5", flush=True)


if __name__ == "__main__":
    main()
