"""Prepare isolated source roots for the two reviewed PRs. No downloads or GPU jobs."""
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import shutil

CODE = Path(__file__).resolve().parent
S = CODE.parents[1]
R = CODE / ".runtime"
ASSETS = S / "tasks/assets/task_object_meshes"


def checked_files():
    files = json.loads((CODE / "sources.lock.json").read_bytes())["files"]
    for row in files:
        source = S / row["source"]
        if hashlib.sha256(source.read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError(f"Source mismatch: {source}")
    return files


def prepare():
    files = checked_files()
    release = R / "peers"
    if shutil.disk_usage(R).free <= 20 << 30:
        raise OSError("Need more than 20 GiB free")
    for family, models in [("office", ["101408", "10211", "13106"]),
                                   ("package_opening", ["package", "robocasa"])]:
        root = release / family
        for row in files:
            if row["family"] == family:
                target = root / row["path"]
                target.parent.mkdir(exist_ok=True, parents=True)
                shutil.copyfile(S / row["source"], target)
        # Source-relative mesh discovery is part of both benchmark loaders.
        obj = root / "tasks/assets/task_object_meshes"
        obj.mkdir(exist_ok=True, parents=True)
        private = R / "cache/peer_models" / family
        private.mkdir(exist_ok=True, parents=True)
        for model in models:
            src = ASSETS / family / model
            if not src.is_dir():
                raise FileNotFoundError(src)
            size = sum(p.stat().st_size for p in src.rglob("*") if p.is_file())
            if not 0 < size < 35 << 20:
                raise ValueError(f"Empty or oversized model: {src}")
            target = private / model
            if not target.exists():
                shutil.copytree(src, target)
        if not (obj / family).exists():
            (obj / family).symlink_to(private, target_is_directory=True)
        for path in (S / "tasks/assets").iterdir():
            if path.is_dir() and not (obj.parent / path.name).exists():
                (obj.parent / path.name).symlink_to(path, target_is_directory=True)
        for directory in ("tasks", "tasks/config", "utils", "tools", "tools/variation",
                          "tasks/office_desk", "tasks/furniture_assembly", "tasks/package_opening"):
            pkg = root / directory
            if pkg.is_dir():
                # Keep registration limited to the selected scene.
                (pkg / "__init__.py").touch()
                shared = S / directory
                if not shared.is_dir():
                    continue
                for path in shared.iterdir():
                    dest = pkg / path.name
                    if path.name != "__pycache__" and not dest.exists() and (path.is_dir() or path.suffix == ".py"):
                        dest.symlink_to(path, target_is_directory=path.is_dir())
    history = release / "package_opening/docs/variation/evidence/package_vr_validated_v3/VR_TEST_HISTORY.csv"
    rows = list(csv.DictReader(io.StringIO(history.read_text())))
    counts = Counter(r["stage"] for r in rows if r["outcome"] == "operator_strict_pass")
    if counts != {"open": 8, "extract": 19, "long": 4}:
        raise ValueError(f"Unexpected reviewed cases: {counts}")
    print("Two private source roots, five model directories, 31 positive stage records", flush=True)
