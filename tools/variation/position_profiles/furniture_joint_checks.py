"""Read back the support, camera, pair separation and other operative targets of a joint box."""
from itertools import product
import numpy as np
from scipy.spatial import ConvexHull
from tools.variation.rectangular_audit import GAP_MM, SUPPORT_MM
from tools.variation.display_camera import camera_spec
from .furniture_geometry import camera_planes


def translated(cloud,pad,rect):
    delta=np.array(list(product((rect[0],rect[2]),(rect[1],rect[3]),[0.])))
    vertices=np.vstack([cloud+shift for shift in delta]);hull=vertices[ConvexHull(vertices).vertices]
    if pad:
        hull=np.vstack([hull+s for s in np.array(list(product((-pad,pad),repeat=3)))])
    return hull


def image_points(vertices):
    c=camera_spec('coarse');eye,planes=camera_planes(c)
    f=planes[0][1];r=np.cross(f,c['image_up_in_world']);r/=np.linalg.norm(r);u=np.cross(r,f)
    rel=vertices-eye;z=rel@f;points=np.column_stack((128+128*(rel@r)/z,128-128*(rel@u)/z))
    return points[ConvexHull(points).vertices],float(min(z)),float(max(z))


def polygon_gap(a,b):
    per=np.vstack((np.roll(a,-1,axis=0)-a,np.roll(b,-1,axis=0)-b));axes=np.column_stack((per[:,1],-per[:,0]));axes/=np.linalg.norm(axes,axis=1)[:,None]
    p,q=a@axes.T,b@axes.T
    if np.max(np.maximum(p.min(0)-q.max(0),q.min(0)-p.max(0)))<=0:return 0.
    def one(v,edges):
        line=np.roll(edges,-1,axis=0)-edges;d=v[:,None,:]-edges[None,:,:]
        t=np.clip(np.einsum('ijk,jk->ij',d,line)/(line*line).sum(1),0,1)
        return np.min(np.linalg.norm(d-t[:,:,None]*line,axis=2))
    return float(min(one(a,b),one(b,a)))


def certify(data,best,swept,empty,empty_pad,board,seated):
    x,y=best['panel_xy_mm'];anchor=[x,y,x,y];dy=[x,y,0.]
    clouds={'loaded-rack':translated(*swept['rack'],best['rack']),'empty-rack':translated(empty,empty_pad,best['rack']),
            'loose-rail':translated(*swept['rail'],best['rail']),'flat-panel':board+dy,'seated-assembly':seated+dy}
    center,half=np.array(data['table_center_half_m'])*1000;images={};roles={}
    for name,v in clouds.items():
        poly,near,far=image_points(v);images[name]=poly
        support=np.minimum(v[:,:2].min(0)-(center-half),center+half-v[:,:2].max(0));frame=np.min(np.r_[poly.min(0),256-poly.max(0)])
        if min(support)<SUPPORT_MM or frame<0 or near<10 or far>100000:raise ValueError(name+' failed support or camera bounds')
        roles[name]=dict(min_table_edge_mm=float(min(support)),min_frame_edge_px=float(frame),camera_depth_mm=[near,far])
    pairs={}
    for stage,a,b in [('racked','loaded-rack','loose-rail'),('laid','empty-rack','flat-panel'),('laid','flat-panel','loose-rail'),
                      ('laid','empty-rack','loose-rail'),('seated','empty-rack','seated-assembly')]:
        d=float(min(clouds[a][:,1])-max(clouds[b][:,1]));pix=polygon_gap(images[a],images[b]);
        if d<GAP_MM or pix<=0:raise ValueError(f'{a}/{b} in {stage} failed: {d:.6f} mm, {pix:.6f} px')
        pairs[stage+'/'+a+'/'+b]=dict(surface_gap_lower_mm=d,projected_outline_gap_lower_px=pix)
    # A vertical extraction preserves every XY support line above. The lowest
    # material starts above Z=14 and the straight slot walls end at Z=79.
    arm={s:np.array(data['arm'][s]['root_m'])*1000 for s in ('left','right')}
    reach={}; box=data['arm'];targets={'left/placed-upper-edge':[x-180,y+85,9],
      'right/groove-mouth':[x-190,y,10],'right/groove-stop':[x+170,y,10],
      'right/screw-axis':[x+25-110,y,16-3.5+36]}
    for key,target in targets.items():
        hand=key.split('/')[0];dist=float(np.linalg.norm(np.array(target)-arm[hand]));margin=float(box[hand]['radius_m']*1000-dist)
        if margin<0:raise ValueError('Unreachable receiving target '+key)
        reach[key]=dict(point_mm=target,distance_mm=dist,margin_mm=margin)
    return dict(roles=roles,pairs=pairs,other_targets=reach,extraction='Vertical slot withdrawal leaves rack/rail XY gap unchanged; airborne transfer needs trajectory evidence.')
