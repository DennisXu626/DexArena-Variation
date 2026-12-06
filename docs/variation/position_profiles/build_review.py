"""Build the family's offline review page from its measured ledger, figures and action receipts."""
import argparse
import base64
import csv
import html
from io import BytesIO
import json
import os
from pathlib import Path
from urllib.parse import quote

from PIL import Image


def load(path):
    return json.loads(path.read_bytes())


def image_url(path, thumbnail=False):
    if not thumbnail:
        return "data:image/jpeg;base64," + base64.b64encode(path.read_bytes()).decode()
    with Image.open(path) as im:
        im.thumbnail((890, 600))
        out = BytesIO()
        im.convert("RGB").save(out, "WEBP", quality=82, method=4)
    return "data:image/webp;base64," + base64.b64encode(out.getvalue()).decode()


def table(headers, rows):
    return ("<table><thead><tr>" + "".join("<th>" + html.escape(h) + "</th>" for h in headers)
            + "</tr></thead><tbody>" + "".join("<tr>" + "".join("<td>" + v + "</td>" for v in r) + "</tr>"
                                               for r in rows) + "</tbody></table>")


def link(href, label):
    return f'<a href="{html.escape(href, quote=True)}">{html.escape(label)}</a>'


def action_gallery(directory, relative):
    recording = load(directory / "frames.json")
    if not recording["passed"]:
        raise ValueError("Rendered action differs from its headless receipt")
    galleries = []
    for index, (stage, camera) in enumerate(recording["cameras"].items()):
        pictures = []
        for frame in recording["frames"]:
            if frame["stage"] != stage:
                continue
            src = image_url(directory / frame["file"], thumbnail=True)
            title = f'{frame["event"].capitalize()} · step {frame["step"]}'
            href = relative + "/action-frames/" + frame["file"]
            pictures.append(f'<figure><a href="{html.escape(href, quote=True)}"><img src="{src}" '
                            f'alt="{html.escape(stage)} at {html.escape(title)}"></a>'
                            f'<figcaption>{html.escape(title)}</figcaption></figure>')
        if len(pictures) != 3:
            raise ValueError(f"Missing action frames for {stage}")
        galleries.append(f'<details class="film"{" open" if index == 0 else ""}><summary>'
                         f'{html.escape(stage)} <span>seed {camera["seed"]}</span></summary>'
                         f'<div class="filmframes">{"".join(pictures)}</div></details>')
    return "".join(galleries)


def joint_comparison(rows, stages):
    groups = {}
    for row in rows:
        if row["kind"] != "joint":
            continue
        key = row["name"]
        if row["request"] == {"component": "outer", "laptop_uv": [1, .5], "laptop_yaw_deg": 30}:
            key = "Outer laptop at 180 mm, centre Y, +30°"
        cell = (row["stage"], row["profile"])
        by_stage = groups.setdefault(key, {})
        if cell in by_stage:
            raise ValueError("Duplicate joint comparison cell: " + key)
        by_stage[cell] = row
    fields = []
    for case, values in groups.items():
        for stage, _, _ in stages:
            if not any(s == stage for s, _ in values):
                continue
            cells = [html.escape(case), html.escape(stage)]
            for profile in ("wide", "rectangular"):
                row = values.get((stage, profile))
                if row is None:
                    cells.append("—")
                    continue
                label = "Accepted" if row["accepted"] else "Refused · " + row["code"]
                cells.append(link("#sample=" + quote(row["id"], safe=""), label))
            fields.append(cells)
    return table(["Joint fixture", "Stage", "Wide", "Rectangular"], fields)


def build(family, root):
    evidence = root / "docs/variation/evidence" / (family + "_workspace") / "boundary-review"
    output = root / "docs/variation/position_profiles" / family / "verification/final"
    config = load(output / "presentation.json")
    summary = load(output / "summary.json")
    base = Path(os.path.relpath(output, evidence)).as_posix()
    esc = html.escape
    with (output / "points.csv").open(encoding="utf-8", newline="") as f:
        points = list(csv.DictReader(f))
    rows = []
    for r in points:
        item = dict(id=r["sample_id"], uid=r["uid"], stage=r["stage"], profile=r["profile"], name=r["case"],
                    kind=r["kind"], role=r["role"], seed=r["seed"], request=json.loads(r["request"]),
                    result=r["result"], accepted=r["accepted"] == "True", reason=r["reason"])
        if r.get("request_cup_rack_envelope_gap_m"):
            item["cupRackMm"] = 1000 * float(r["request_cup_rack_envelope_gap_m"])
        if item["accepted"]:
            for name, field in (("expected","expected_xy_m_yaw_deg"),("actual","actual_xy_m_yaw_deg"),
                                ("residuals","role_errors_xy_m_yaw_deg"),("edges","table_margins_m"),("gaps","pair_clearances_m"),("sampled","sampled_defaults")):
                item[name] = json.loads(r[field])
            item["minimum"] = r["required_pair_clearance_m"] + " m"
        else:
            item.update(wanted=r["expected_reason"], code=r["actual_reason"], rollback=r["rollback"] == "True")
        rows.append(item)
    stages = [(s, hand, text) for s, hand, text in config["stages"]]
    charts = []
    files = sorted((output / "figures").glob("*.png"))
    for s, _, _ in stages:
        for path in files:
            stage, mode, role, axis = path.stem.split("-")
            if stage == s:
                charts.append(dict(stage=stage,mode=mode,role=role,axis=axis.upper(),thumb=image_url(path, True),
                                   path=base+"/figures/"+path.name))
    if not charts or not rows:
        raise ValueError("Missing measured charts or ledger")
    pdf = output / "boundaries.pdf"
    if not pdf.is_file():
        raise FileNotFoundError(pdf)
    metrics = [(len(rows), "reset requests"), (summary["points"]["accept"], "expected accepts"),
               (summary["points"]["reject"], "expected refusals"), (summary["points"]["mismatch"], "mismatches")]
    action_rows = []
    for a in summary["actions"]:
        action_rows.append([esc(a["profile"]),link(base+"/"+a["file"],a["case"]),
                            esc(" → ".join(a["stages"])),esc(" / ".join(str(x) for x in a["first_steps"])),
                            f'{a["passed"]}/{len(a["stages"])}'])
    if family == "office":
        grid = load(output / "outer-grid.json")
        controls = table(["Heading", "Y (v)", "Frozen terminal", "First success", "Peak / final lid", "Hold removed"], [
            [f'{r["heading_deg"]:+d}°', str(r["v"]), "Success" if r["final_success"] else "Open",
             str(r["first_success"] or "—"),f'{r["peak_angle_deg"]:.1f}° / {r["final_angle_deg"]:.1f}°',
             ("Regression detected" if any(c["passed"] and c["point"] == [r["heading_deg"], r["v"]]
                                          for c in grid["hold_controls"]) else "—")] for r in grid["rows"]])
        detail_links = [("outer-grid.json","Ten-point receipt"),("r2/rectangular.json","Keyboard marker & camera frames")]
    else:
        tag = "guides" if family == "pipette" else "support"
        measurements = load(output / (tag+".json"))
        if family != "pipette":
            measurements += load(output/"second-transfer.json")
        if family == "furniture":
            measurements += load(output/"wing.json")
        control_rows = []
        for r in measurements:
            obs = r["observed"]
            xyz = obs["xyz_wxyz"][:3]
            control_rows.append([esc(r["profile"]),esc(r["case"]),str(r["donor_step"]),
                                 esc(", ".join(f"{v*1000:.1f}" for v in xyz)),
                                 ("Accepted" if r["accepted"] else "Refused"),
                                 ("—" if r["accepted"] else "Preserved" if r["receiver_unchanged"] else "Changed"),
                                 esc(r["reason"] or ("Exit at frame "+str(obs["first_guide_failure"])
                                                     if obs.get("first_guide_failure") is not None else "—"))])
        controls = table(["Profile","Measured case","Native success frame¹","Object XYZ (mm)","Transfer","Receiver on refusal","Observation"],
                         control_rows)
        controls += '<p class="caption">¹ Donor control frame at the attempted transfer. The full-action table gives the first success.</p>'
        detail_links = [(tag+".json","Measured fixtures"),("before-transfer.json","Same fixtures on previous source"),
                        ("tube-exit.json","Whole-action negative control") if family=="pipette" else ("second-transfer.json","Second-stage perturbations")]
    # Use the maintained family guide for the numerical domain table.
    domain_lines = [line.strip("|").split("|") for line in (output.parent.parent / "README.md").read_text().splitlines() if line.startswith("|")]
    domain_head = [x.strip() for x in domain_lines[0]]
    domain_rows = [[esc(x.strip().replace(chr(96), "")) for x in row] for row in domain_lines[2:]]
    if family == "furniture":
        detail_links.extend([("before-wing.json","Web-only comparison"),("wing.json","Moving wing, full collision footprint")])
    if family == "pipette":
        detail_links.append(("collision-guides.json","Collision envelope and strict clearances"))
    revisions = output.parent / "restore" / "summary.json"
    restore = load(revisions)
    revision_links = [(base + "/../restore/README.md", "Restore and transfer results"),
                      (base + "/../restore/rows.json", "Three-environment readbacks")]
    if family == "pipette":
        revision_links.append((base + "/../restore/parking.json", "Current pipette and tube at transfer"))
    if family in ("furniture", "nut_bolt"):
        revision_links.append((base + "/../restore/checkpoints.json", "Checkpoint and next-step controls"))
    revision_links.append((base + "/../restore/delivery-controls.json", "Point and page verification controls"))
    if family == "nut_bolt":
        revision_links.append((base + "/../restore/historical-sources.md", "Experiment notebook originals"))
    revision_links.extend([(base + "/../restore/parity.json", "Reset and hold by seed"),
                           (base + "/../restore/commands.json", "Current commands and versions")])
    review_table = table(["Check", "Observed result", "Measured on"], [
        [esc(text) for text in row] for row in restore["review_table"]
    ])
    substitutions = dict(REVISION_TABLE=review_table, REVISION=esc(restore["source"][:12]), RESTORE_COUNT=str(restore["three_scene_rows"]),
        REVISION_LINKS="".join(link(href, label) for href, label in revision_links), JOINTS=joint_comparison(rows, stages),DOMAINS=table(domain_head, domain_rows), NAME=esc(config["name"]),PR=str(config["pr"]),LEAD=esc(config["lead"]),ALT=esc(config["alt"]),
        OVERVIEW=image_url(output.parent.parent/"overview.png", True),
        FILMS=action_gallery(output/"action-frames",base),HERO=image_url(evidence/"range.jpg"),METRICS="".join(f'<div class="metric"><strong>{v}</strong><small>{t}</small></div>' for v,t in metrics),
        STAGES="".join(f'<article class="stage"><div class="stage-num">{esc(hand)}</div><h3>{esc(stage)}</h3><p>{esc(t)}</p></article>' for stage,hand,t in stages),
        WIDE=esc(config["wide"]),RECT=esc(config["rect"]),D=base,
        EXAMPLES="".join(f'<button class="textbtn example" data-query="{esc(name,quote=True)}">{esc(name)}</button>' for name in config["examples"]),
        CONTROL_TITLE=esc(config["control_title"]),CONTROL_INTRO=esc(config["control_intro"]),
        CONTROLS='<div class="panel scroll">'+controls+'</div><div class="links">'+
            "".join(link(base+"/"+f,l) for f,l in detail_links)+'</div>',
        LIMIT=esc(config["limit"]),ACTIONS=table(["Profile","Tape","Stage order","First success (step)","Terminal requirements"],action_rows),
        SHA=summary["source"][:12],COMMAND=esc("python -m tools.variation.position_profiles "+family+" wide overview --seed 17\n"+
            "python -m tools.variation.position_profiles.verify_boundaries "+family+" ./point-review\n"+
            "python -m tools.variation.position_profiles.replay "+family+" rectangular --case representative"),
        PAYLOAD=json.dumps(dict(rows=rows,charts=charts),separators=(",",":"),allow_nan=False).replace("<","\\u003c"))
    template = Path(__file__).with_name("review_template.html").read_text()
    for key, value in substitutions.items():
        template = template.replace("@@"+key+"@@", value)
    if "@@" in template:
        raise ValueError("Unresolved page field")
    (evidence/"index.html").write_text(template,encoding="utf-8",newline="\n")


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("family", choices=("furniture","office","pipette","nut_bolt"))
    args=p.parse_args()
    build(args.family,Path.cwd())
