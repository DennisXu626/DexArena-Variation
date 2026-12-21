"""Inventory each changed blob against the review base and verify the structure of its content."""
import argparse
import ast
import csv
from hashlib import sha256
from html.parser import HTMLParser
from io import BytesIO, StringIO
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile
import sys

import numpy as np
from PIL import Image


def digest(data):
    return sha256(data).hexdigest()


def count_values(value):
    if isinstance(value, dict):
        return sum(count_values(v) for v in value.values())
    if isinstance(value, list):
        return sum(map(count_values, value))
    return 1


def inspect(name, data):
    ext = Path(name).suffix.lower()
    if ext in (".png", ".jpg", ".jpeg", ".webp"):
        with Image.open(BytesIO(data)) as img:
            img.load()
            return "decoded pixels", {"dimensions": img.size, "mode": img.mode}
    if ext in (".npy", ".npz"):
        obj = np.load(BytesIO(data), allow_pickle=False)
        if ext == ".npy":
            return "array", {"shape": obj.shape, "dtype": str(obj.dtype)}
        with obj:
            return "array archive", {"arrays": {k: list(obj[k].shape) for k in obj.files}}
    if ext == ".zip":
        with ZipFile(BytesIO(data)) as z:
            if z.testzip() is not None:
                raise ValueError("archive CRC differs")
            return "archive CRC", {"members": len(z.namelist())}
    if ext == ".pdf":
        checked = subprocess.run(["pdfinfo", "-"], input=data, stdout=subprocess.PIPE, check=True)
        pages = next(s for s in checked.stdout.decode().splitlines() if s.startswith("Pages:"))
        return "PDF page tree", {"pages": int(pages.split()[1])}
    lines = data.decode("utf-8-sig")
    counts = {"lines": len(lines.splitlines())}
    if ext == ".py":
        parsed = ast.parse(lines, filename=name)
        compile(parsed, name, "exec")
        counts["definitions"] = [[x.name, x.lineno, x.end_lineno] for x in ast.walk(parsed)
                                 if isinstance(x, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef))]
        return "compiled Python / definition spans", counts
    if ext == ".json":
        counts["leaf_values"] = count_values(json.loads(lines))
        return "parsed JSON", counts
    if ext in (".csv", ".tsv"):
        rows = list(csv.reader(StringIO(lines, newline=""), delimiter="\t" if ext == ".tsv" else ",", strict=True))
        if rows:
            counts.update(rows=len(rows)-1, fields=len(rows[0]))
            bad = [i for i,r in enumerate(rows[1:],2) if len(r)!=len(rows[0])]
            if bad:
                counts["nonrectangular_lines"] = bad
        return "parsed ledger", counts
    if ext == ".html":
        parser = HTMLParser()
        parser.feed(lines)
        parser.close()
        return "HTML token stream", counts
    return "text", counts


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("base")
    ap.add_argument("revision")
    ap.add_argument("output",type=Path)
    a=ap.parse_args()
    def git(*args):
        return subprocess.check_output(["git", *args])
    names=git("diff", "--name-only", "-z", a.base+"..."+a.revision).decode().strip("\0").split("\0")
    files=[]
    for name in names:
        exists=subprocess.run(["git","cat-file","-e",a.revision+":"+name],capture_output=True)
        if exists.returncode:
            files.append(dict(path=name, kind="deleted"))
            continue
        data=git("show",a.revision+":"+name)
        row=dict(path=name, sha256=digest(data), bytes=len(data))
        try:
            row["kind"], row["detail"] = inspect(name, data)
        except Exception as exc:
            row.update(kind="unread", error=str(exc))
        files.append(row)
    failed=[r["path"] for r in files if r["kind"]=="unread"]
    a.output.write_text(json.dumps(dict(base=a.base,source=a.revision,files=files,failed=failed),indent=2)+"\n")
    print("Parsed revision files",len(files)-len(failed),"/",len(files), failed)
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
