"""Submit the verified Nut contact candidates on lyg0295."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import sys
import tarfile
import time


NUT = Path(__file__).resolve().parent
CLUSTER = NUT.parent / 'cluster'
sys.path.insert(0, str(CLUSTER))
from remote295 import copy, shell


BASE = '/data/home/lyt/three-family-position-20261203'
EVIDENCE = '/mnt/ceph2/lyt/three-family-position-20261203/evidence/nut'
CAMPAIGN = 'server3-contact-pairs-20261205'
FROZEN_RUNNER = '9b65df5a9190a887448b088e6a1bdaf981f56c75365fb1176e04b9c332320f0d'
LOCAL = NUT / 'inward' / CAMPAIGN
DEST = f'{BASE}/nut/{CAMPAIGN}'
RESULT = f'{EVIDENCE}/{CAMPAIGN}'
FRONTIER = (
    (1, 'bolt-bottom-m566', 'inward-m566-bolt-000-+15-near--uprighta2363306f351y0t64'),
    (1, 'bolt-bottom-m566', 'inward-m566-bolt-000-+15-near--uprighta2363306f357y0t52'),
    (5, 'bolt-bottom-m566', 'inward-m566-bolt-164--15-near--material3f6e29e3g1p08'),
    (5, 'bolt-bottom-m566', 'inward-m566-bolt-164-+15-near--materialfab262a1g0p92'),
    (6, 'bolt-top-p1014', 'inward-p1014-bolt-219-+15-near--material45c99db2g0p92'),
    (7, 'bolt-top-p1014', 'inward-p1014-bolt-219-+15-near--material1faef020g1p08'),
)
CAUSALITY = (
    (6, 'nut-right-p161', 'inward-p161-nut-060--15-near--sweepa740ec058'),
    (7, 'nut-right-p161', 'inward-p161-nut-065--15-near--facet71d9ae180-donor5f1817a3r2'),
)
REGRASP = (
    (1, 'nut-right-p161', 'inward-p161-nut-060--15-near--regrip0d2ca9c6s717r0-nut-012--30'),
    (1, 'nut-right-p161', 'inward-p161-nut-060--15-near--regrip0d2ca9c6s1917r2-nut-021-+00'),
    (5, 'nut-right-p161', 'inward-p161-nut-065--15-near--regripe067ad62s717r0-nut-012--30'),
    (5, 'nut-right-p161', 'inward-p161-nut-065--15-near--regripe067ad62s1917r2-nut-021-+00'),
)
JOB = '''#!/bin/bash
set -euo pipefail
card="$1"
folder="$2"
shift 2
root=/data/home/lyt/three-family-position-20261203
py=/data/home/lyt/dexarena-issue18-20261120-env/env/bin/python
evidence=/mnt/ceph2/lyt/three-family-position-20261203/evidence/nut/server3-contact-pairs-20261205
[[ "$(hostname -s)" == lyg0295 && "$SLURM_JOB_GPUS" == "$card" && "$CUDA_VISIBLE_DEVICES" == 0 ]]
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export NUT_REPO="$root/sources/nut/d11efb5f7b06da4cf74cc4046ffa8f5030f2851a"
uuid=$("$py" -IB -c 'import torch; assert torch.cuda.device_count() == 1; print(torch.cuda.get_device_properties(0).uuid)')
[[ $uuid == GPU-* ]] || uuid=GPU-$uuid
export CUDA_VISIBLE_DEVICES="$uuid"
mkdir -p "$evidence/job-$SLURM_JOB_ID"
nvidia-smi -i "$uuid" --query-gpu=name,uuid,pci.bus_id,driver_version,memory.free --format=csv > "$evidence/job-$SLURM_JOB_ID/binding.csv"
workers=()
for case in "$@"; do
  "$py" -IB "$folder/server3_contact_worker.py" "$folder" "$case" &
  workers+=("$!")
done
rc=0
for worker in "${workers[@]}"; do wait "$worker" || rc=$?; done
exit "$rc"
'''


def read(path):
    return json.loads(path.read_bytes())


def write(path, value):
    stage = path.with_suffix('.tmp')
    stage.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')
    stage.replace(path)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def live_card(card, cases):
    monitor = read(CLUSTER / 'occupancy-lyg0295.json')
    gpu = next(row for row in monitor['cards'] if row['index'] == card)
    if monitor['node'] != 'lyg0295' or not 0 <= time.time() - monitor['time'] < 100:
        raise RuntimeError('Missing current authenticated lyg0295 Monica data')
    if gpu['available_shards'] < 1 or gpu['total_mib'] < 40000 or gpu['free_mib'] < 7000 * cases:
        raise RuntimeError(f'Card {card} lacks headroom for {cases} dual-environment workers')
    return monitor['observed_utc'], gpu


def frozen_rows(selection):
    rows = []
    for card, edge, case in selection:
        folder = NUT / 'inward' / edge
        manifest = folder / 'sources' / case / 'manifest.json'
        row = read(manifest)
        site = row['registered_id']
        condition = read(folder / 'roster.json')['sites'][site]
        runs = folder / 'runs' / case / 'shared'
        for seed in (717, 1917):
            leaf = runs / f'cpu-{seed}'
            if edge == 'nut-right-p161':
                leaf = folder / 'contact-recheck' / case / 'shared' / f'cpu-{seed}'
            summary = leaf / 'summary.json'
            if edge == 'nut-right-p161':
                cold = read(leaf / 'contacts.json')
                assert cold['cooked_shapes'] and cold['stage_summary_sha256'] == digest(summary)
            else:
                cold = read(leaf / 'cooked-shapes.json')
                assert cold['passed'] and cold['summary_sha256'] == digest(summary)
            same = read(summary)
            assert same['seeds'] == [seed] and same['frozen_source_sha256'] == row['commands_sha256']
        rows.append(dict(case=case, site=site, edge=edge, previous_edge='inward-' + edge.rsplit('-', 1)[-1],
                         physical_card=card, source=manifest.relative_to(NUT).as_posix(), sha256=row['commands_sha256'],
                         world_xy_mm=condition['xy_mm'], yaw_deg=condition['angle']))
    return rows


def matched_rows():
    edge = 'nut-right-p161'
    folder = NUT / 'inward' / edge
    site = 'inward-p161-nut-060--15-near'
    rows = []
    for x, label in ((-85, 'interior'), (161, 'boundary')):
        case = site + '--matched-seat-' + label
        manifest = folder / 'matched-interior-tape' / case / 'manifest.json'
        frozen = read(manifest)
        assert frozen['layout']['nut'] == [x / 1000, -.425]
        for seed in (717, 1917):
            cpu = folder / 'matched-interior-results' / case / 'shared' / f'cpu-{seed}' / 'contacts.json'
            assert read(cpu)['frozen_source_sha256'] == frozen['commands_sha256']
        rows.append(dict(case=case, site=site, edge=edge, previous_edge='matched-interior',
                         physical_card=5, source=manifest.relative_to(NUT).as_posix(),
                         sha256=frozen['commands_sha256'], world_xy_mm=[x, -425], yaw_deg=-15,
                         matched_control=label))
    return rows


def prepare(mode):
    basis = read(NUT / 'inward/contact-pair-plan.json')
    assert basis['seeds'] == [717, 1917]
    head, runner, launcher = shell(f'''hostname
sha256sum {BASE}/nut/v30/single_chain_packed.py {BASE}/cluster/sdk_run_lyg0295_nut.py
''').splitlines()
    assert head == 'lyg0295' and runner.split()[0] == FROZEN_RUNNER
    rows = []
    if mode == 'regrasp':
        rows = frozen_rows(REGRASP)
    elif mode == 'causality':
        rows = matched_rows() + frozen_rows(CAUSALITY)
    elif mode == 'frontier':
        rows = frozen_rows(FRONTIER)
    else:
        for task, cards in zip(basis['tasks'], ((5, 6), (1, 7))):
            for n, row in enumerate(task['rows']):
                rows.append(dict(row, edge=task['edge'], previous_edge=Path(task['remote']).name,
                                 physical_card=cards[n // 2]))
    assert all(re.fullmatch(r'[\w+.-]+', row['case']) for row in rows)
    return dict(node=head, campaign=CAMPAIGN, seeds=basis['seeds'], runner_sha256=FROZEN_RUNNER,
                launcher_sha256=launcher.split()[0], cases=rows)


def stage(plan):
    LOCAL.mkdir(parents=True, exist_ok=True)
    write(LOCAL / 'plan.json', plan)
    (LOCAL / 'run.sh').write_bytes(JOB.replace('server3-contact-pairs-20261205', CAMPAIGN).encode())
    bundle = LOCAL / 'inputs.tgz'
    with tarfile.open(bundle, 'w:gz') as archive:
        for name in ('run.sh', 'plan.json'):
            archive.add(LOCAL / name, arcname=name)
        worker = NUT / 'server3_contact_worker.py'
        archive.add(worker, arcname=worker.name)
        for row in plan['cases']:
            manifest = NUT / row['source']
            commands = manifest.with_name('commands.npz')
            assert row['sha256'] == digest(commands) == read(manifest)['commands_sha256']
            for path in (manifest, commands):
                archive.add(path, arcname=f'sources/{row["case"]}/{path.name}')
    job_root = f'{RESULT}/inputs'
    key = digest(bundle)
    remote_bundle = f'{job_root}/{key}.tgz'
    shell(f'mkdir -p {shlex.quote(job_root)} {shlex.quote(DEST)}')
    copy(bundle, remote_bundle)
    shell(f'''set -eu
printf '%s  %s\\n' {key} {shlex.quote(remote_bundle)} | sha256sum -c -
tar -xzf {shlex.quote(remote_bundle)} -C {shlex.quote(DEST)}
cd {shlex.quote(DEST)}
sha256sum -b run.sh plan.json server3_contact_worker.py > {shlex.quote(job_root)}/dispatch.sha256
''')


def submit(plan):
    path = LOCAL / 'jobs.json'
    jobs = read(path) if path.is_file() else {}
    for card in (1, 5, 6, 7):
        label = next(word for word in ('regrasp', 'causality', 'frontier', 'contact') if word in CAMPAIGN)
        cases = [row['case'] for row in plan['cases'] if row['physical_card'] == card]
        if not cases or str(card) in jobs:
            continue
        observed, gpu = live_card(card, len(cases))
        identity = hashlib.sha256(json.dumps([DEST, card, cases]).encode()).hexdigest()[:12]
        name = f'nut-server3-{label}-{card}-{identity}'
        args = ' '.join(shlex.quote(x) for x in cases)
        response = shell(f'''set -eu
[[ "$(hostname -s)" == lyg0295 ]]
scontrol show node lyg0295 -o | grep -E ' State=(IDLE|MIXED) ' >/dev/null
current=$(squeue -h -u lyt -n {name} -o '%i|%o' | awk -F'|' -v script={shlex.quote(DEST+'/run.sh')} '$2==script {{print $1}}')
if [[ -n "$current" ]]; then
    printf '%s\\n' "$current"
else
    /opt/slurm/bin/sbatch --parsable --export=NONE --gres=gpu:{card} -c {len(cases)} -t 02:00:00 -J {name} -o {RESULT}/slurm-%j.log {DEST}/run.sh {card} {DEST} {args}
fi
''').strip().split(';')[0]
        assert response.isdigit(), response
        jobs[str(card)] = dict(job=response, card=card, cases=cases, workers=len(cases), observed_utc=observed,
                               capacity=gpu, remote_evidence=f'{RESULT}/job-{response}')
        write(path, jobs)
        print(response, card, len(cases), flush=True)


def set_campaign(mode):
    global CAMPAIGN, LOCAL, DEST, RESULT
    if mode == 'frontier':
        CAMPAIGN = 'server3-position-frontier-20261205'
    elif mode == 'causality':
        CAMPAIGN = 'server3-seat-causality-20261205'
    elif mode == 'regrasp':
        CAMPAIGN = 'server3-seat-regrasp-20261205'
    LOCAL = NUT / 'inward' / CAMPAIGN
    DEST = f'{BASE}/nut/{CAMPAIGN}'
    RESULT = f'{EVIDENCE}/{CAMPAIGN}'


def parse_mode(doc):
    parser = argparse.ArgumentParser(description=doc)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--frontier', dest='mode', action='store_const', const='frontier')
    mode.add_argument('--causality', dest='mode', action='store_const', const='causality')
    mode.add_argument('--regrasp', dest='mode', action='store_const', const='regrasp')
    return parser.parse_args().mode or 'contact'


if __name__ == '__main__':
    mode = parse_mode(__doc__)
    set_campaign(mode)
    plan = prepare(mode)
    if not (LOCAL / 'jobs.json').is_file():
        stage(plan)
    submit(plan)
