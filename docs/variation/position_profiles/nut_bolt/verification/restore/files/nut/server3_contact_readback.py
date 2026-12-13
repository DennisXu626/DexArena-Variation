"""Collect and verify completed Server 3 same-card paired Nut trials."""

import csv
import json
from pathlib import Path
import shutil
import sys
import tarfile

import server3_contact_dispatch as dispatch
from server3_contact_dispatch import NUT, digest, read, write
from remote295 import download, shell


def pull(job):
    name = f'job-{job}'
    out = dispatch.LOCAL / name
    check = f'{dispatch.RESULT}/{name}'
    ready = shell(f'''set -eu
cd {check}
find . -name completed.json -print
''').splitlines()
    if not ready:
        return out
    files = [p.removeprefix('./').removesuffix('/completed.json') for p in ready]
    new = [name for name in files if not (out / name / 'completed.json').is_file()]
    if not new:
        return out
    out.mkdir(parents=True, exist_ok=True)
    remote = f'{check}/readback.tgz'
    args = ' '.join(new)
    remote_hash = shell(f'cd {check}\ntar -czf {remote} binding.csv {args}\nsha256sum {remote}').split()[0]
    archive = out / 'readback.tgz'
    download(remote, archive)
    assert digest(archive) == remote_hash
    with tarfile.open(archive) as bundle:
        for entry in bundle.getmembers():
            assert not entry.issym() and not entry.islnk() and (out / entry.name).resolve().is_relative_to(out)
        bundle.extractall(out)
    return out


def validate(leaf, card, case, job, binding):
    from readback_boundary_contacts import measurements, stage_traces
    from single_audit import inspect

    receipt = read(leaf / 'summary.json')
    sdk = read(leaf / 'sdk.json')
    claim = read(leaf / 'completed.json')
    assert [receipt['backend'], receipt['seeds']] == ['cuda', [717, 1917]]
    assert [sdk['node'], str(sdk['job']), int(sdk['physical_index']), sdk['finished']] == ['lyg0295', job, card, True]
    assert sdk['uuid'].removeprefix('GPU-') == binding['uuid'].removeprefix('GPU-')
    assert sdk['model'] == binding['name'] and sdk['head'] == 'd11efb5f7b06da4cf74cc4046ffa8f5030f2851a'
    assert sdk['artifact_sha256'] == '25c0b48f4d4cf54b614f9f3d0884c38e6c57585ce9e0cc9afe9865d3769a97fb'
    assert sdk['capabilities'] == {'indexed_gpu_apply_patch_version': 1, 'native_gpu_lock_sync_patch_version': 1}
    manifest = NUT / case['source']
    source = manifest.with_name('commands.npz')
    assert digest(manifest) == claim['input_manifest_sha256']
    assert receipt['layout'] == read(manifest)['layout']
    assert receipt['frozen_source_sha256'] == case['sha256'] == claim['source'] == digest(source)
    assert sdk['entry_sha256'] == receipt['program_sha256'] == claim['entry_sha256']
    assert claim['returncode'] == 0
    receipt_path = leaf / 'summary.json'
    stages = stage_traces(receipt_path, source, receipt)
    role = 'nut' if case['edge'].startswith('nut-') else 'bolt'
    target = 'SeatNut' if role == 'nut' else 'PickBolt'
    observed = []
    if target in stages:
        registered = dict(id=case['site'], obj=role, x=case['world_xy_mm'][0], y=case['world_xy_mm'][1],
                          yaw=case['yaw_deg'])
        slots = inspect(receipt_path, receipt, registered, preselected_layout=receipt['layout'])
        observed = [{**original, **geometry} for original, geometry in zip(slots, measurements(receipt_path, target, receipt))]
    return dict(job=job, card=card, model=sdk['model'], case=case['case'], site=case['site'],
                sha256=case['sha256'], stages=stages, rows=observed,
                receipt=receipt_path.relative_to(NUT).as_posix(), receipt_sha256=digest(receipt_path),
                sdk_sha256=digest(leaf / 'sdk.json'))


def mirror_verified(leaf, case):
    out = NUT / 'inward' / case['edge'] / 'runs' / case['case'] / 'shared/cuda-forward'
    out.mkdir(parents=True, exist_ok=True)
    for path in sorted(leaf.iterdir(), key=lambda p: p.name == 'summary.json'):
        if not path.is_file():
            continue
        dest = out / path.name
        if dest.is_file():
            assert digest(path) == digest(dest), dest
        else:
            stage = dest.with_suffix(dest.suffix + '.tmp')
            shutil.copyfile(path, stage)
            stage.replace(dest)


def main():
    dispatch.set_campaign(dispatch.parse_mode(__doc__))
    plan = read(dispatch.LOCAL / 'plan.json')
    submitted = read(dispatch.LOCAL / 'jobs.json')
    cases = {row['case']: row for row in plan['cases']}
    complete = []
    pending = []
    for leg in submitted.values():
        job = leg['job']
        out = pull(job)
        for case in leg['cases']:
            leaf = out / case / 'shared/cuda-forward'
            if not (leaf / 'completed.json').is_file():
                pending.append(dict(job=job, case=case, card=leg['card']))
                continue
            with (out / 'binding.csv').open(encoding='utf-8', newline='') as fd:
                binding = next(csv.DictReader(fd, skipinitialspace=True))
            complete.append(validate(leaf, leg['card'], cases[case], job, binding))
            if not cases[case].get('matched_control'):
                mirror_verified(leaf, cases[case])
    write(dispatch.LOCAL / 'readback.json', dict(node='lyg0295', complete=complete, pending=pending))
    print(f'Completed {len(complete)} / {len(cases)} verified trials', flush=True)


if __name__ == '__main__':
    main()
