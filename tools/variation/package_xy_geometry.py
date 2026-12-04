"""Fixed-yaw Package XY exploration inputs. No simulator or random sampler.

Reuse the audited asset parser, stopping before historical domain/report writes.
All coordinates in this file and its output are cm unless explicitly suffixed.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def geometry():
    path = ROOT / 'tools/variation/design_package_regions.py'
    nodes = []
    for node in ast.parse(path.read_text(encoding='utf-8')).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'DOM' for t in node.targets):
            break
        # Do not create or modify the historical output directory.
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Attribute) and node.value.func.attr == 'mkdir':
            continue
        nodes.append(node)
    ns = {'__file__': str(path)}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), 'exec'), ns)
    return ns


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    g = geometry()
    report = {'version': 'package_xy_v1', 'status': 'geometry_exploration_not_task_validated',
              'units': 'cm', 'yaw_offset_deg': 0, 'native_box': g['native_box'].tolist(),
              'native_plate': g['native_plate'].tolist(), 'margin_cm': 3,
              'source_sha256': {}, 'objects': {}, 'tab_paths': {}}
    table = np.array([[-42.450020474, -120.90002076], [78.450021905, 120.90002076]])
    for name, points in [('box', g['sweep']), ('plate', g['plate'])]:
        bounds = np.array([points[:, :2].min(0), points[:, :2].max(0)])
        if name == 'box':
            bounds += np.array([[-g['error']]*2, [g['error']]*2])
        allowed = np.array([table[0] - bounds[0] + 3, table[1] - bounds[1] - 3])
        report['objects'][name] = {'local_bounds': bounds.tolist(), 'table_support_bounds': allowed.tolist(),
                                  'footprint': points[g['ConvexHull'](points[:, :2]).vertices, :2].tolist()}
    # Fixed apple orientation: do not retain the old full-yaw envelope.
    old = json.loads((ROOT/'docs/variation/evidence/package_regions_v1/DESIGN.json').read_text(encoding='utf-8'))
    inner = np.array(old['apple_inner_walls_xy_cm'])
    a = g['apple']
    report['objects']['apple_local'] = {'inner_walls': inner.tolist(),
        'support_bounds': [list(inner[0]-a[:, :2].min(0)+2), list(inner[1]-a[:, :2].max(0)-2)],
        'footprint': a[g['ConvexHull'](a[:, :2]).vertices, :2].tolist()}
    root_z = (.391345+.02+.004)*g['scale']*100
    for i, name in enumerate(('link_0', 'link_1')):
        center, half, quat = g['ns']['_flap_tab_pose'](g['urdf_path'], name, g['scale'])
        j = g['joints'][name]
        pr, pp = g['parent_transform'](j.find('parent').get('link'))
        origin = j.find('origin')
        r = pr @ g['Rotation'].from_euler('xyz', g['vec'](origin, 'rpy')).as_matrix()
        p = pp + pr @ g['vec'](origin, 'xyz')*g['scale']*100
        entries = []
        for delta in (0, 30, 60, 90, 110):
            q = g['closed'][i] + np.deg2rad(delta)
            jr = g['Rotation'].from_rotvec(g['vec'](j.find('axis'), 'xyz')*q).as_matrix()
            xyz = (np.array(center)*100) @ jr.T @ r.T + p
            xyz[2] += root_z
            entries.append({'delta_deg': delta, 'local_xyz_cm': xyz.tolist()})
        report['tab_paths'][name] = entries
    for p in [* (ROOT/'tasks/package_opening').glob('*.py'), ROOT/'tools/variation/design_package_regions.py']:
        report['source_sha256'][str(p.relative_to(ROOT))] = hashlib.sha256(p.read_bytes()).hexdigest()
    report['asset_sha256'] = old['asset_sha256']
    report['limitations'] = ['Historical shared table bounds; runtime support still needs checking',
        'No reachability, collision-free path, stability or task success claim',
        'No final polygon or sampling rectangle until task validation',
        'Table bounds cover complete flap mechanical sweep; not a required motion prescription']
    (args.output/'geometry.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({k: {n:v for n,v in d.items() if n != 'footprint'} for k,d in report['objects'].items()}))


if __name__ == '__main__':
    main()
