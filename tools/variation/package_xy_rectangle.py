"""Maximum-area axis-aligned rectangle inside an explicitly supplied convex polygon.

This solves geometry only. The caller must supply the polygon's validation
status; this utility never promotes a proposed region to task-feasible.
Coordinates and inward margin use the same units (normally cm).
"""
import argparse
import json
from pathlib import Path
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


def main():
    p=argparse.ArgumentParser();p.add_argument('--input',type=Path);p.add_argument('--output',type=Path)
    p.add_argument('--margin',type=float,default=.5);p.add_argument('--self-check',action='store_true')
    args=p.parse_args()
    if args.self_check:
        diamond=inscribed_rectangle([[0,1],[1,0],[0,-1],[-1,0]])
        assert abs(diamond['area']-1)<1e-7
        rect=inscribed_rectangle([[0,0],[4,0],[4,2],[0,2]])
        assert abs(rect['area']-8)<1e-7
        try:inscribed_rectangle([[0,0],[2,0],[1,.5],[2,2],[0,2]])
        except ValueError:pass
        else:raise AssertionError('concave polygon accepted')
        print('analytic diamond, rectangle and concavity checks passed');return
    if args.input is None or args.output is None:p.error('--input and --output required')
    source=json.loads(args.input.read_text(encoding='utf-8'))
    if source.get('status') not in ('task_validated_candidate','teleop_validated'):
        raise ValueError('a validated input polygon is required; positional IK alone is insufficient')
    result=inscribed_rectangle(source['vertices'],args.margin)
    result['status']=source['status'];result['source_polygon']=str(args.input)
    args.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':main()
