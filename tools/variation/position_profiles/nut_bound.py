"""Enumerate both X orders and both Y orders without a nominal-centre constraint."""
import numpy as np

from .nut_screen import ARMS, GAP_MM, SUPPORT_MM, TABLE, measure


def limits_at_x(role,xs):
    # Necessary conditions only. The verifier checks the omitted bolt camera,
    # pair projection and full 3-D pair conditions on the winning rectangles.
    from .nut_geometry import BOLT_X_MIN,BOLT_X_MAX,BOLT_Y,NUT_R,pick_distance
    x0,y0,x1,y1=TABLE.bounds
    xmin,xmax,half=(-NUT_R,NUT_R,NUT_R) if role=="nut" else (BOLT_X_MIN,BOLT_X_MAX,BOLT_Y)
    mask=(xs+xmin>=x0+SUPPORT_MM-1e-8)&(xs+xmax<=x1-SUPPORT_MM+1e-8)
    root,budget=ARMS["left" if role=="bolt" else "right"]
    # Mirror symmetry about the arm y. Segment endpoints have convex
    # Euclidean constraints, hence the whole slice is one interval.
    lo=np.zeros(len(xs))
    hi=np.full(len(xs),3000.)
    mask &= pick_distance(role,xs,root[1],root,True)<=budget+1e-8
    for _ in range(40):
        mid=(lo+hi)/2
        ok=pick_distance(role,xs,root[1]+mid,root,True)<=budget+1e-8
        lo,hi=np.where(ok,mid,lo),np.where(ok,hi,mid)
    lower=np.ceil(np.maximum(y0+SUPPORT_MM+half,root[1]-hi)-1e-8).astype(int)
    upper=np.floor(np.minimum(y1-SUPPORT_MM-half,root[1]+hi)+1e-8).astype(int)
    if role=="nut":
        # The union of all wall orientations reaches the outer radius at
        # all bearings and heights. Apply the true frustum planes.
        from .nut_screen import FWD, RIGHT, UP, EYE, FOCAL, H, W
        for normal in (FWD*(W/2)+FOCAL*RIGHT,FWD*(W/2-1)-FOCAL*RIGHT,
                       FWD*(H/2)-FOCAL*UP,FWD*(H/2-1)+FOCAL*UP):
            nx,ny,nz=normal
            rhs=EYE@normal-xs*nx+NUT_R*np.hypot(nx,ny)-min(nz,17*nz)
            if ny>1e-10:
                lower=np.maximum(lower,np.ceil(rhs/ny-1e-8).astype(int))
            elif ny < -1e-10:
                upper=np.minimum(upper,np.floor(rhs/ny+1e-8).astype(int))
            else:
                mask &= rhs<=1e-8
    return mask & (lower<upper),lower,upper

def spans(role, lock_exclusion):
    # The arm-distance and support conditions are convex. A rectangle is certified by the
    # endpoint slices. Integer edges bound continuous XY positions.
    x=np.arange(int(np.floor(TABLE.bounds[0])), int(np.ceil(TABLE.bounds[2]))+1)
    mask,lo,hi=limits_at_x(role,x)
    left,right=np.triu_indices(mask.sum(),1)
    i,j=np.flatnonzero(mask)[left],np.flatnonzero(mask)[right]
    a,b=x[i],x[j]
    bottom,top=np.maximum(lo[i],lo[j]),np.minimum(hi[i],hi[j])
    r=np.stack([a,bottom,b,top],axis=1)
    if role=="nut":
        # A legal outward hex vertex can touch every point of the native
        # circle. A free nut corner can face the vertex at any bearing.
        # Inside the circle an admissible axis and yaw can overlap
        # the nut. Thus no valid nut box can enter this larger disc. For x spans that
        # straddle its centre this interval is tight, elsewhere relax inward.
        dx=np.maximum(0,np.maximum(a+120,-120-b))
        split=dx<lock_exclusion
        height=np.ceil(np.sqrt(np.maximum(0.,lock_exclusion**2-dx.astype(float)**2))-1e-8).astype(int)
        upper=r[split].copy()
        upper[:,1]=np.maximum(upper[:,1],height[split])
        r[split,3]=np.minimum(r[split,3],-height[split])
        r=np.vstack((r,upper))
    return r[r[:,3]>r[:,1]].astype(np.int64)


def best_x(r,side):
    # Best area for each exact left or right endpoint. All lengths in mm.
    width,height=r[:,2]-r[:,0],r[:,3]-r[:,1]
    score=width*height
    sort=np.lexsort((-score,r[:,side]))
    return r[sort[np.r_[True,np.diff(r[sort,side])!=0]]]


def best_y(r, cuts, above):
    # If another object defines the separating Y line, clip every
    # permissible span to its half-plane, then maximize the remaining area.
    # For a common lower edge (or upper edge), discard dominated intervals.
    if not above:
        r=r.copy()
        r[:,1],r[:,3]=-r[:,3],-r[:,1]
        cuts=-cuts
    width=r[:,2]-r[:,0]
    # Within a fixed width, higher endpoints and smaller lower endpoints dominate.
    order=np.lexsort((-r[:,3],r[:,1],width))
    keep=[]
    for group in np.split(order,np.flatnonzero(np.diff(width[order]))+1):
        h=r[group,3]
        keep.extend(group[np.r_[True,h[1:]>np.maximum.accumulate(h[:-1])]])
    r=r[keep]
    width=r[:,2]-r[:,0]
    best=[]
    for a in cuts:
        low=np.maximum(r[:,1],a)
        score=width*(r[:,3]-low)
        k=int(score.argmax())
        best.append([r[k,0],low[k],r[k,2],r[k,3]] if score[k]>0 else [0,0,0,0])
    best=np.asarray(best)
    if not above:
        best[:,1],best[:,3]=-best[:,3],-best[:,1]
    return best


def branch(b,n,valid=None):
    def area(r):
        return (r[:,2]-r[:,0])*(r[:,3]-r[:,1])
    if valid is not None:
        values=np.where(valid,area(b)[:,None]*area(n)[None,:],0)
        i,j=np.unravel_index(values.argmax(),values.shape)
    else:
        values=area(b)*area(n)
        i=j=int(values.argmax())
    r=dict(bolt=b[i].tolist(),nut=n[j].tolist())
    return dict(upper_mm4=int(values.max()),trial_mm=r,failed=measure(r)["failure"])


def solve():
    # Points attaining top and bottom of the bolt have the same local x.
    # A full domain may put the nut on either side of the shifted X interval.
    from .nut_geometry import separation_witness, NUT_R
    witness=separation_witness(GAP_MM)
    offset=witness["offset_x_mm"]
    gap=witness["required_dy_mm"]
    radius=100+NUT_R+GAP_MM
    b,n=spans("bolt",0),spans("nut",radius)
    result={}
    for idx,side in ((0,"nut_left"),(2,"nut_right")):
        sb=best_x(b,idx)
        sn=best_x(n,2-idx)
        diff=sb[:,idx,None]+offset-sn[None,:,2-idx]
        result[side]=branch(sb,sn,diff>0 if idx==0 else diff<0)
    cuts=np.arange(-1210,1211)
    for above,label in ((True,"bolt_above"),(False,"bolt_below")):
        a=best_y(b,cuts,above)
        c=best_y(n,cuts+(-gap if above else gap),not above)
        result[label]=branch(a,c)
    # If the signed Y-difference interval contains +/-(gap-1), the
    # explicit head/corner witness is a violation. If it lies strictly
    # between both witnesses, the sum of heights is at most 2*(gap-1).
    # Use AM-GM and even the full table width to bound this leftover case.
    result["short_y"]=dict(upper_mm4=int(np.ceil((gap-1)**2*(TABLE.bounds[2]-TABLE.bounds[0])**2)))
    top=max(result.values(),key=lambda val:val["upper_mm4"])
    return dict(**top,branches=result,span_counts=[len(b),len(n)],cut_offset_mm=offset,
                gap_y_mm=gap,lock_inner_radius_mm=radius,witness=witness)


if __name__=="__main__":
    print(solve())
