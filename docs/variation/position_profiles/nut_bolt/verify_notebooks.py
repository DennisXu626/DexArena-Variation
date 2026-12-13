"""Verify the Nut notebook citations and supplied archive using only the Python standard library."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import posixpath
import re
from zipfile import ZipFile


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def citations(root, index, directory):
    by_path = defaultdict(Counter)
    expected = {"resume-20261204.md": (67, 67), "inward/contact-review.md": (33, 32)}
    require(set(index["notebooks"]) == expected.keys(), "historical notebook set")
    for name, (total, available) in expected.items():
        note = index["notebooks"][name]
        document = root / "docs/variation/evidence/nut" / name
        require(document == root / note["document"], name + " source path")
        refs = re.findall(r'\]\(([^)\s]+)#(file-[0-9a-f]{12}) "([^"]+)"\)', document.read_text(encoding="utf-8"))
        targets = set()
        for link, anchor, original in refs:
            require((document.parent / link).resolve() == directory / "historical-sources.md", name + " index link")
            path = posixpath.normpath(posixpath.join("nut", posixpath.dirname(name), original))
            expected_anchor = "file-" + digest(path.encode())[:12]
            require(anchor == expected_anchor == index["rows"][path]["anchor"], name + " citation " + original)
            targets.add(path)
            by_path[path][name] += 1
        present = sum(index["rows"][key]["available"] for key in targets)
        require(len(refs) == note["references"] and len(targets) == note["unique"] == total
                and present == note["available"] == available, name + " citation coverage")
    require(dict(by_path) == {k: v["mentions"] for k, v in index["rows"].items()}, "notebook citation inventory")


def source_manifests(root, documents, comparisons):
    require(set(comparisons) == {"published-boundaries", "packet-boundaries", "packet-resume-audit"},
            "historical manifest set")
    results = {}
    for version, receipt in comparisons.items():
        name = receipt["location"]
        raw = (root / name).read_bytes() if version == "published-boundaries" else documents[name]
        source = json.loads(raw)
        declared = source["sources"]
        overlapping = declared.keys() & documents.keys()
        require(len(declared) == receipt["claims"] and len(declared) - len(overlapping) == receipt["absent_from_packet"]
                and overlapping == receipt["overlapping"].keys() and source.get("checked_utc") == receipt["checked_utc"],
                version + " coverage")
        matched = 0
        for key in overlapping:
            supplied = digest(documents[key])
            equal = declared[key] == supplied
            require(receipt["overlapping"][key] == {"recorded": declared[key], "supplied": supplied, "equal": equal},
                    version + " digest comparison " + key)
            matched += equal
        results[version] = {"matched": matched, "compared": len(overlapping)}
    return results


def verify(root, directory, archive=None):
    index = json.loads((directory / "historical-sources.json").read_bytes())
    citations(root, index, directory)
    packet = index["packet"]
    archive = archive or directory / packet["file"]
    require(archive.stat().st_size == packet["bytes"] and digest(archive.read_bytes()) == packet["sha256"],
            "original notebook ZIP")
    rows = index["rows"]
    available = {key for key, row in rows.items() if row["available"]}
    absent = set(rows) - available
    require(len(rows) == index["targets"] == 95 and len(available) == index["available"] == 94 and
            absent == set(index["missing"]) == {"nut/inward/server3-seat-regrasp-20261205/slurm-accounting.txt"},
            "notebook packet coverage")
    documents = {}
    prior_counts = Counter()
    guide = (directory / "historical-sources.md").read_text(encoding="utf-8")
    with ZipFile(archive) as bundle:
        prefix = packet["member_prefix"] + "/"
        names = [member.filename for member in bundle.infolist() if not member.is_dir()]
        require(len(names) == len(available) and set(names) == {prefix + path for path in available},
                "notebook ZIP members")
        for path, row in rows.items():
            anchor = f'<a id="{row["anchor"]}"></a>`{path}`'
            require(guide.count(anchor) == 1, "notebook guide anchor " + path)
            if not row["available"]:
                require("open_file" not in row and "sha256" not in row, "missing accounting original")
                continue
            data = bundle.read(prefix + path)
            documents[path] = data
            require(len(data) == row["bytes"] and digest(data) == row["sha256"], "archive member " + path)
            target = (root / row["open_file"]).resolve()
            require(target.is_relative_to(root) and target.is_file(), "review file " + path)
            line = next(line for line in guide.splitlines() if anchor in line)
            link = re.search(r'\[Open file\]\(([^)]+)\)', line)
            require(link and (directory / link[1]).resolve() == target, "individual file link " + path)
            visible = target.read_bytes()
            if Path(path).suffix in (".zip", ".png"):
                require(visible == data, "binary file " + path)
            else:
                require(visible.replace(b"\r\n", b"\n") == data.replace(b"\r\n", b"\n"), "text file " + path)
            prior = row.get("published_comparison")
            if prior is None:
                prior_counts["new path"] += 1
            else:
                location = (root / prior["path"]).resolve()
                require(location.is_relative_to(root), "published path " + path)
                current = location.read_bytes()
                lf = current.replace(b"\r\n", b"\n")
                versions = (current, lf, lf.replace(b"\n", b"\r\n")) if row["text"] else (current,)
                original = next((value for value in versions if digest(value) == prior["sha256"]), None)
                require(original is not None and prior["revision"] == index["previous_delivery"], "published file " + path)
                relation = "different content"
                if original == data:
                    relation = "exact"
                elif row["text"] and original.replace(b"\r\n", b"\n") == data.replace(b"\r\n", b"\n"):
                    relation = "line endings"
                require(prior["relation"] == relation, "published comparison " + path)
                prior_counts[relation] += 1
    require(prior_counts == index["prior_file_comparisons"], "published comparison counts")
    manifests = source_manifests(root, documents, index["manifests"])
    inner = index["nested_archive"]
    descriptor = json.loads(documents["review/nut-axis004-cold/originals.json"])
    content = documents[inner["path"]]
    require(descriptor["sha256"] == digest(content), "northwest archive digest")
    with ZipFile(BytesIO(content)) as nested:
        sums = json.loads(nested.read(inner["hash_manifest"]))
        require(len(nested.namelist()) == len(sums) + 1 and
                set(nested.namelist()) == set(sums) | {inner["hash_manifest"]}, "northwest archive members")
        require(len(sums) == inner["verified_payloads"] == descriptor["entries"], "northwest original count")
        for name, expected in sums.items():
            require(digest(nested.read(name)) == expected, "northwest original " + name)
    batch = index["seat_regrasp"]
    readback = json.loads(documents[batch["path"]])
    jobs = Counter(case["job"] for case in readback["complete"])
    require(jobs == batch["case_counts_by_job"] == {"157178": 2, "157179": 2} and
            len(readback["pending"]) == batch["pending"] == 0, "seat-regrasp stage readback")
    stages = {}
    for stage in ("PickBolt", "SeatNut"):
        slots = [value for case in readback["complete"] for value in case["stages"][stage]["first_native"]]
        require(len(slots) == 8 and all(value is None or type(value) is int and value >= 0 for value in slots),
                "seat-regrasp stage slots " + stage)
        stages[stage] = {"native_success": sum(value is not None for value in slots), "total": len(slots)}
    require(stages == batch["slots_by_stage"], "seat-regrasp native outcomes")
    return {"members": len(available), "distinct_citations": len(rows), "missing": sorted(absent),
            "nested_payloads": len(sums), "reference_manifests": manifests, "seat_regrasp_cases": sum(jobs.values()),
            "seat_regrasp_slots": stages}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Check an external copy of the original ZIP")
    args = parser.parse_args()
    file = Path(__file__).resolve()
    print(json.dumps(verify(file.parents[4], file.parent / "verification/restore", args.archive), indent=2))
