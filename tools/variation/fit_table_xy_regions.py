"""Fit conservative supported-cell regions; emit finite validation plans.

No convex hull may bridge cells lacking four physically successful corners.
This output is a proposal pending boundary, continuous Long and joint checks.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from summarize_table_xy import physically_passed
from table_xy_supported_regions import area,fit,inside,inscribed_rectangle,orthogonal_support


def equal_layout(a,b):
    return all(np.allclose(a[key],b[key],atol=1e-8,rtol=0) for key in ('pan_xy','bin_xy','debris_xy'))


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True)
    p.add_argument('--plans',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--repair',type=Path,action='append',default=[]);args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    names=('pan','bin','debris_1','debris_2','debris_3')
    plans={name:json.loads((args.plans/(name+'.json')).read_text()) for name in names}
    expected={row['id']:row for plan in plans.values() for row in plan['points']}
    baselines={};accepted={};used={};inputs={};manifest=None
    paths=sorted(args.root.glob('coarse-*-results-*/pick/report.json'))+sorted(args.root.glob('coarse-*-results-*/dump/report.json'))
    paths += [root/'report.json' for root in args.repair]
    for path in paths:
        report=json.loads(path.read_text())
        if report.get('status')!='completed':raise ValueError('incomplete report: '+str(path))
        if manifest is None:manifest=report['source_sha256']
        if manifest!=report['source_sha256']:raise ValueError('task/robot/physics source mismatch')
        stage=report.get('stage');inputs[str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
        for row in report['points']:
            ident=row['id']
            if ident not in expected or stage not in expected[ident]['stages']:continue
            if ident in baselines and not equal_layout(baselines[ident],row['requested']):
                raise ValueError('repair changed layout: '+ident)
            baselines.setdefault(ident,row['requested'])
            passed=physically_passed(row,stage) and row.get('max_pose_error_m',float('inf'))<=.005
            if passed:
                accepted.setdefault(ident,set()).add(stage)
                used[(ident,stage)]={'report':str(path),'sha256':inputs[str(path)],'max_pose_error_m':row['max_pose_error_m']}
    result={'status':'short_supported_candidate_requires_boundary_long_and_joint_validation','units':'cm',
        'frame':'world XY of actor roots, fixed built orientation','objects':{},'source_sha256':manifest,
        'input_report_sha256':inputs,'fitter_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'limits':['finite supported cells, not a global maximum or continuum guarantee',
                  'single migrated trajectory failure is not proof of physical infeasibility']}
    validation={'status':'finite_validation_points_not_sampling_policy','points':[]}
    nominal={'pan':np.array([-12.,-52.]),'bin':np.array([-12.,4.])}
    anchor=np.array(plans['pan']['anchor_debris_xy_m'])*100
    for i in range(3):nominal[f'debris_{i+1}']=anchor[i]
    for name,plan in plans.items():
        good=set();coords={};support=[]
        for row in plan['points']:
            xy=tuple(np.round(np.array(row['world_xy_m'])*100,7));coords[row['id']]=xy
            if all(stage in accepted.get(row['id'],set()) for stage in row['stages']):
                good.add(xy);support.append({'id':row['id'],'xy_cm':xy,'sources':{stage:used[(row['id'],stage)] for stage in row['stages']}})
        xs=sorted({xy[0] for xy in coords.values()});ys=sorted({xy[1] for xy in coords.values()})
        required=nominal[name] if xs[0]<=nominal[name][0]<=xs[-1] and ys[0]<=nominal[name][1]<=ys[-1] else None
        poly=fit(xs,ys,good,required_point=required)
        orthogonal=orthogonal_support(xs,ys,good,required_point=required)
        use_orthogonal=orthogonal is not None and (poly is None or area(orthogonal[0])>=area(poly)-1e-7)
        if use_orthogonal:poly=orthogonal[0]
        if poly is None:
            result['objects'][name]={'polygon':None,'rectangle':None,'passed':len(good),'tested':len(coords),
                'reason':'no four-corner supported simple region satisfying the anchor requirement','support':support,
                'nominal_xy_cm':nominal[name].tolist(),'tested_xy_cm':list(coords.values())}
            continue
        rect=orthogonal[1] if use_orthogonal else inscribed_rectangle(poly,.5)
        result['objects'][name]={'polygon':poly.tolist(),'rectangle':rect,'area_cm2':area(poly),
            'edge_count':len(poly),'shape_kind':'orthogonal_simple' if use_orthogonal else 'convex',
            'passed':len(good),'tested':len(coords),'support':support}
        result['objects'][name].update(nominal_xy_cm=nominal[name].tolist(),tested_xy_cm=list(coords.values()))
        points={}
        def add(xy,tag,long=False):
            key=tuple(np.round(xy,7));entry=points.setdefault(key,{'tags':[],'long_validate':False})
            entry['tags'].append(tag);entry['long_validate']|=long
        for a,b in zip(poly,np.roll(poly,-1,axis=0)):
            steps=max(1,int(np.ceil(np.linalg.norm(b-a)/3)))
            for k in range(steps):add(a+(b-a)*k/steps,'boundary',k==0)
        for x in np.arange(poly[:,0].min()+2.5,poly[:,0].max(),5):
            for y in np.arange(poly[:,1].min()+2.5,poly[:,1].max(),5):
                if inside((x,y),poly):add(np.array([x,y]),'interior')
        for xy in rect['vertices']:add(np.array(xy),'rectangle_corner',True)
        add(np.mean(rect['vertices'],axis=0),'rectangle_center',True)
        for xy,metadata in points.items():
            validation['points'].append({'id':f'{name}_validation_{len(validation["points"]):03d}',
                'object':name,'offset_cm':(np.array(xy)-nominal[name]).tolist(),'world_xy_cm':xy,
                'stages':['pick'] if name.startswith('debris') else ['pick','dump'],
                'fit_grid':False,**metadata})
    (args.output/'REGIONS_PROPOSED.json').write_text(json.dumps(result,indent=2)+'\n')
    (args.output/'VALIDATION_PLAN.json').write_text(json.dumps(validation,indent=2)+'\n')
    print(json.dumps({name:{k:v for k,v in row.items() if k in ('edge_count','area_cm2','passed','tested','reason')}
                      for name,row in result['objects'].items()}))


if __name__=='__main__':main()
