"""Check all-combination initial XY geometry using measured cooked shape bounds.

This does not cover robot paths or prove task feasibility.
"""
import argparse
import hashlib
from itertools import combinations,product
import json
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation


def main():
    p=argparse.ArgumentParser();p.add_argument('--initialization',type=Path,required=True)
    p.add_argument('--measured-point',type=Path,required=True);p.add_argument('--plans',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    native=json.loads(args.initialization.read_text());measured=json.loads(args.measured_point.read_text())
    if not native.get('geometry_complete'):raise ValueError('incomplete runtime collision inspection')
    reference=next(row for row in measured['points'] if row.get('initial',{}).get('table_pose'))
    pose=np.array(reference['initial']['table_pose']);table=np.array(native['geometry']['table']['local_bounds_m'])
    vertices=np.array(list(product(*zip(table[0],table[1]))))
    vertices=vertices@Rotation.from_quat(pose[[4,5,6,3]]).as_matrix().T+pose[:3]
    table=np.array([vertices.min(0),vertices.max(0)])[:,:2]
    bounds={};rows={};min_table=float('inf')
    for name in ('pan','bin','debris_1','debris_2','debris_3'):
        plan=json.loads((args.plans/(name+'.json')).read_text());grid=plan['grid']
        local=np.array(native['geometry']['debris' if name.startswith('debris') else name]['local_bounds_m'])[:,:2]
        xy=np.array([[min(grid['x']),min(grid['y'])],[max(grid['x']),max(grid['y'])]])
        world=xy+local;bounds[name]=world
        margin=float(min((world[0]-table[0]).min(),(table[1]-world[1]).min()));min_table=min(min_table,margin)
        rows[name]={'root_bounds_m':xy.tolist(),'collision_envelope_m':world.tolist(),'table_margin_m':margin}
    pairs=[]
    for a,b in combinations(bounds,2):
        aa,bb=bounds[a],bounds[b];gap=np.maximum(bb[0]-aa[1],aa[0]-bb[1]);axis=int(np.argmax(gap))
        pairs.append({'a':a,'b':b,'axis':'XY'[axis],'guaranteed_initial_gap_m':float(gap[axis])})
    result={'status':'geometry_only_not_task_validated','units':'m','table_world_xy_bounds':table.tolist(),
        'objects':rows,'pairs':pairs,'minimum_table_margin_m':min_table,
        'minimum_pair_gap_m':min(v['guaranteed_initial_gap_m'] for v in pairs),
        'all_table_margins_ge_3cm':min_table>=.03-1e-8,
        'all_pair_gaps_ge_2cm':all(v['guaranteed_initial_gap_m']>=.02-1e-8 for v in pairs),
        'inputs_sha256':{str(path):hashlib.sha256(path.read_bytes()).hexdigest()
            for path in (args.initialization,args.measured_point)}}
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('objects','pairs','inputs_sha256')}))
    if not result['all_table_margins_ge_3cm'] or not result['all_pair_gaps_ge_2cm']:raise SystemExit(1)


if __name__=='__main__':main()
