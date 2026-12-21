"""Check and archive Office reset receipts against the ordered runtime and submitted inputs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from .office_entrypoints import compare, sample_request, ROUTES, STAGES


BASE = Path(__file__).resolve().parents[3]
HERE = BASE / "docs/variation/position_profiles/office/rectangular/ordered"
LIVE = Path(__file__).with_name("office_rectangles.json")
# The original 16 reset receipts remain bound to their actual submitted range.
REGISTRY = HERE / "baseline/office_rectangles.json"


def require(value, message):
    if not value:
        raise ValueError(message)


def verify_receipt(record, backend, route, stage, registry=REGISTRY):
    runtime = json.loads(registry.read_bytes())
    rects = runtime["rectangles_mm"]
    pair = backend == "physx_cuda" and stage != "Long"
    n = 2 if pair else 1
    require(record["passed"] and record["registry_sha256"] == sha256(registry.read_bytes()).hexdigest()
            and (record["stage"], record["route"]) == (stage, route)
            and record["backend"] == record["config"]["sim_backend"] == backend
            and record["num_envs"] == record["config"]["num_envs"] == n, "Reset identity differs")
    probes = record["probes"]
    labels = ["random", "reseed", "boundary"] + (
        ["partial_interior_1", "partial_interior_0"] if pair else ["interior"]) + ["rejected"] * 3
    require([p["label"] for p in probes] == labels and probes[0]["rows"] == probes[1]["rows"],
            "Missing or inconsistent Office reset probes")
    require(all(p["reason"] for p in probes[-3:]), "A negative reset has no reason")
    readings = []
    for probe in probes[:-3]:
        label = probe["label"]
        selected = [int(label[-1])] if label.startswith("partial") else range(n)
        require(set(probe["rows"]) == set(map(str, selected)), "Different reset slots")
        for slot in selected:
            row = probe["rows"][str(slot)]
            req = None if label in ("random", "reseed") else sample_request(
                rects, slot, label == "boundary", route, stage)
            require(row["request"] == req, "Wrong boundary request")
            actual = row["actual"]
            errors = compare(actual, row["expected"], rects)
            if req:
                suffix = "_yaw_deg" if route == "registered" else "_yaw_offset_deg"
                compare(actual, {r: [*req[r + "_xy_m"], req[r + suffix]] for r in rects}, rects)
            if stage in ("TypeKeys", "ClickMouse"):
                require(abs(row["actual_passive_lid_deg"] - (req or {}).get("passive_lid_deg", 90.)) <= .001,
                        "Incorrect passive lid")
            readings.extend(errors.values())
    partial = record.get("partial_resets", [])
    require([p["selected"] for p in partial] == ([1, 0] if pair else []), "Missing reverse slot test")
    for i, reset in enumerate(partial):
        fields = reset["untouched_state_sha256"]
        require(reset["untouched"] == i and reset["before"] == reset["after"] ==
                probes[2 + i]["rows"][str(i)]["actual"] and len(fields) >= 5
                and all(len(v) == 64 for v in fields.values()), "Unselected state changed")
    return dict(backend=backend, stage=stage, route=route, scenes=n, checks=labels,
                partial_slots=[p["selected"] for p in partial],
                unselected_native_state_fields=[len(p["untouched_state_sha256"]) for p in partial],
                max_xy_error_m=max(r["max_xy_error_m"] for r in readings),
                max_quaternion_error=max(r["quaternion_error"] for r in readings))


def audit(z, registry=REGISTRY):
    rows = []
    spec = json.loads(z.read("spec.json"))
    commands = z.read("commands.txt").decode("utf-8-sig").splitlines()
    manifest = z.read("input.sha256")
    require(sha256(manifest).hexdigest() == spec["input_sha256"], "Unmatched server input digest")
    for file in (registry, LIVE.with_name("office_entrypoints.py")):
        uploaded = LIVE if file == registry else file
        line = sha256(file.read_bytes()).hexdigest() + "  repo/" + uploaded.relative_to(BASE).as_posix()
        require(line in manifest.decode().splitlines(), "Submitted runtime differs")
    jobs = json.loads(z.read("batch-jobs.json"))["items"]
    cpu = json.loads(z.read("physx_cpu/summary.json"))
    require(len(jobs) == len(commands) == len(cpu["receipts"]) == 8 and cpu["passed"], "Incomplete reset batch")
    for backend in ("physx_cpu", "physx_cuda"):
        for index, (stage, route) in enumerate((s, r) for s in STAGES for r in ROUTES):
            file = f"{backend}/{route}-{stage}.json"
            raw = z.read(file)
            digest = sha256(raw).hexdigest()
            row = verify_receipt(json.loads(raw), backend, route, stage, registry)
            if backend == "physx_cpu":
                require(cpu["receipts"][index] == dict(stage=stage, route=route, sha256=digest, returncode=0),
                        "Unmatched CPU file")
            else:
                job = jobs[index]
                require(job["slot"] == f"{index:03d}" and f"--stage {stage} --route {route}" in commands[index],
                        "Wrong GPU reset command")
                for ext in ("sdk.start.json", "sdk.json"):
                    sdk = json.loads(z.read(f"{backend}/{route}-{stage}-{ext}"))
                    require(sdk["job"] == job["job"] and sdk["base_commit"] == spec["commit"]
                            and sdk["input_manifest_sha256"] == spec["input_sha256"]
                            and sdk["capabilities"]["indexed_gpu_apply_patch_version"] == 1, "SDK mismatch")
                require(sdk["finished"] and sdk["case_exit"] == 0, "Incomplete CUDA execution")
                row.update(job=job["job"], model=sdk["model"], wheel_sha256=sdk["wheel_sha256"])
            rows.append(dict(row, file=file, sha256=digest))
    runtime = json.loads(registry.read_bytes())
    return dict(passed=True, scope="native and registered reset only", rows=rows,
                frozen_runtime_version=runtime["version"], registry_sha256=sha256(registry.read_bytes()).hexdigest(),
                server_commit=spec["commit"], server_input_sha256=spec["input_sha256"],
                raw_file="entrypoints.zip")


def collect(cpu, server, commands):
    files = {"commands.txt": commands, "physx_cpu/summary.json": cpu / "summary.json"}
    for name in ("spec.json", "input.sha256", "batch-jobs.json"):
        files[name] = server / name
    for i, (stage, route) in enumerate((s, r) for s in STAGES for r in ROUTES):
        file = f"{route}-{stage}"
        output = server / "output" / f"{i:03d}"
        files[f"physx_cpu/{file}.json"] = cpu / (file + ".json")
        files[f"physx_cuda/{file}.json"] = output / "entry" / (file + ".json")
        for ext in ("sdk.start.json", "sdk.json"):
            files[f"physx_cuda/{file}-{ext}"] = output / ext
    payload = {key: file.read_bytes() for key, file in files.items()}
    with ZipFile(HERE / "entrypoints.zip", "x", ZIP_DEFLATED) as z:
        for key, content in sorted(payload.items()):
            z.writestr(key, content)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", nargs=3, type=Path, metavar=("CPU", "SERVER", "COMMANDS"))
    args = parser.parse_args()
    if args.collect:
        collect(*args.collect)
    archive = HERE / "entrypoints.zip"
    with ZipFile(archive) as z:
        record = audit(z)
    record["archive_sha256"] = sha256(archive.read_bytes()).hexdigest()
    target = HERE / "entrypoints.json"
    if args.collect:
        target.write_bytes((json.dumps(record, indent=2) + "\n").encode())
    require(json.loads(target.read_bytes()) == record, "Entry summary differs")
    print(len(record["rows"]), "verified native and registered receipts")


if __name__ == "__main__":
    main()
