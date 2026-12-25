"""Archive immutable completed Table XY reports and executed tool versions."""
import hashlib,json,tarfile
from pathlib import Path
root=Path.cwd();paths=set()
for d in root.glob('*results*'):
 if d.is_dir():
  for p in d.rglob('report.json'):
   try:completed=json.loads(p.read_text()).get('status')=='completed'
   except (ValueError,OSError):completed=False
   paths.add(p)  # Preserve interrupted reports with their original status.
   paths.update(p.parent.glob('*.npz'))
   paths.update(p.parent.glob('*_trace.json'))
for pattern in ('tools/variation/*.py','*.sh','*.out','*plan*.json','validation-plans/*.json','SOURCE_MANIFEST.json','table-code.tar.gz','supported-candidate-v2/*.json','single-object-verification-v1/*/*.json','single-object-verification-v1/*.json','single-object-verification-v1/*.csv','joint-verification-v1/*/*.json','joint-verification-v1/*.json','joint-verification-v1/*.csv','TABLE_CLEANING_XY_V1.json','single-object-verification-v2/*/*.json','single-object-verification-v2/*.json','single-object-verification-v2/*.csv','support-long-validation-plan.json','final-figures/*.png'):
 paths.update(root.glob(pattern))
paths={p for p in paths if p.is_file()}
manifest={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}
(root/'CHECKPOINT_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
with tarfile.open(root/'completed-evidence-checkpoint.tar.gz','w:gz') as archive:
 for p in sorted(paths):archive.add(p,arcname=str(p.relative_to(root)))
 archive.add(root/'CHECKPOINT_MANIFEST.json',arcname='CHECKPOINT_MANIFEST.json')
print(len(paths),(root/'completed-evidence-checkpoint.tar.gz').stat().st_size)
