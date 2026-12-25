"""Conservative supported-cell polygon and inset-rectangle geometry.

Pure geometry reused from the Package XY workflow; never promotes IK to task success.
"""

import numpy as np

from scipy.optimize import minimize

from scipy.spatial import ConvexHull

def area(vertices):
    p=np.asarray(vertices,float)
    return abs(float(np.sum(p[:,0]*np.roll(p[:,1],-1)-p[:,1]*np.roll(p[:,0],-1))))/2

def inscribed_rectangle(vertices,margin=0.):
    p=np.asarray(vertices,float)
    if p.ndim!=2 or p.shape[1]!=2 or len(p)<3 or not np.isfinite(p).all():
        raise ValueError('finite Nx2 polygon required')
    if margin<0:raise ValueError('inward margin must be non-negative')
    hull=ConvexHull(p)
    if abs(hull.volume-area(p))>1e-8*max(1,hull.volume):
        raise ValueError('polygon must be convex and vertices must be boundary ordered')
    # Each normalized halfplane is a*x+b*y+c <= 0.
    a=hull.equations[:,:2];b=-hull.equations[:,2]-margin
    # For centre c and positive half-widths h, all four rectangle corners are
    # inside iff a*c + |a|*h <= b. Max log(hx)+log(hy) is a concave objective
    # on this convex constraint set, so its optimum maximizes rectangle area.
    m=np.column_stack([a,np.abs(a)])
    center=p.mean(0);slack=b-a@center
    if slack.min()<=0:raise ValueError('margin leaves no feasible centroid; reduce margin or use a larger polygon')
    initial=np.r_[center, np.repeat(slack.min()/4,2)]
    def fun(x):return -np.log(x[2])-np.log(x[3])
    def jac(x):return np.array([0.,0.,-1/x[2],-1/x[3]])
    result=minimize(fun,initial,jac=jac,method='SLSQP',
        bounds=[(None,None),(None,None),(1e-8,None),(1e-8,None)],
        constraints={'type':'ineq','fun':lambda x:b-m@x,'jac':lambda x:-m},
        options={'ftol':1e-11,'maxiter':500})
    if not result.success or (b-m@result.x).min() < -1e-7:
        raise RuntimeError('rectangle solver failed: '+result.message)
    c=result.x[:2];h=result.x[2:]
    corners=np.array([c+[-h[0],-h[1]],c+[h[0],-h[1]],c+h,c+[-h[0],h[1]]])
    assert np.max(corners@a.T-b)<=1e-7
    return {'vertices':corners.tolist(),'x':[float(c[0]-h[0]),float(c[0]+h[0])],
            'y':[float(c[1]-h[1]),float(c[1]+h[1])], 'area':float(4*np.prod(h)),
            'polygon_area':float(hull.volume),'inward_margin':margin}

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
