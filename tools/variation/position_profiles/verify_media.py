"""Check tracked delivery files for loose, embedded or archived recordings."""
import argparse
import gzip
from io import BytesIO
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile


def inspect_file(name, data):
    if (name.lower().endswith((".mp4", ".webm", ".mov", ".avi", ".mkv", ".m4v"))
            or data[4:8] == b"ftyp" or data.startswith(b"\x1a\x45\xdf\xa3")
            or (data.startswith(b"RIFF") and data[8:12] == b"AVI ")
            or re.search(rb"data\s*:\s*video\s*/", data, re.I)):
        raise ValueError(f"Recording in {name}")
    if data.startswith(b"PK\x03\x04"):
        with ZipFile(BytesIO(data)) as archive:
            for item in archive.infolist():
                inspect_file(name + "/" + item.filename, archive.read(item))
    elif data.startswith(b"\x1f\x8b"):
        inspect_file(name + "/gzip", gzip.decompress(data))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", help="Reviewed base commit")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    paths = subprocess.check_output(["git", "diff", "--name-only", "-z", "--diff-filter=ACMRT",
                                     args.base + "...HEAD"], cwd=root).decode().split("\0")
    for name in filter(None, paths):
        inspect_file(name, (root / name).read_bytes())
    print(len(paths) - 1, "changed files scanned")


if __name__ == "__main__":
    main()
