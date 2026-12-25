"""Merge completed joint rollouts; leave failed/interrupted originals unchanged."""
import argparse,json,subprocess,sys
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args()
base=Path.cwd();pick=[base/'bank-remaining-results-155816/pick',base/'resume001-results-157276/pick',base/'measured-results-157277/proposal'];long=[base/f'{d}/long' for d in ['validation-joint-results-155387','fixed-joint-results-155717','bank-remaining-results-155816','resume001-results-157276','measured-results-157277']]
pick=sorted(base.glob('floor-near2-results-*/pick_*'))+pick
for pattern in ['joint-nextrefs-results-*/pick_*','orders-results-*/pick_*','joint-018refs-results-*/pick_*']:pick.extend(sorted(base.glob(pattern)))
for pattern in ['joint-pour-results-155869/*/long','joint-newpour-results-*/*/long','joint-nextrefs-results-*/long_*','orders-results-*/long_*','joint-018refs-results-*/long_*','floor-near2-results-*/long_*','cube-aligned-results-*/long_*','finalpour-results-*/long_*']:long.extend(sorted(base.glob(pattern)))
cmd=[sys.executable,'tools/variation/merge_table_xy_evidence.py','--plan','validation-plans/joint.json','--initialization','initialization-results-154660/report.json','--output',a.output]
for stage,roots in [('pick',pick),('dump',[base/'validation-joint-results-155387/dump']),('long',long)]:
 for root in roots:
  path=root/'report.json'
  if path.exists() and json.loads(path.read_text()).get('status')=='completed':cmd.extend(['--'+stage,str(root)])
subprocess.run(cmd,check=False)
