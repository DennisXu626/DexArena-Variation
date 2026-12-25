"""Deterministic boundary combinations, plus analytic all-combination geometry.

This is a finite validation plan, not a random sampling policy.
"""
import argparse
import json
from pathlib import Path
import numpy as np


def main():
    p=argparse.ArgumentParser();p.add_argument('--regions',type=Path,required=True)
    p.add_argument('--geometry',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();r=json.loads(args.regions.read_text());g=json.loads(args.geometry.read_text())
    nbox=np.array(g['native_box']);nplate=np.array(g['native_plate']);cases=[];seen=set()
    def add(tag,box,plate,apple):
        key=tuple(np.round(np.r_[box,plate,apple],7))
        if key in seen:return
        seen.add(key);cases.append({'id':f'joint_{tag}_{len(cases):03d}','object':'layout','offset_cm':[0,0],
            'stages':['extract'],'fit_grid':False,'long_validate':True,
            'layout_overrides_cm':{'box_xy':(nbox+box).tolist(),'plate_xy':(nplate+plate).tolist(),'apple_local_xy':list(apple)}})
    rect={obj:np.array(r['objects'][obj]['rectangle']['vertices']) for obj in ('box','plate','apple_local')}
    poly={obj:np.array(r['objects'][obj]['polygon']) for obj in rect}
    for i,box in enumerate(rect['box']):
        for j,plate in enumerate(rect['plate']):add('rectangle',box,plate,rect['apple_local'][(i+j)%4])
    add('rectangle_centers',rect['box'].mean(0),rect['plate'].mean(0),rect['apple_local'].mean(0))
    add('native',np.zeros(2),np.zeros(2),np.zeros(2))
    directions=np.array([[1,0],[-1,0],[0,1],[0,-1],[1,1],[1,-1],[-1,1],[-1,-1]])
    for i,d in enumerate(directions):
        add('polygon_extreme',poly['box'][np.argmin(poly['box']@d)],
            poly['plate'][np.argmax(poly['plate']@d)],poly['apple_local'][i%len(poly['apple_local'])])
    pairs=[(np.linalg.norm((a+nbox+c)-(b+nplate)),a,b) for a in poly['box'] for b in poly['plate'] for c in poly['apple_local']]
    _,box,plate=max(pairs,key=lambda v:v[0])
    for apple in poly['apple_local']:add('longest_transfer',box,plate,apple)
    # Generate the opening action once for each distinct box root, since that
    # subtask loads neither plate nor apple.
    opens=[];open_seen=set()
    for case in cases:
        xy=np.array(case['layout_overrides_cm']['box_xy']);key=tuple(np.round(xy,7))
        if key in open_seen:continue
        open_seen.add(key);opens.append({'id':f'joint_open_{len(opens):03d}','object':'box',
            'offset_cm':(xy-nbox).tolist(),'stages':['open'],'fit_grid':False,'long_validate':False})
    box_world=poly['box']+nbox;plate_world=poly['plate']+nplate
    bb=np.array(g['objects']['box']['local_bounds']);pb=np.array(g['objects']['plate']['local_bounds'])
    box_bounds=np.array([box_world.min(0)+bb[0],box_world.max(0)+bb[1]])
    plate_bounds=np.array([plate_world.min(0)+pb[0],plate_world.max(0)+pb[1]])
    table=np.array([[-42.450020474,-120.90002076],[78.450021905,120.90002076]])
    gap=float(plate_bounds[0,1]-box_bounds[1,1])
    table_margin=min(float(np.minimum(box_bounds[0]-table[0],table[1]-box_bounds[1]).min()),
                     float(np.minimum(plate_bounds[0]-table[0],table[1]-plate_bounds[1]).min()))
    support=np.array(g['objects']['apple_local']['support_bounds'])
    apple_safe=bool(np.all(poly['apple_local'].min(0)>=support[0]) and np.all(poly['apple_local'].max(0)<=support[1]))
    if gap<3 or table_margin<3 or not apple_safe:raise ValueError('independent polygon geometry does not meet margins')
    report={'status':'fixed_joint_validation_plan_not_sampling_policy','points':opens+cases,
        'analytic_geometry':{'box_full_mechanical_sweep_vs_plate_gap_cm':gap,'minimum_table_margin_cm':table_margin,
            'apple_inside_2cm_wall_margin_domain':apple_safe,'all_polygon_combinations_static_xy_covered':True,
            'limits':'Source geometry with fixed yaw; task actions are tested only on the finite listed combinations.'},
        'coverage':{'open_positions':len(opens),'joint_layouts':len(cases),
            'rectangle_box_plate_corner_pairs':16,'other_cases':'polygon directional extremes, farthest transfer with all apple corners, native and rectangle centers'}}
    args.output.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report['coverage']))


if __name__=='__main__':main()
