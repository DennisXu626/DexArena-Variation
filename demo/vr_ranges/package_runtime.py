"""Assemble task code separately from local model storage for the meeting."""
from pathlib import Path
import tarfile

ROOT=Path(__file__).resolve().parents[2]
out=ROOT/'outputs/vr-range-demo'
out.mkdir(parents=True,exist_ok=True)
with tarfile.open(out/'runtime.tar.gz','w:gz') as tar:
    for folder in ('tasks','utils','demo/vr_ranges','demo/pairpc_overview'):
        for p in (ROOT/folder).rglob('*'):
            rel=p.relative_to(ROOT)
            if not p.is_file() or '__pycache__' in p.parts or '.runtime' in p.parts:continue
            if folder=='tasks' and 'assets' in rel.parts:continue
            if p.suffix not in ('.py','.json','.html','.js','.css','.sh','.csv','.md'):continue
            if rel.as_posix()=='tasks/__init__.py':
                import io
                payload=b'"""Meeting runtime: task families are registered on demand."""\n'
                info=tarfile.TarInfo(str(rel).replace('\\','/'));info.size=len(payload)
                tar.addfile(info,io.BytesIO(payload))
            else:tar.add(p,arcname=rel.as_posix())
print(out/'runtime.tar.gz')
