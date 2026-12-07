"""Read back frozen controls, native events, contacts and votes without changing the ledger."""

import argparse
import json

import numpy as np

from boundary_only import ROOT, digest, read, rel, store
from short_ledger import verified_sdk
from single_audit import inspect


EDGES = ('nut-right-p161', 'nut-right-p176', 'nut-right-p181', 'bolt-bottom-m566')


def stage_traces(path, source, receipt):
    with np.load(source, allow_pickle=False) as data:
        tape = data['actions']
    stage_results = {}
    for stage, record in receipt['stages'].items():
        archive = path.with_name(stage + '.npz')
        assert digest(archive) == record['archive_sha256']
        controls = tape[record['source_start']:record['source_end']]
        commands = (np.c_[controls[:, :7], controls[:, 14:36]] if stage == 'PickBolt'
                    else np.c_[controls[:, 7:14], controls[:, 36:58]])
        with np.load(archive, allow_pickle=False) as data:
            np.testing.assert_array_equal(data['commands'], commands[:record['frames']])
            for slot, active in enumerate(data['active_slots']):
                if active:
                    np.testing.assert_array_equal(data['issued_actions'][:, slot], data['commands'])
                    events = np.flatnonzero(data['events'][:, slot, 0])
                    assert record['first_native'][slot] == (int(events[0]) + 1 if len(events) else None)
            stage_results[stage] = dict(frames=record['frames'], first_native=record['first_native'],
                 sha256=record['archive_sha256'], handoff=record.get('handoff'))
        if record.get('handoff'):
            previous = 'PickBolt' if stage == 'SeatNut' else 'SeatNut'
            files = {'predecessor_event': path.with_name(f'{previous}-event-state.npz'),
                     'source': path.with_name(f'{stage}-source.npz'),
                     'readback': path.with_name(f'{stage}-readback.npz')}
            active = np.asarray(record['active_slots'], dtype=bool)
            assert record['handoff']['passed']
            maximum_errors = {}
            with (np.load(files['predecessor_event']) as event, np.load(files['source']) as before,
                  np.load(files['readback']) as after):
                for key in ('actors__bolt', 'actors__nut', 'actors__invisible_bolt_plate'):
                    np.testing.assert_array_equal(before[key][active], event[key][active])
                    maximum_errors[key] = float(np.abs(before[key][active] - after[key][active]).max())
                    assert maximum_errors[key] <= 2e-5
            stage_results[stage]['handoff_raw'] = {key: dict(file=rel(file), sha256=digest(file))
                                                   for key, file in files.items()}
            stage_results[stage]['handoff_maximum_actor_absolute_errors'] = maximum_errors
    return stage_results


def measurements(path, stage, receipt):
    actor = 'bolt' if stage == 'PickBolt' else 'free_nut'
    with np.load(path.with_name(stage + '.npz')) as data, np.load(path.with_name(stage + '-initial.npz')) as initial:
        initial_name = 'actors__bolt' if stage == 'PickBolt' else 'actors__nut'
        samples = data[actor][:, :, :3].astype(float)
        start = initial[initial_name][:, :3].astype(float)
        axis = np.repeat([[-.12, 0]], len(receipt['seeds']), axis=0) if stage == 'PickBolt' else data['bolt'][0, :, :2]
        lift = (samples[:, :, 2] - start[None, :, 2]) * 1000
        lift_from_first_frame = (samples[:, :, 2] - samples[0, :, 2]) * 1000
        travel = np.linalg.norm(samples[:, :, :2] - start[None, :, :2], axis=-1) * 1000
        gap = np.linalg.norm(samples[:, :, :2] - axis[None, :, :], axis=-1) * 1000
        rows = []
        for slot, seed in enumerate(receipt['seeds']):
            first_native = receipt['stages'][stage]['first_native'][slot]
            stop = first_native - 1 if stage == 'SeatNut' and first_native else len(samples)
            # SeatNut parks the loose Actor after native engagement and publishes the threaded articulation.
            assert stop > 0
            rows.append(dict(seed=seed, initial_xy_mm=(start[slot, :2] * 1000).tolist(),
                         last_loose_actor_measurement_frame=stop,
                         max_lift_mm=float(lift[:stop, slot].max()), peak_lift_frame=int(lift[:stop, slot].argmax()) + 1,
                         max_lift_from_first_frame_mm=float(lift_from_first_frame[:stop, slot].max()),
                         max_travel_mm=float(travel[:stop, slot].max()), nearest_axis_mm=float(gap[:stop, slot].min()),
                         nearest_axis_frame=int(gap[:stop, slot].argmin()) + 1))
        return rows


def audit(folder):
    ledger = read(folder / 'decisions.json')
    roster = read(folder / 'roster.json')
    role = 'nut' if folder.name.startswith('nut') else 'bolt'
    target = 'SeatNut' if role == 'nut' else 'PickBolt'
    cuda_root = folder
    case_prefix = '*'
    if folder.name in ('nut-right-p176', 'nut-right-p181'):
        cuda_root = folder.parent / 'audit-p181-p176'
        case_prefix = 'inward-' + folder.name.rsplit('-', 1)[-1] + '-*'
    gpu_runs = sorted(cuda_root.glob(f'runs/{case_prefix}/shared/cuda-forward/summary.json'))
    contact_paths = [
        *sorted(folder.glob('runs/*/shared/cpu-*/contacts.json')),
        *sorted(folder.glob('contact-recheck/*/shared/cpu-*/contacts.json')),
    ]
    cpu_runs = []
    seen_cpu_receipts = set()
    for contact_path in contact_paths:
        summary = contact_path.with_name('summary.json')
        receipt = read(summary)
        identity = (receipt['case'], tuple(receipt['seeds']), digest(summary))
        if identity in seen_cpu_receipts:
            continue
        seen_cpu_receipts.add(identity)
        cpu_runs.append(summary)
    results = []
    for path in [*gpu_runs, *cpu_runs]:
        receipt = read(path)
        case = receipt['case']
        source = folder / 'sources' / case / 'commands.npz'
        manifest_path = source.with_name('manifest.json')
        manifest = read(manifest_path)
        site = roster['sites'][manifest['registered_id']]
        assert receipt['layout'] == manifest['layout'] == site['layout']
        assert receipt['frozen_source_sha256'] == manifest['commands_sha256'] == digest(source)
        stages = stage_traces(path, source, receipt)
        evidence = dict(case=case, site=site['id'], xy_mm=site['xy_mm'], yaw_deg=site['angle'],
                        receipt=rel(path), receipt_sha256=digest(path), source=rel(manifest_path),
                        source_sha256=manifest['commands_sha256'], stages=stages)
        if target in stages:
            grade = inspect(path, receipt, dict(id=site['id'], obj=role, x=site['xy_mm'][0], y=site['xy_mm'][1],
                            yaw=site['angle']), preselected_layout=site['layout'])
            evidence['rows'] = [{**g, **m} for g, m in zip(grade, measurements(path, target, receipt))]
        if path in gpu_runs:
            sdk = verified_sdk(path.parent, receipt, 'cuda-forward')
            assert sdk and receipt['seeds'] == [717, 1917]
            sdk['file'] = rel(path.with_name('sdk.json'))
            evidence['sdk'] = sdk
        else:
            contact = path.with_name('contacts.json')
            raw = path.with_name('contacts-by-substep.json.gz')
            details = read(contact)
            assert details['stage_summary_sha256'] == evidence['receipt_sha256']
            assert details['contacts_sha256'] == digest(raw)
            assert details['frozen_source_sha256'] == evidence['source_sha256']
            assert details['seed'] == receipt['seeds'][0]
            evidence['contacts'] = dict(receipt=rel(contact), receipt_sha256=digest(contact),
                raw=rel(raw), raw_sha256=digest(raw), target_stage_partners=details['contact_partners'].get(target))
        results.append(evidence)
    groups = {name: {**{k: row[k] for k in ('N', 'T', 'state')},
                      **{k: len(row[k]) for k in ('F', 'P', 'U')}}
              for name, row in ledger['groups'].items()}
    return dict(edge=folder.name, state=ledger['state'], groups=groups,
                cpu_trials=len(cpu_runs), same_card_cuda_trials=len(gpu_runs), results=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('edge', choices=EDGES)
    args = parser.parse_args()
    folder = ROOT / 'inward' / args.edge
    result = audit(folder)
    store(folder / 'contact-recheck.json', result)
    print(json.dumps({key: value for key, value in result.items() if key != 'results'}, ensure_ascii=True))


if __name__ == '__main__':
    main()
