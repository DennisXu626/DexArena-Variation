"""Draw separated robot-view maps of the recorded Table Cleaning VR points."""

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = ROOT / "docs/variation/evidence/table_vr_pb"
RECTANGLES = ROOT / "docs/variation/evidence/table_vr_rectangle_v2/VR_RECTANGLES.json"
OUTPUT = EVIDENCE / "VR_FEEDBACK_MAP.png"

WIDTH, HEIGHT = 1800, 1270
BACKGROUND = (250, 249, 246)
INK = (38, 43, 47)
MUTED = (102, 109, 114)
GRID = (224, 225, 221)
PR_LINE = (102, 132, 154)
PASS = (35, 128, 87)
FAIL = (190, 65, 59)
EDGE = (197, 132, 35)
REPORTED = (218, 238, 222)

FONT_PATH = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
BOLD_PATH = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"


def font(size, bold=False):
    return ImageFont.truetype(BOLD_PATH if bold else FONT_PATH, size)


SMALL = font(14)
BODY = font(17)
PANEL_TITLE = font(22, bold=True)
TITLE = font(30, bold=True)


def robot_view(xy_world):
    """The robot faces world +X, and its right side is world -Y."""
    x_world, y_world = xy_world
    return -y_world, x_world


def panel(draw, box, title, object_name, points, world_bounds, *, reported_edge=False,
          dashed_envelope=True):
    left, top, right, bottom = box
    u_min, u_max, v_min, v_max = world_bounds

    def pixel(xy_world):
        u, v = robot_view(xy_world)
        px = left + (u - u_min) / (u_max - u_min) * (right - left)
        py = bottom - (v - v_min) / (v_max - v_min) * (bottom - top)
        return px, py

    draw.text((left, top - 34), title, font=PANEL_TITLE, fill=INK)
    draw.rectangle(box, outline=(178, 181, 180), width=2)

    first_u = (int(u_min) // 10) * 10
    for u in range(first_u, int(u_max) + 1, 10):
        px, _ = pixel((0, -u))
        draw.line((px, top, px, bottom), fill=GRID, width=1)
        draw.text((px - 10, bottom + 4), str(u), font=SMALL, fill=MUTED)
    first_v = (int(v_min) // 10) * 10
    for v in range(first_v, int(v_max) + 1, 10):
        _, py = pixel((v, 0))
        draw.line((left, py, right, py), fill=GRID, width=1)
        draw.text((left - 35, py - 8), str(v), font=SMALL, fill=MUTED)

    rectangle = object_name
    x_lo, x_hi = rectangle["x"]
    y_lo, y_hi = rectangle["y"]
    corners = [(x_lo, y_lo), (x_hi, y_lo), (x_hi, y_hi), (x_lo, y_hi)]
    corner_pixels = [pixel(point) for point in corners]
    draw.line(corner_pixels + [corner_pixels[0]], fill=PR_LINE, width=2)

    if reported_edge:
        # Convert the work-table near edge to world X. The operator reported
        # reaching this edge along X for all three debris objects.
        x_edge = -42.5
        edge_band = [(x_edge, y_lo), (x_lo, y_lo), (x_lo, y_hi), (x_edge, y_hi)]
        band_pixels = [pixel(point) for point in edge_band]
        draw.polygon(band_pixels, fill=REPORTED)
        draw.line(band_pixels + [band_pixels[0]], fill=(119, 166, 132), width=2)
        mid_y = (y_lo + y_hi) / 2
        p_start, p_end = pixel((x_lo, mid_y)), pixel((x_edge, mid_y))
        draw.line((*p_start, *p_end), fill=PASS, width=3)
        if p_end[1] >= p_start[1]:
            tip = [(p_end[0], p_end[1]), (p_end[0] - 7, p_end[1] - 12),
                   (p_end[0] + 7, p_end[1] - 12)]
        else:
            tip = [(p_end[0], p_end[1]), (p_end[0] - 7, p_end[1] + 12),
                   (p_end[0] + 7, p_end[1] + 12)]
        draw.polygon(tip, fill=PASS)
        draw.text((left + 8, top + 7), "现场报告：沿 X 到桌边可操作", font=SMALL, fill=PASS)

    passing = [item["xy"] for item in points if item["status"] == "pass"]
    if dashed_envelope and len(passing) > 1:
        us, vs = zip(*(robot_view(point) for point in passing))
        # Convert robot-view bounds back to world coordinates before plotting.
        envelope = [(max(vs), -max(us)), (max(vs), -min(us)),
                    (min(vs), -min(us)), (min(vs), -max(us))]
        pixels = [pixel(point) for point in envelope]
        for start, end in zip(pixels, pixels[1:] + pixels[:1]):
            dx, dy = end[0] - start[0], end[1] - start[1]
            length = max(1, int((dx * dx + dy * dy) ** 0.5))
            for offset in range(0, length, 15):
                stop = min(offset + 8, length)
                p1 = (start[0] + dx * offset / length, start[1] + dy * offset / length)
                p2 = (start[0] + dx * stop / length, start[1] + dy * stop / length)
                draw.line((*p1, *p2), fill=PASS, width=3)

    for point in points:
        px, py = pixel(point["xy"])
        color = {"pass": PASS, "fail": FAIL, "edge": EDGE}[point["status"]]
        radius = 7 if point.get("original") else 8
        draw.ellipse((px - radius, py - radius, px + radius, py + radius),
                     fill=color, outline=BACKGROUND, width=2)
        if point.get("label"):
            draw.text((px + 9, py - 10), point["label"], font=SMALL, fill=INK)

    draw.text((left, bottom + 24), "水平：机器人视角左 ← → 右（cm）", font=SMALL, fill=MUTED)


def main():
    image = Image.new("RGB", (WIDTH, HEIGHT), BACKGROUND)
    draw = ImageDraw.Draw(image)
    draw.text((70, 30), "Table Cleaning｜VR 实测位置范围", font=TITLE, fill=INK)
    draw.text((72, 75), "按机器人面向桌面的方向绘制。横轴右方 = 世界 −Y；纵轴远离机器人 = 世界 +X。",
              font=BODY, fill=MUTED)

    rectangles = json.loads(RECTANGLES.read_text(encoding="utf-8"))["objects"]
    pan_pick = [
        {"xy": (-26.5, -70), "status": "pass", "label": "原 C1", "original": True},
        {"xy": (3.5, -70), "status": "fail", "label": "原 C2", "original": True},
        {"xy": (3.5, -47), "status": "fail", "label": "原 C3", "original": True},
        {"xy": (-26.5, -47), "status": "pass", "label": "原 C4", "original": True},
        {"xy": (-1.5, -70), "status": "pass", "label": "C2 down"},
        {"xy": (-1.5, -47), "status": "pass", "label": "C3 down"},
        {"xy": (-30, -75), "status": "pass", "label": "C1 rightdown"},
        {"xy": (-30, -47), "status": "pass", "label": "C4 leftdown"},
    ]
    pan_dump = [
        {"xy": (-26.5, -70), "status": "pass", "label": "原 C1", "original": True},
        {"xy": (3.5, -70), "status": "edge", "label": "原 C2", "original": True},
        {"xy": (3.5, -47), "status": "pass", "label": "原 C3", "original": True},
        {"xy": (-26.5, -47), "status": "pass", "label": "原 C4", "original": True},
        {"xy": (-1.5, -70), "status": "pass", "label": "C2 down"},
    ]
    bin_dump = [
        {"xy": (-27.5, 2), "status": "pass", "label": "原 C1", "original": True},
        {"xy": (5, 2), "status": "pass", "label": "原 C2", "original": True},
        {"xy": (5, 30), "status": "edge", "label": "原 C3", "original": True},
        {"xy": (-27.5, 30), "status": "edge", "label": "原 C4", "original": True},
        {"xy": (5, 13.75), "status": "pass", "label": "C3 right"},
        {"xy": (-27.5, -3.75), "status": "pass", "label": "C4 right"},
    ]
    debris = {
        "debris_1": [(-35, -38, "C1"), (-10.6, -38, "C2"),
                     (-10.6, -32, "C3"), (-35, -32, "C4")],
        "debris_2": [(-7.5, -36, "C1"), (7.5, -36, "C2"),
                     (7.5, -12, "C3"), (-7.5, -12, "C4"),
                     (2.5, -36, "C2 lower"), (2.5, -12, "C3 lower")],
        "debris_3": [(-26, -29, "C1"), (-12, -29, "C2"),
                     (-12, -15, "C3"), (-26, -15, "C4")],
    }
    debris_points = {}
    for name, entries in debris.items():
        debris_points[name] = [
            {"xy": (x, y), "status": "pass", "label": label,
             "original": "lower" not in label}
            for x, y, label in entries
        ]
        if name == "debris_2":
            debris_points[name][1]["status"] = "edge"
            debris_points[name][2]["status"] = "edge"

    panels = [
        ((105, 190, 845, 430), "簸箕 · Pick", "pan", pan_pick, (40, 82, -38, 8), False),
        ((955, 190, 1695, 430), "簸箕 · Dump", "pan", pan_dump, (40, 82, -38, 8), False),
        ((105, 545, 845, 785), "垃圾桶 · Dump", "bin", bin_dump, (-35, 10, -32, 10), False),
        ((955, 545, 1695, 785), "碎屑 1 · Pick", "debris_1", debris_points["debris_1"],
         (28, 43, -46, 5), True),
        ((105, 900, 845, 1140), "碎屑 2 · Pick", "debris_2", debris_points["debris_2"],
         (8, 40, -46, 10), True),
        ((955, 900, 1695, 1140), "碎屑 3 · Pick", "debris_3", debris_points["debris_3"],
         (10, 34, -46, 5), True),
    ]
    for box, title, name, points, bounds, reaches_edge in panels:
        candidate = rectangles[name]["candidate_rectangle"]
        rect_cm = {axis: [value * 100 for value in candidate[axis]] for axis in ("x", "y")}
        panel(draw, box, title, rect_cm, points, bounds, reported_edge=reaches_edge)

    legend_y = 1197
    legend = [(PR_LINE, "PR 原始候选范围"), (PASS, "VR 通过点"),
              (FAIL, "VR 失败点"), (EDGE, "边界/勉强点"),
              ((119, 166, 132), "已报告的桌边方向延伸"), (PASS, "通过点包络虚线")]
    x = 105
    for color, label in legend:
        draw.rectangle((x, legend_y, x + 17, legend_y + 13), fill=color)
        draw.text((x + 24, legend_y - 3), label, font=SMALL, fill=INK)
        x += 260
    draw.text((105, 1230),
              "绿色虚线表示成功样本点的包络，不代表包络内每个位置都经过测试。桌边延伸依据操作者反馈，未枚举所有 XY 组合。",
              font=SMALL, fill=MUTED)
    image.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    main()
