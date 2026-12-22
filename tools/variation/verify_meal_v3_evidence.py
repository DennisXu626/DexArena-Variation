"""Audit saved v3 pose readbacks against CSV rows and task source hashes."""
import csv
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / 'docs/variation/evidence'
TASKS = {'open': 'OpenLunchBox', 'bread': 'PlaceBread', 'scoop': 'ScoopTomato', 'long': 'Long'}
COLUMNS = {'box': 'box_xy_m', 'plate': 'plate_xy_m', 'bread': 'bread_xy_m',
           'spoon': 'spoon_xy_m', 'ball_local': 'tomato_local_xy_m'}


def main():
    tables = []
    for version in (2, 3):
        with (EVIDENCE / f'meal_vr_rectangle_v{version}/VR_CORNERS.csv').open() as handle:
            rows = list(csv.DictReader(handle))
        table = {r['id']: r for r in rows}
        assert len(table) == len(rows), 'Duplicate point IDs'
        tables.append(table)
    old, new = tables
    changed = {key for key in new if new[key] != old[key]}
    expected = {(stage, key) for stage, task in TASKS.items() for key in changed
                if task in new[key]['tasks'].split('|')}
    payload = json.loads((EVIDENCE / 'meal_vr_rectangle_v3/RESET_READBACKS.json').read_text())
    csv_path = EVIDENCE / 'meal_vr_rectangle_v3/VR_CORNERS.csv'
    assert hashlib.sha256(csv_path.read_bytes()).hexdigest() == payload['csv_sha256']
    seen = set()
    total_readbacks = 0
    for job in payload['jobs']:
        request = job['request']
        stage, key = request['task'], request['point_id']
        assert (stage, key) not in seen
        seen.add((stage, key))
        assert request['csv_row'] == new[key]
        for name, layout_key in COLUMNS.items():
            expected_xy = [float(new[key][f'{name}_{a}_cm']) / 100 for a in 'xy']
            assert request['layout_m'][layout_key] == expected_xy
        for file, digest in request['source_sha256'].items():
            if file.startswith('tasks/'):
                assert hashlib.sha256((ROOT / file).read_bytes()).hexdigest() == digest, file
        assert len(job['readbacks']) == 3
        for rb in job['readbacks']:
            assert rb['positions_match'] and not rb['missing']
            for name, layout_key in COLUMNS.items():
                if stage == 'open' and name not in ('box', 'spoon'):
                    continue
                if stage == 'scoop' and name == 'bread':
                    assert rb['objects']['bread']['on_plate']
                    continue
                actor = 'ball_food' if name == 'ball_local' else name
                xy = rb['objects'][actor]['world_xyz_wxyz_m'][:2]
                if name == 'ball_local':
                    xy = [x-b for x,b in zip(xy, rb['objects']['box']['world_xyz_wxyz_m'][:2])]
                error = math.dist(xy, request['layout_m'][layout_key])
                assert error <= 1e-5, (stage, key, name, error)
                assert abs(error-rb['xy_error_m'][layout_key]) <= 1e-12
            total_readbacks += 1
    assert seen == expected
    for stage in TASKS:
        n = sum(s == stage for s, _ in seen)
        print(f'{stage}: {n}/{n} saved jobs verified')
    assert total_readbacks == payload['readbacks_total']
    print(f'Total: {len(seen)}/{len(expected)} jobs, {total_readbacks}/{total_readbacks} readbacks')
    print('Saved initial poses only. No new simulation or task-success evaluation.')


if __name__ == '__main__':
    main()
