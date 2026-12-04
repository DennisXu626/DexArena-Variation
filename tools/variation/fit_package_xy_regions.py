"""Conservative simple <=8-edge proposals from completed task rollouts.

Only grid cells whose four corners pass every applicable task are used. A
convex hull is never allowed to bridge an untested/failed cell. Simple
orthogonal unions may be concave, preserving more measured support. Candidate
boundaries and interiors are emitted for further action validation, not random
sampling. Convex fallbacks use eight fixed normal directions; orthogonal
rectangles are optimized over all supported grid intervals with an inset.
"""
import argparse
import json
import hashlib
from pathlib import Path
import numpy as np
from package_xy_rectangle import inscribed_rectangle, area


def clip(poly,n,b):
    output=[]
    for a,c in zip(poly,np.roll(poly,-1,axis=0)):
        da=np.dot(n,a)-b;dc=np.dot(n,c)-b
        if da<=1e-9:output.append(a)
        if (da<0<dc) or (dc<0<da):output.append(a+(c-a)*da/(da-dc))
    return np.array(output).reshape(-1,2)


def intersection_area(poly,lo,hi):
    for n,b in [([1,0],hi[0]),([-1,0],-lo[0]),([0,1],hi[1]),([0,-1],-lo[1])]:
        poly=clip(poly,n,b)
        if len(poly)<3:return 0.
    return area(poly)


def inside(point,poly):
    x,y=point;hit=False
    for a,b in zip(poly,np.roll(poly,-1,axis=0)):
        ab=b-a;ap=np.asarray(point)-a
        if abs(ab[0]*ap[1]-ab[1]*ap[0])<1e-7 and np.dot(ap,ap-ab)<=1e-7:return True
        if (a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:hit=not hit
    return hit


def orthogonal_support(xs,ys,passed,required_point=None,margin=.5):
    cells={(i,j) for i in range(len(xs)-1) for j in range(len(ys)-1)
           if all((xs[x],ys[y]) in passed for x,y in ((i,j),(i+1,j),(i+1,j+1),(i,j+1)))}
    unseen=set(cells);best=None
    while unseen:
        seed=unseen.pop();component={seed};stack=[seed]
        while stack:
            i,j=stack.pop()
            for q in ((i-1,j),(i+1,j),(i,j-1),(i,j+1)):
                if q in unseen:unseen.remove(q);component.add(q);stack.append(q)
        edges=set()
        for i,j in component:
            v=[(i,j),(i+1,j),(i+1,j+1),(i,j+1)]
            for a,b in zip(v,v[1:]+v[:1]):
                if (b,a) in edges:edges.remove((b,a))
                else:edges.add((a,b))
        outgoing={}
        for a,b in edges:outgoing.setdefault(a,[]).append(b)
        if any(len(v)!=1 for v in outgoing.values()):continue
        start=min(outgoing);walk=[start];current=start
        for _ in range(len(edges)):
            current=outgoing[current][0]
            if current==start:break
            walk.append(current)
        if current!=start or len(walk)!=len(edges):continue  # Reject holes and touching loops.
        poly=np.array([[xs[i],ys[j]] for i,j in walk],float)
        changed=True
        while changed and len(poly)>3:
            changed=False
            for i in range(len(poly)):
                a=poly[i]-poly[i-1];b=poly[(i+1)%len(poly)]-poly[i]
                if abs(a[0]*b[1]-a[1]*b[0])<1e-8:
                    poly=np.delete(poly,i,axis=0);changed=True;break
        if len(poly)>8 or (required_point is not None and not inside(required_point,poly)):continue
        rectangle=None
        for i in range(len(xs)-1):
            for k in range(i+1,len(xs)):
                for j in range(len(ys)-1):
                    for l in range(j+1,len(ys)):
                        if not all((u,v) in component for u in range(i,k) for v in range(j,l)):continue
                        lo=np.array([xs[i],ys[j]])+margin;hi=np.array([xs[k],ys[l]])-margin
                        if np.any(hi<=lo):continue
                        value=float(np.prod(hi-lo))
                        if rectangle is None or value>rectangle['area']:
                            rv=np.array([lo,[hi[0],lo[1]],hi,[lo[0],hi[1]]])
                            rectangle={'vertices':rv.tolist(),'x':[float(lo[0]),float(hi[0])],
                                'y':[float(lo[1]),float(hi[1])],'area':value,'polygon_area':area(poly),
                                'inward_margin':margin,'margin_metric':'L_inf',
                                'method':'maximum padded axis-aligned rectangle over all supported grid intervals'}
        if best is None or area(poly)>area(best[0]):best=(poly,rectangle,component)
    return best


def fit(xs,ys,passed,required_point=None):
    fit.last_search={'nodes':0,'complete':True,'limit':50000}
    normals=np.array([[1,0],[-1,0],[0,1],[0,-1],[1,1],[-1,-1],[1,-1],[-1,1]],float)
    normals/=np.linalg.norm(normals,axis=1)[:,None]
    bad=[];good=[]
    for x0,x1 in zip(xs[:-1],xs[1:]):
        for y0,y1 in zip(ys[:-1],ys[1:]):
            corners=np.array([[x0,y0],[x1,y0],[x1,y1],[x0,y1]])
            (good if all(tuple(p) in passed for p in corners) else bad).append((np.array([x0,y0]),np.array([x1,y1])))
    if not good:return None
    seeds=[(lo+hi)/2 for lo,hi in good];best=None
    for seed in seeds:
        poly=np.array([[xs[0],ys[0]],[xs[-1],ys[0]],[xs[-1],ys[-1]],[xs[0],ys[-1]]],float)
        # Each chosen plane removes a bad cell and preserves an interior seed.
        for _ in range(len(bad)+1):
            overlaps=[(lo,hi) for lo,hi in bad if intersection_area(poly,lo,hi)>1e-7]
            if not overlaps:break
            options=[]
            for lo,hi in overlaps:
                corners=np.array([lo,hi,[lo[0],hi[1]],[hi[0],lo[1]]])
                for n in normals:
                    b=float(np.min(corners@n))
                    if np.dot(n,seed)>=b-1e-8:continue
                    cut=clip(poly,n,b)
                    if len(cut)>=3:options.append((area(cut),cut))
            if not options:poly=np.empty((0,2));break
            poly=max(options,key=lambda v:v[0])[1]
        if len(poly)<3 or any(intersection_area(poly,lo,hi)>1e-6 for lo,hi in bad):continue
        # Remove collinear vertices; at most eight distinct normal constraints.
        changed=True
        while changed and len(poly)>3:
            changed=False
            for i in range(len(poly)):
                a=poly[i]-poly[i-1];b=poly[(i+1)%len(poly)]-poly[i]
                if abs(a[0]*b[1]-a[1]*b[0])<1e-8:
                    poly=np.delete(poly,i,axis=0);changed=True;break
        if len(poly)>8:raise AssertionError('more than eight edges')
        if best is None or area(poly)>area(best):best=poly
    # Improve the greedy lower bound by searching the finite family of
    # separating halfplanes. Prune any branch whose remaining area cannot
    # beat the best polygon, rather than committing to the first local cut.
    if required_point is not None and best is not None:
        from scipy.spatial import ConvexHull
        eq=ConvexHull(best).equations
        if np.any(eq[:,:2]@np.asarray(required_point)+eq[:,2]>1e-7):best=None
    start=np.array([[xs[0],ys[0]],[xs[-1],ys[0]],[xs[-1],ys[-1]],[xs[0],ys[-1]]],float)
    seen=set();search_nodes=0;search_limit=50000
    def search(poly,bounds):
        nonlocal best,search_nodes
        search_nodes+=1
        if search_nodes>search_limit:return
        current=area(poly)
        if best is not None and current<=area(best)+1e-7:return
        key=tuple(np.round(bounds,9))
        if key in seen:return
        seen.add(key)
        overlaps=[(intersection_area(poly,lo,hi),lo,hi) for lo,hi in bad]
        overlaps=[v for v in overlaps if v[0]>1e-7]
        if not overlaps:best=poly;return
        _,lo,hi=max(overlaps,key=lambda v:v[0])
        corners=np.array([lo,hi,[lo[0],hi[1]],[hi[0],lo[1]]])
        options=[]
        for i,n in enumerate(normals):
            b=float(np.min(corners@n))
            if required_point is not None and np.dot(n,required_point)>b+1e-8:continue
            cut=clip(poly,n,b)
            if len(cut)<3:continue
            cut_area=area(cut)
            if best is not None and cut_area<=area(best)+1e-7:continue
            new_bounds=bounds.copy();new_bounds[i]=min(new_bounds[i],b)
            options.append((cut_area,cut,new_bounds))
        for _,cut,new_bounds in sorted(options,key=lambda v:v[0],reverse=True):search(cut,new_bounds)
    search(start,np.repeat(np.inf,8))
    fit.last_search={'nodes':search_nodes,'complete':search_nodes<=search_limit,'limit':search_limit}
    if best is not None:
        changed=True
        while changed and len(best)>3:
            changed=False
            for i in range(len(best)):
                a=best[i]-best[i-1];b=best[(i+1)%len(best)]-best[i]
                if abs(a[0]*b[1]-a[1]*b[0])<1e-8:
                    best=np.delete(best,i,axis=0);changed=True;break
        assert len(best)<=8
    return best


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--extra-long',type=Path,action='append',default=[])
    p.add_argument('--plate-pose-guard',action='store_true');args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    reports={s:json.loads((args.root/s/'report.json').read_text()) for s in ('open','extract','long')}
    if any(report.get('status')!='completed' for report in reports.values()):
        raise ValueError('all task reports must be completed before fitting')
    accepted={};allcoords={};pose_errors={}
    entries=[(stage,report,False) for stage,report in reports.items()]+[('long',json.loads(path.read_text()),True) for path in args.extra_long]
    for stage,report,extra in entries:
        for pt in report['points']:
            if pt.get('object') is None:continue
            if pt.get('fit_grid') is False:continue
            obj=pt['object'];x,y=map(float,pt['offset_cm']);key=(obj,x,y)
            if extra and (x,y) not in allcoords.get(obj,set()):continue
            allcoords.setdefault(obj,set()).add((x,y))
            old=accepted.setdefault(key,{}).get(stage,False)
            accepted[key][stage]=old or (pt.get('status')=='completed' and bool(pt.get('task_success')) and bool(pt.get('final_success')))
            if stage=='extract' and pt.get('max_pose_ik_error_m') is not None:
                pose_errors[key]=float(pt['max_pose_ik_error_m'])
    result={'status':'candidate_requires_boundary_and_joint_validation','units':'cm',
            'frame':'offset from native world XY; apple_local offset from box root',
            'method':'largest supported simple orthogonal cell union with <=8 edges when available, compared with eight-normal convex search; not a global physical maximum proof',
            'objects':{}}
    result['extra_long_reports']=[str(path) for path in args.extra_long]
    result['fitter_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    result['input_report_sha256']={str(args.root/stage/'report.json'):hashlib.sha256((args.root/stage/'report.json').read_bytes()).hexdigest() for stage in reports}
    result['input_report_sha256'].update({str(path):hashlib.sha256(path.read_bytes()).hexdigest() for path in args.extra_long})
    plan={'status':'fixed_validation_points_not_sampling_policy','points':[]}
    for obj,coords in allcoords.items():
        needed=('open','extract','long') if obj=='box' else ('extract','long')
        passed={xy for xy in coords if all(accepted[(obj,*xy)].get(s,False) for s in needed)}
        xs=sorted({v[0] for v in coords});ys=sorted({v[1] for v in coords})
        required=np.zeros(2) if xs[0]<=0<=xs[-1] and ys[0]<=0<=ys[-1] else None
        poly=fit(xs,ys,passed,required_point=required)
        orthogonal=orthogonal_support(xs,ys,passed,required_point=required)
        use_orthogonal=orthogonal is not None and (poly is None or area(orthogonal[0])>=area(poly)-1e-7)
        if use_orthogonal:poly=orthogonal[0]
        pose_guard=None
        if args.plate_pose_guard and obj=='plate' and poly is not None and len(xs)>1 and len(ys)>1:
            corner=(xs[-1],ys[-1]);a=np.array([xs[-1],ys[-2]]);b=np.array([xs[-2],ys[-1]])
            error=pose_errors.get((obj,*corner),0)
            adjacent=[pose_errors.get((obj,*tuple(v)),float('inf')) for v in (a,b)]
            if error>.01 and max(adjacent)<=.01 and tuple(a) in passed and tuple(b) in passed:
                normal=np.array([ys[-1]-ys[-2],xs[-1]-xs[-2]])
                bound=float(normal@a)
                poly=clip(poly,normal,bound);use_orthogonal=False
                pose_guard={'excluded_offset_corner_cm':list(corner),'corner_pose_error_m':error,
                    'adjacent_pose_errors_m':adjacent,'normal':normal.tolist(),'bound':bound,
                    'reason':'conservative pose-quality guard; excluded corner did succeed at the native task predicate'}
        record={'applicable_tasks':list(needed),'tested_points':len(coords),'all_task_pass_points':len(passed),
                'polygon':None,'rectangle':None}
        record['finite_cut_search']=getattr(fit,'last_search',{})
        record['retain_native']=required is not None
        record['shape_kind']='orthogonal_simple' if use_orthogonal else 'convex'
        record['pose_quality_guard']=pose_guard
        result['objects'][obj]=record
        if poly is None:continue
        record['polygon']=poly.tolist();record['area_cm2']=area(poly)
        if use_orthogonal:record['rectangle']=orthogonal[1]
        else:
            try:record['rectangle']=inscribed_rectangle(poly,margin=.5)
            except ValueError as exc:record['rectangle_unavailable']=str(exc)
        samples=set()
        representative={tuple(np.round(v,4)) for v in poly}
        if record.get('rectangle'):
            rv=np.array(record['rectangle']['vertices'])
            representative.update(tuple(np.round(v,4)) for v in rv)
            representative.add(tuple(np.round(rv.mean(0),4)))
        for a,b in zip(poly,np.roll(poly,-1,axis=0)):
            for t in np.linspace(0,1,int(np.ceil(np.linalg.norm(b-a)/3))+1):samples.add(tuple(np.round(a+t*(b-a),4)))
        for x in np.arange(poly[:,0].min(),poly[:,0].max()+1e-6,5):
            for y in np.arange(poly[:,1].min(),poly[:,1].max()+1e-6,5):
                if inside([x,y],poly):samples.add((round(x,4),round(y,4)))
        if inside([0,0],poly):representative.add((0.,0.))
        samples.update(representative)
        for i,xy in enumerate(sorted(samples)):
            plan['points'].append({'id':f'{obj}_validation_{i:03d}','object':obj,'offset_cm':list(xy),
                                  'stages':['open','extract'] if obj=='box' else ['extract'],
                                  'long_validate':xy in representative,'fit_grid':False})
    # Always include the common native box action needed by Long composition.
    if not any(p['object']=='box' and np.linalg.norm(p['offset_cm'])<1e-8 for p in plan['points']):
        plan['points'].append({'id':'box_native','object':'box','offset_cm':[0,0],'stages':['open','extract'],
                              'long_validate':True,'fit_grid':False})
    (args.output/'REGIONS_PROPOSED.json').write_text(json.dumps(result,indent=2)+'\n')
    (args.output/'VALIDATION_PLAN.json').write_text(json.dumps(plan,indent=2)+'\n')
    print(json.dumps(result))


if __name__=='__main__':main()
