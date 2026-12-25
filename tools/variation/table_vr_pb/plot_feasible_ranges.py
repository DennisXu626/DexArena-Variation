"""Plot the current operator-defined Table Cleaning VR feasible ranges."""

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = ROOT / "docs/variation/evidence/table_vr_pb"
RECTANGLES = ROOT / "docs/variation/evidence/table_vr_rectangle_v2/VR_RECTANGLES.json"
OUTPUT = EVIDENCE / "VR_FEASIBLE_RANGES_20261214.png"

WIDTH, HEIGHT = 1800, 1070
BG = (250, 249, 246)
INK = (38, 43, 47)
MUTED = (100, 107, 112)
GRID = (225, 226, 222)
PR = (104, 132, 153)
FORMAL = (42, 128, 88)
FORMAL_FILL = (214, 235, 220)
EDGE = (181, 87, 60)

REGULAR = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
SMALL = ImageFont.truetype(REGULAR, 14)
BODY = ImageFont.truetype(REGULAR, 17)
PANEL_TITLE = ImageFont.truetype(BOLD, 23)
TITLE = ImageFont.truetype(BOLD, 30)


def robot_view(point):
    x, y = point
    return -y, x


def plot_panel(draw, box, title, bounds, ranges, *, old_rectangles=(), marks=(), edge_x=None):
    left, top, right, bottom = box
    u_min, u_max, x_min, x_max = bounds

    def pixel(point):
        u, x = robot_view(point)
        px = left + (u - u_min) / (u_max - u_min) * (right - left)
        py = bottom - (x - x_min) / (x_max - x_min) * (bottom - top)
        return px, py

    draw.text((left, top - 36), title, font=PANEL_TITLE, fill=INK)
    draw.rectangle(box, outline=(180, 183, 181), width=2)
    for u in range((int(u_min) // 10) * 10, int(u_max) + 1, 10):
        px, _ = pixel((0, -u))
        draw.line((px, top, px, bottom), fill=GRID, width=1)
        draw.text((px - 10, bottom + 5), str(u), font=SMALL, fill=MUTED)
    for x in range((int(x_min) // 10) * 10, int(x_max) + 1, 10):
        _, py = pixel((x, 0))
        draw.line((left, py, right, py), fill=GRID, width=1)
        draw.text((left - 38, py - 8), str(x), font=SMALL, fill=MUTED)

    for rectangle in ranges:
        x0, x1, y0, y1 = rectangle
        corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        coords = [pixel(point) for point in corners]
        draw.polygon(coords, fill=FORMAL_FILL)
    for rectangle in old_rectangles:
        x0, x1, y0, y1 = rectangle
        corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        coords = [pixel(point) for point in corners]
        draw.line(coords + [coords[0]], fill=PR, width=2)
    for rectangle in ranges:
        x0, x1, y0, y1 = rectangle
        corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        coords = [pixel(point) for point in corners]
        draw.line(coords + [coords[0]], fill=FORMAL, width=3)
        # Labels follow the PR corner ordering in world XY. In robot view,
        # C2 is top-right, C3 top-left, C4 bottom-left and C1 bottom-right.
        labels = [("C1", corners[0], (8, 7)), ("C2", corners[1], (8, -20)),
                  ("C3", corners[2], (-31, -20)), ("C4", corners[3], (-31, 7))]
        for label, point, offset in labels:
            px, py = pixel(point)
            draw.ellipse((px - 5, py - 5, px + 5, py + 5), fill=FORMAL)
            draw.text((px + offset[0], py + offset[1]), label, font=SMALL, fill=INK)

    if edge_x is not None:
        ylo = min(rectangle[2] for rectangle in ranges)
        yhi = max(rectangle[3] for rectangle in ranges)
        start, end = pixel((edge_x, (ylo + yhi) / 2)), pixel((x_min, (ylo + yhi) / 2))
        draw.line((*start, *end), fill=EDGE, width=3)
        draw.line((start[0], top, start[0], bottom), fill=EDGE, width=2)
        draw.text((left + 9, top + 8), "桌面近边缘", font=SMALL, fill=EDGE)

    for point, label, color in marks:
        px, py = pixel(point)
        draw.ellipse((px - 7, py - 7, px + 7, py + 7), fill=color,
                     outline=BG, width=2)
        draw.text((px + 9, py - 10), label, font=SMALL, fill=INK)

    draw.text((left, bottom + 25), "横轴：机器人视角左 ← → 右（cm）", font=SMALL, fill=MUTED)


def main():
    regions = json.loads(RECTANGLES.read_text(encoding="utf-8"))["objects"]
    image = Image.new("RGB", (WIDTH, HEIGHT), BG)
    draw = ImageDraw.Draw(image)
    draw.text((70, 30), "Table Cleaning｜当前 VR 可行范围四角", font=TITLE, fill=INK)
    draw.text((72, 75), "状态：Long 综合边界测试通过　｜　机器人面向桌面：横轴右方 = 世界 −Y；纵轴上方 = 世界 +X。坐标单位 cm。",
              font=BODY, fill=MUTED)

    pan_pick = (-30, -1.5, -70, -47)
    pan_dump = (-42.5, -1.5, -70, -47)
    bin_dump = (-27.5, 5, -3.75, 13.75)
    debris_all = (-38.5, 2.5, -38, -12)

    p = regions["pan"]["candidate_rectangle"]
    b = regions["bin"]["candidate_rectangle"]
    old_debris = [regions[name]["candidate_rectangle"] for name in ("debris_1", "debris_2", "debris_3")]
    debris_old_rectangles = [
        (r["x"][0] * 100, r["x"][1] * 100, r["y"][0] * 100, r["y"][1] * 100)
        for r in old_debris
    ]

    plot_panel(draw, (105, 190, 845, 440), "簸箕 · Pick", (40, 82, -36, 7),
               [pan_pick], old_rectangles=[
                   (p["x"][0] * 100, p["x"][1] * 100, p["y"][0] * 100, p["y"][1] * 100)],
               marks=[((-1.5, -70), "C2 down", FORMAL), ((-1.5, -47), "C3 down", FORMAL),
                      ((-30, -47), "C4 leftdown", FORMAL)])
    plot_panel(draw, (955, 190, 1695, 440), "簸箕 · Dump", (40, 82, -46, 8),
               [pan_dump], old_rectangles=[
                   (p["x"][0] * 100, p["x"][1] * 100, p["y"][0] * 100, p["y"][1] * 100)],
               edge_x=-42.5)
    plot_panel(draw, (105, 565, 845, 815), "垃圾桶 · Dump", (-35, 10, -34, 13),
               [bin_dump], old_rectangles=[
                   (b["x"][0] * 100, b["x"][1] * 100, b["y"][0] * 100, b["y"][1] * 100)],
               marks=[((5, 13.75), "bin_c3_right", FORMAL),
                      ((-27.5, -3.75), "bin_c4_right → C1", FORMAL)])
    plot_panel(draw, (955, 565, 1695, 815), "碎屑 1、2、3 · Pick / Long 共用区域",
               (8, 42, -46, 8), [debris_all], old_rectangles=debris_old_rectangles,
               edge_x=-42.5,
               marks=[((2.5, -36), "C2 lower", FORMAL), ((2.5, -12), "C3 lower", FORMAL),
                      ((-38.5, -36), "Long debris 1 ✓", FORMAL),
                      ((-38.5, -24), "2 ✓", FORMAL), ((-38.5, -12), "3 ✓", FORMAL)])

    legend_y = 875
    items = [(PR, "PR 原始候选矩形"), (FORMAL_FILL, "本轮正式范围"),
             (FORMAL, "实测边界点 / Long 测试点"), (EDGE, "桌面边缘；碎屑保留 3 cm 净空")]
    x = 105
    for color, label in items:
        draw.rectangle((x, legend_y, x + 18, legend_y + 14), fill=color)
        draw.text((x + 26, legend_y - 4), label, font=SMALL, fill=INK)
        x += 385
    draw.text((105, 910),
              "碎屑区域 X 下界 = 桌沿 −42.5 cm + 1 cm 半尺寸 + 3 cm 净空 = −38.5 cm；碎屑中心距仍须 ≥3.5 cm。",
              font=BODY, fill=INK)
    draw.text((105, 945),
              "垃圾桶旧点名 bin_c4_right 实际定义新范围的 C1 角。范围内未逐点验证的位置仍需遥操确认。",
              font=BODY, fill=MUTED)
    image.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    main()
