"""Plot the operator-reported Juice VR boundary samples from 2026-12-14."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Rectangle


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "docs/variation/evidence/juice_vr_rectangle_v2/VR_FEEDBACK_20261214.png"
OLD = "#718096"
PASSED = "#16856b"
PROPOSED = "#d97706"
FAILED = "#c2413b"


def plot():
    figure, axes = plt.subplots(2, 2, figsize=(13, 10), layout="constrained")

    fridge_old = [(-4, 12), (16, 12), (16, 38), (-4, 38)]
    fridge_new = [(-4, 12), (16, -0.5), (16, 50.5), (-4, 38)]
    fridge_axis = axes[0, 0]
    fridge_axis.add_patch(Polygon(fridge_old, closed=True, fill=False,
                                  edgecolor=OLD, linestyle=":", linewidth=1.8,
                                  label="PR 60 candidate"))
    fridge_axis.add_patch(Polygon(fridge_new, closed=True, fill=False,
                                  edgecolor=PASSED, linewidth=2,
                                  label="Operator reported boundary samples"))
    for number, (old, new) in enumerate(zip(fridge_old, fridge_new), 1):
        fridge_axis.scatter(*old, color=OLD, s=28)
        fridge_axis.annotate(f"C{number} old", old, xytext=(4, -12),
                             textcoords="offset points", color=OLD, fontsize=8)
        fridge_axis.scatter(*new, color=PASSED, s=34)
        fridge_axis.annotate(f"C{number} updated", new, xytext=(4, 5),
                             textcoords="offset points", color=PASSED, fontsize=8)
    fridge_axis.set_title("Fridge · reported outward shift at C2/C3")

    blender_axis = axes[0, 1]
    blender = [(-32, -37), (2, -37), (2, -16), (-32, -16)]
    blender_axis.add_patch(Polygon(blender, closed=True, fill=False,
                                   edgecolor=OLD, linestyle=":", linewidth=1.8,
                                   label="PR 60 candidate bounds"))
    for number, point in enumerate(blender, 1):
        if number == 1:
            blender_axis.scatter(*point, marker="x", color=FAILED, s=90,
                                 linewidth=2, label="C1 interpenetration reported")
            shifted = (-32, -32)
            blender_axis.annotate("", xy=shifted, xytext=point,
                                  arrowprops={"arrowstyle": "->", "color": PROPOSED, "lw": 2})
            blender_axis.scatter(*shifted, marker="o", facecolors="none",
                                 edgecolors=PROPOSED, s=85, linewidth=2,
                                 label="C1 moved left 5 cm, retest pending")
            blender_axis.annotate("proposed C1", shifted, xytext=(5, 5),
                                  textcoords="offset points", color=PROPOSED, fontsize=8)
        else:
            blender_axis.scatter(*point, color=PASSED, s=40,
                                 label="Other reported pass points" if number == 2 else None)
        blender_axis.annotate(f"C{number}", point, xytext=(4, -12),
                              textcoords="offset points", fontsize=8)
    blender_axis.set_title("Blender · C1 adjustment awaits retest")

    lid_old = [(-35, -80), (-7, -80), (-7, -53), (-35, -53)]
    lid_new = [(-35, -85.7), (-7, -85.7), (-1.3, -53), (-35, -53)]
    lid_axis = axes[1, 0]
    lid_axis.add_patch(Polygon(lid_old, closed=True, fill=False, edgecolor=OLD,
                               linestyle=":", linewidth=1.8, label="PR 60 candidate"))
    lid_axis.add_patch(Polygon(lid_new, closed=True, fill=False,
                               edgecolor=PASSED, linewidth=2,
                               label="Feedback boundary samples"))
    for number, (old, new) in enumerate(zip(lid_old, lid_new), 1):
        lid_axis.scatter(*old, color=OLD, s=25)
        lid_axis.annotate(f"C{number} old", old, xytext=(4, -12),
                          textcoords="offset points", color=OLD, fontsize=8)
        lid_axis.scatter(*new, color=PASSED, s=32)
        lid_axis.annotate(f"C{number} updated", new, xytext=(4, 5),
                          textcoords="offset points", color=PASSED, fontsize=8)
    lid_axis.set_title("Loose lid · half-width extensions reported usable")

    apple_axis = axes[1, 1]
    apple_axis.add_patch(Rectangle((-12, -10.5), 18, 21, fill=False,
                                   edgecolor=OLD, linestyle=":", linewidth=1.8,
                                   label="PR 60 candidate"))
    apple_axis.add_patch(Rectangle((-12, -3.5), 11, 7, fill=True,
                                   facecolor=PASSED, alpha=.12,
                                   edgecolor=PASSED, linewidth=2,
                                   label="Updated local envelope from four reported corners"))
    apple_old = [(-12, -10.5), (6, -10.5), (6, 10.5), (-12, 10.5)]
    apple_new = [(-12, -3.5), (-1, -3.5), (-1, 3.5), (-12, 3.5)]
    for number, (old, new) in enumerate(zip(apple_old, apple_new), 1):
        apple_axis.scatter(*old, color=OLD, s=24)
        apple_axis.annotate(f"C{number} old", old, xytext=(4, -12),
                            textcoords="offset points", color=OLD, fontsize=8)
        apple_axis.scatter(*new, color=PASSED, s=32)
        apple_axis.annotate(f"C{number} updated", new, xytext=(4, 5),
                            textcoords="offset points", color=PASSED, fontsize=8)
    apple_axis.set_title("Apple · fridge-local range after 7 cm corner trims")

    for axis in axes.flat:
        axis.set_xlabel("X (cm)")
        axis.set_ylabel("Y (cm)")
        axis.grid(alpha=.2)
        axis.set_aspect("equal", adjustable="box")
        axis.legend(fontsize=8, loc="best")
    apple_axis.set_xlabel("Fridge-local X (cm)")
    apple_axis.set_ylabel("Fridge-local Y (cm)")
    figure.suptitle(
        "Juice Preparation · 2026-12-14 operator feedback\n"
        "Single-task boundary samples; blender C1 corrected point awaits retest",
        fontsize=14,
        fontweight="bold",
    )
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(OUTPUT, dpi=160)
    plt.close(figure)
    print(OUTPUT)


if __name__ == "__main__":
    plot()
