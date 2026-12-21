"""Verify the Office preview resets and draw geometric envelopes without starting a simulator."""
import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from shutil import copyfile
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
from PIL import Image

from .office_entrypoints import compare, SEED
from .office_ordered_entries import BASE, HERE, LIVE, ROUTES, STAGES, require, verify_receipt
from ..rectangular_release import candidate_rectangles

VIEW = BASE / "docs/variation/evidence/office_workspace/boundary-review/preview"
GEOMETRY = HERE.parent / "native-geometry.json"
PREVIEW = LIVE.with_name("office_preview.json")
HISTORY = LIVE.with_name("office_approved.json")
STILLS = ("centre", "random", "edge")
TASKS = {"keyboard": "TypeKeys", "laptop": "OpenLaptop", "mouse": "ClickMouse"}
NAMES = {"keyboard": "键盘", "laptop": "笔记本", "mouse": "鼠标"}
COLORS = {"keyboard": "#10685c", "laptop": "#995010", "mouse": "#564495"}


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verify(view=VIEW):
    from importlib.util import module_from_spec, spec_from_file_location
    spec = spec_from_file_location("office_workspace", BASE / "tasks/office_desk/position_workspace.py")
    workspace = module_from_spec(spec)
    spec.loader.exec_module(workspace)
    history = read(HISTORY)
    runtime = workspace.validate_preview(read(PREVIEW), HISTORY.read_bytes())
    rects = runtime["rectangles_mm"]
    archive = view / "entry-cpu.zip"
    checks = []
    with ZipFile(archive) as z:
        for route in ROUTES:
            summary = json.loads(z.read(route + "/summary.json"))
            require(summary["passed"] and summary["backend"] == "physx_cpu"
                    and [x["stage"] for x in summary["receipts"]] == list(STAGES), "Reset batch differs")
            for receipt in summary["receipts"]:
                stage = receipt["stage"]
                payload = z.read(f"{route}/{route}-{stage}.json")
                require(receipt["route"] == route and receipt["returncode"] == 0
                        and receipt["sha256"] == sha256(payload).hexdigest(), "CPU receipt differs")
                record = json.loads(payload)
                checks.append(verify_receipt(record, "physx_cpu", route, stage, PREVIEW))
                probes = record["probes"]
                yaw = "keyboard_yaw_deg" if route == "registered" else "keyboard_yaw_offset_deg"
                require([p["field"] for p in probes[-3:]] == ["mouse_xy_m", yaw, "mouse_xy_m"]
                        and probes[-2]["value"] == 30.25, "Negative checks differ")
    raw = read(view / "resets.json")
    require(raw["registry_sha256"] == digest(PREVIEW) and raw["actions"] == 0 and raw["seed"] == SEED
            and raw["driver_sha256"] == digest(LIVE.with_name("office_preview_stills.py"))
            and raw["config"]["sim_backend"] == "physx_cpu" and set(raw["frames"]) == set(STILLS),
            "Preview camera input differs")
    for name in STILLS:
        row = raw["frames"][name]
        image, meta = view / (name + ".png"), view / (name + ".json")
        m = read(meta)
        require(m["step"] == 0 and m["backend"] == "physx_cpu"
                and m["calibration"]["expected"]["name"] == "position_still"
                and digest(image) == row["sha256"] == m["sha256"] and digest(meta) == row["metadata_sha256"],
                "Original image or calibration changed")
        with Image.open(image) as frame:
            require(frame.format == "PNG" and frame.size == (1024, 1024), "Wrong display frame")
            frame.verify()
        compare(row["physical_poses"], row["record"]["layout"], rects)
        if name != "random":
            request = row["options"]["profile_layout"]["0"]
            compare(row["physical_poses"], {k: [*request[k+"_xy_m"], request[k+"_yaw_deg"]] for k in rects}, rects)
    coarse = read(view / "coarse-maximum.json")
    pairs = {k: v["surface_lower_mm"] for k, v in coarse["geometry"]["pairs"].items()}
    require(coarse["feasible"] and len(pairs) == 3 and min(pairs.values()) >= 20, "Missing clearance bound")
    return dict(scope="Provisional rectangular resets only. No physical task votes.",
                original_mm=history["original_mm"], approved_counts=history["counts"],
                reviewed_mm=candidate_rectangles(history["original_mm"], history["approved"],
                                                  expected_counts=history["counts"]),
                preview_mm=rects, coarse_clearances_mm=pairs, registry_sha256=digest(PREVIEW),
                driver_sha256=digest(LIVE.with_name("office_entrypoints.py")), entry_archive_sha256=digest(archive),
                geometry_git_lf_sha256=sha256(GEOMETRY.read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
                coarse_sha256=digest(view / "coarse-maximum.json"),
                resets_sha256=digest(view / "resets.json"), rows=checks)


def curves(role):
    """Sampled device sweep and pitch-independent upper radius of the coarse articulated chain."""
    from scipy.spatial import ConvexHull
    from scipy.spatial.transform import Rotation

    def sweep(points, axis, centre, angles):
        axis = np.asarray(axis) / np.linalg.norm(axis)
        return np.vstack([Rotation.from_rotvec(axis*t).apply(points-centre)+centre for t in angles])

    def planar(points):
        xy = points[:, :2]
        return xy[ConvexHull(xy).vertices]

    native = read(GEOMETRY)["collision_solids"][role]
    frame = read(VIEW.parent.parent / "frames" / (TASKS[role]+".json"))
    offset = np.r_[frame["origin"][:2], 0.]
    targets = np.asarray(list(frame["controls"]["targets_xyz_m"].values())) - offset
    chain = np.vstack([frame["joints_xyz"], frame["tip"]])
    radius = np.linalg.norm(np.diff(chain, axis=0), axis=1).sum()
    if role == "laptop":
        hinge = np.asarray(native["hinge_frame"])
        pivot = hinge[:3, 3] - np.r_[native["root_xy"], 0.]
        arc = np.linspace(np.deg2rad(40.)+native["qpos_closed_rad"], native["qlimits_rad"][1], 101)
        panel = sweep(np.asarray(native["link_1"]), hinge[:3, 0], pivot, arc-native["qpos_rad"])
        solid = np.vstack([native["link_0"], panel])
        ref = frame["controls"]["lid"]
        targets = sweep(targets, np.asarray(ref["axis_world"])*frame["open_sign"],
                        np.asarray(ref["hinge_xyz_m"])-offset,
                        np.deg2rad(np.arange(40., 91.)-ref["angles_deg"][0]))
    else:
        solid = np.asarray(native["device"])
    yaw = np.deg2rad(np.arange(-30., 31.))
    xy = planar(solid)
    footprint = planar(sweep(np.column_stack((xy, np.zeros(len(xy)))),
                             [0., 0., 1.], np.zeros(3), yaw))
    relative = sweep(targets, [0., 0., 1.], np.zeros(3), yaw) - chain[0]
    y = np.linspace(*{"keyboard": (.365, .855), "laptop": (-.365, .083), "mouse": (-.915, -.487)}[role], 200)
    available = radius**2 - relative[:, 2]**2 - (relative[:, 1] + y[:, None])**2
    x = (np.sqrt(np.maximum(available, 0.)) - relative[:, 0]).min(axis=1)
    return 1000*footprint, 1000*np.column_stack([x, y])


def plot(rects, physical):
    from scipy.spatial import ConvexHull
    # From the robot, +Y points left and +X points away.
    def screen(x, y):
        return 605-.49*y, 298-.49*x

    def line(points):
        return " ".join("%.2f,%.2f" % screen(*point) for point in points)

    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1210 549" font-family="sans-serif" font-size="19">',
           '<title>中心矩形、碰撞体扫掠外轮廓与机械臂粗筛伸距上限，世界坐标毫米</title>',
           '<rect width="1210" height="549" rx="14" fill="#f7f9fb"/>']
    for y in range(-1000, 1001, 200):
        u = screen(0, y)[0]
        svg.append(f'<path d="M{u} 25V509" stroke="#dbe3e9"/><text x="{u}" y="535" text-anchor="middle" fill="#526476">{y}</text>')
    for x in range(-400, 501, 100):
        v = screen(x, 0)[1]
        svg.append(f'<path d="M70 {v}H1160" stroke="#dbe3e9"/><text x="57" y="{v+6}" text-anchor="end" fill="#526476">{x}</text>')
    svg.append('<text x="20" y="29">+X</text><text x="25" y="535">+Y</text>')
    for role, (footprint, reach) in physical.items():
        x, y, u, v = rects[role]
        ink = COLORS[role]
        corners = np.asarray(list(product([x, u], [y, v])))
        cloud = (footprint[:, None, :]+corners).reshape(-1, 2)
        hull = cloud[ConvexHull(cloud).vertices]
        a, b = screen(u, v)
        w, h = .49*(v-y), .49*(u-x)
        svg += [f'<polygon points="{line(hull)}" fill="{ink}" fill-opacity=".07" stroke="{ink}" stroke-width="2"/>',
                f'<polyline points="{line(reach)}" fill="none" stroke="{ink}" stroke-width="3" stroke-dasharray="8 6"/>',
                f'<rect x="{a}" y="{b}" width="{w}" height="{h}" fill="{ink}" rx="1"/>',
                f'<text x="{a+w/2}" y="{b+h/2+8}" font-size="23" fill="white" text-anchor="middle">{NAMES[role]}</text>']
    return "\n".join([*svg, "</svg>\n"])


def build(source):
    VIEW.mkdir(exist_ok=True, parents=True)
    with ZipFile(VIEW / "entry-cpu.zip", "x", ZIP_DEFLATED) as z:
        for route in ROUTES:
            for file in sorted((source / route).glob("*.json")):
                z.write(file, f"{route}/{file.name}")
    for name in (*[s+t for s in STILLS for t in (".png", ".json")], "resets.json"):
        copyfile(source / "stills" / name, VIEW / name)
    copyfile(HERE / "coarse-maximum.json", VIEW / "coarse-maximum.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="New CPU capture to archive once")
    parser.add_argument("--write", action="store_true", help="Regenerate summary and diagrams")
    args = parser.parse_args()
    if args.source:
        build(args.source)
    report = verify()
    if args.write:
        physical = {role: curves(role) for role in TASKS}
        for label in ("original", "preview"):
            (VIEW / (label+".svg")).write_bytes(plot(report[label+"_mm"], physical).encode())
        (VIEW / "review.json").write_bytes((json.dumps(report, indent=2, allow_nan=False)+"\n").encode())
    require(read(VIEW / "review.json") == report, "Stale Office preview summary")
    print(len(report["rows"]), "reset receipts and", len(STILLS), "original frames checked")
