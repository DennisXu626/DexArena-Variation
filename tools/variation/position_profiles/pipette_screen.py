"""Recompute joint Pipette start rectangles from measured station geometry (world millimetres)."""
from functools import lru_cache
from itertools import combinations, product
from math import cos, radians, sin, sqrt
from pathlib import Path
import argparse
import hashlib
import json

import numpy as np
from scipy.optimize import brentq
from scipy.spatial import ConvexHull
from shapely.geometry import MultiPoint, box
from shapely.ops import unary_union

from tools.variation.rectangular_audit import GAP_MM, SUPPORT_MM, area_product, joint_expand
from tools.variation.display_camera import camera_spec
from .pipette_lanes import search


ROLES = ("stand", "cup", "rack")
SIDES = ("xmin", "ymin", "xmax", "ymax")
HERE = Path(__file__).resolve().parents[3]
DATA = HERE / "docs/variation/position_profiles/pipette/screen"
SOURCE = DATA / "geometry-input.json"
RECTS = HERE / "tasks/pipette_transfer/rectangular_bounds.json"
NOMINAL = {"stand": (-150, -190), "cup": (-170, -10), "rack": (-170, 250)}
# The far faces of the native 12 mm thick guides lie at 79 and 171 mm.
SLOPE_LIMIT = brentq(lambda s: 92*s+15.5*sqrt(1+s*s)-32,0,1)
GRIP_HEIGHT = 19+240/sqrt(1+SLOPE_LIMIT**2)
GRIP_AXIS_RADIUS = 16-12*sqrt(1+SLOPE_LIMIT**2)+(GRIP_HEIGHT-171)*SLOPE_LIMIT


def hull(points):
    points = np.asarray(points, dtype=float)
    return points[ConvexHull(points).vertices]


def swept(cloud, start, stop):
    angles = np.radians(np.arange(start, stop + 1))
    rotations = np.stack((np.cos(angles), -np.sin(angles), np.sin(angles), np.cos(angles)), axis=-1).reshape(-1, 2, 2)
    xy = np.einsum("aij,vj->avi", rotations, cloud[:, :2])
    z = np.broadcast_to(cloud[None, :, 2:3], (*xy.shape[:2], 1))
    boundary = hull(np.concatenate((xy, z), axis=-1).reshape(-1, 3))
    # Inflate the chords joining adjacent samples to cover the intervening arc.
    pad = np.max(np.linalg.norm(cloud[:, :2], axis=1)) * (1 - cos(radians(.5)))
    return hull(np.concatenate([boundary + [dx * pad, dy * pad, 0] for dx, dy in product((-1, 1), repeat=2)]))


def parked_envelope(local_hull):
    """Outer hull for every legal parked tilt, support offset and native hull vertex."""
    points=[]
    angle=np.arange(64)*2*np.pi/64
    circle=np.column_stack((np.cos(angle),np.sin(angle)))/cos(np.pi/64)
    # Within one rounded axial level keep the actual min/max z and greatest radius.
    for level in np.unique(np.round(local_hull[:,2],3)):
        ring=local_hull[np.round(local_hull[:,2],3)==level]
        r=np.linalg.norm(ring[:,:2],axis=1).max()
        length=220+np.array([ring[:,2].min(),ring[:,2].max()])
        for a,b in zip(np.linspace(0,SLOPE_LIMIT,25)[:-1],np.linspace(0,SLOPE_LIMIT,25)[1:]):
            na,nb=sqrt(1+a*a),sqrt(1+b*b)
            zvals=19+np.outer(length,[1/na,1/nb])
            zlo,zhi=zvals.min(),zvals.max()
            lateral=min(16-radius*na+max(abs(zlo-face),abs(zhi-face))*b
                        for face,radius in ((79,3.5),(91,3.5),(159,12),(171,12)))
            xy=(lateral+r)*circle
            for z in (zlo-r*b/nb,zhi+r*b/nb):
                points.append(np.column_stack((xy,np.full(len(xy),z))))
    return hull(np.concatenate(points))


def limits_for_rack(corner, root):
    # For a horizontal distal hole, worst yaw aligns its rotated offset with the
    # vector from arm root to rack centre if that angle lies in [-30,30].
    delta = np.asarray(corner) - root[:2]
    worst = 0.
    for x, y in product((-35., 0., 35.), repeat=2):
        angle = np.arctan2(delta[1], delta[0]) - np.arctan2(y, x)
        best = np.clip((angle + np.pi) % (2 * np.pi) - np.pi, -np.pi/6, np.pi/6)
        for a in (-np.pi/6, best, np.pi/6):
            offset = [cos(a)*x - sin(a)*y, sin(a)*x + cos(a)*y]
            worst = max(worst, float((delta + offset) @ (delta + offset)))
    return sqrt(worst + (183. - root[2]) ** 2)


class Geometry:
    def __init__(self, source):
        self.table = box(*(np.asarray(source["table"]) * 1000).ravel())
        self.roots = {k: np.asarray(v) * 1000 for k,v in source["arm_roots"].items()}
        self.models = {}
        self.parts = {}
        self.gun_levels=[]
        base=np.array(list(product((-60.,60.),(-55.,55.))))
        self.native_sweeps=[]
        radius=np.hypot(60,55)
        pad=radius*(1-cos(radians(.5)))
        for degree in range(60,120):
            rotated=[]
            for theta in (degree,degree+1):
                a=radians(theta)
                rotated.extend(base @ np.array([[cos(a),sin(a)],[-sin(a),cos(a)]]))
            cloud=np.concatenate([np.array(rotated)+[x*pad,y*pad] for x,y in product((-1,1),repeat=2)])
            self.native_sweeps.append(MultiPoint(cloud).convex_hull)
        for name in ("collision_hulls", "visual_hulls"):
            clouds = {k: np.asarray(v) * 1000 for k,v in source[name].items()}
            parts = {"cup":[clouds["cup"]],
                     "rack":[swept(clouds["rack"],-30,30)] + [
                         swept(clouds["tube"]+[x,y,3],-30,30) for x,y in product((-35,0,35),repeat=2)],
                     "stand":[swept(clouds["stand"],60,120),parked_envelope(clouds["pipette"])]}
            for z in np.unique(np.round(clouds["pipette"][:,2],3)):
                ring=clouds["pipette"][np.round(clouds["pipette"][:,2],3)==z]
                self.gun_levels.append((220+ring[:,2].min(),220+ring[:,2].max(),np.linalg.norm(ring[:,:2],axis=1).max()))
            self.parts[name] = parts
            self.models[name] = {k:hull(np.concatenate(v)) for k,v in parts.items()}
        c = camera_spec("coarse")
        # The original geometry bundle retains its measured historical calibration.
        # Reject a different projection convention instead of silently changing rigs.
        for key in ("eye_in_world_m","target_in_world_m","image_up_in_world","width","height","vertical_fov_deg","near_m","far_m"):
            if not np.allclose(source["camera"][key],c[key],atol=1e-8,rtol=0):
                raise ValueError(f"Loaded Pipette geometry has a different coarse-camera {key}")
        self.eye = np.asarray(c["eye_in_world_m"]) * 1000
        self.forward = np.asarray(c["target_in_world_m"]) * 1000 - self.eye
        self.forward /= np.linalg.norm(self.forward)
        self.right = np.cross(self.forward, c["image_up_in_world"])
        self.right /= np.linalg.norm(self.right)
        self.up = np.cross(self.right, self.forward)
        self.wh = np.asarray([c["width"], c["height"]])
        self.frame = box(0, 0, *(self.wh - 1))
        self.focal = self.wh[1] / (2 * np.tan(radians(c["vertical_fov_deg"])/2))
        self.near, self.far = np.asarray([c["near_m"],c["far_m"]]) * 1000

    @lru_cache(maxsize=8192)
    def station(self, role, rect):
        a,b,c,d = rect
        corners = np.array(list(product((a,c),(b,d))))
        shapes = []
        for name, model in self.models.items():
            world = np.concatenate([model[role] + [x,y,0] for x,y in corners])
            if name == "collision_hulls":
                foot = MultiPoint(world[:,:2]).convex_hull
            for part in self.parts[name][role]:
                relative = np.concatenate([part+[x,y,0] for x,y in corners])-self.eye
                depth = relative @ self.forward
                if depth.min() <= self.near or depth.max() >= self.far:
                    raise ValueError("Station behind camera clip plane")
                px = self.wh * .5 + self.focal * np.column_stack((relative @ self.right,-relative @ self.up)) / depth[:,None]
                shapes.append(MultiPoint(px).convex_hull)
        silhouette = unary_union(shapes)
        distances = []
        for side in (("left","right") if role=="stand" else ("right",) if role=="cup" else ("left",)):
            root = self.roots[side]
            for corner in corners:
                if role == "rack":
                    distances.append(limits_for_rack(corner,root))
                else:
                    height = GRIP_HEIGHT if role == "stand" else 30
                    # The furthest legal lean simultaneously maximizes the lateral
                    # grip displacement and the shoulder-to-grip height difference.
                    extra = GRIP_AXIS_RADIUS if role == "stand" else 0.
                    horizontal = np.linalg.norm(corner-root[:2])
                    distances.append(float(np.hypot(horizontal+extra, height-root[2])))
        return (foot,silhouette,
                float(foot.distance(self.table.boundary)) if self.table.covers(foot) else -float(self.table.hausdorff_distance(foot)),
                float(self.frame.boundary.distance(silhouette)) if self.frame.covers(silhouette) else -1.,
                float(max(distances)))

    def stand_above_cup(self, rects):
        """Positive pixel separation across a plane through the eye, including supported lean."""
        sy=rects["stand"][1];cy=rects["cup"][3];ey,ez=self.eye[1:]
        boundary=-np.inf
        for name in self.parts:
            cup=self.parts[name]["cup"][0]
            boundary=max(boundary,float((ey+ez*(cy+cup[:,1]-ey)/(ez-cup[:,2])).max()))
        t=(ey-boundary)/ez
        if not 0<=t<=1:return -1.
        top=-np.inf
        for name in self.parts:
            stand=self.parts[name]["stand"][0]
            top=max(top,float((-stand[:,1]+t*stand[:,2]).max()))
        s=SLOPE_LIMIT;n=sqrt(1+s*s)
        for low,high,r in self.gun_levels:
            zlow=19+low/n;zhi=19+high
            # For an axial ring tilted at slope s, let q be the cosine between the
            # lean and the outward horizontal direction. The ring support normal
            # is (-y + t*z). At the upper cap and barrel the outward support
            # increases with both q and s. These two lower derivative bounds check
            # that condition before evaluating the endpoint q=1, s=SLOPE_LIMIT.
            derivative_q=zlow-171-r*(s+t)*n/(1-s*t)
            derivative_s=zlow-171-12*s-(s+t)*high*s-r*(t+s)
            if derivative_q>0 and derivative_s>0:
                z=19+high/n
                upper=16-12*n+(z-171)*s+t*z+r*(1-s*t)/n
            else:
                center=min(16-radius+max(abs(zlow-face),abs(zhi-face))*s
                           for face,radius in ((79,3.5),(91,3.5),(159,12),(171,12)))
                upper=center+t*zhi+r*sqrt(1+t*t)
            top=max(top,upper)
        margin=sy-boundary-top
        # The cup occupies one side of this image line. Convert the positive
        # world plane distance into a certified normal pixel distance using far.
        normal=np.array([0.,1.,-t])
        # Bounding all table corners to a plane one millimetre below the table
        # gives a tighter depth upper bound for the two table-supported objects.
        corners=np.asarray([[x,y,-1.] for x in self.table.bounds[::2] for y in self.table.bounds[1::2]])
        depth=min(self.far,float(((corners-self.eye)@self.forward).max()))
        return float(self.focal*margin/(depth*np.hypot(normal@self.right,normal@self.up)))

    def margins(self, rects):
        result = {}
        stations = {k:self.station(k,tuple(rects[k])) for k in ROLES}
        for k, (_,_,table,frame,arm) in stations.items():
            result[k+"/table_mm"] = table-SUPPORT_MM
            result[k+"/frame_px"] = frame
            result[k+"/reach_mm"] = 900-arm
        for a,b in combinations(ROLES,2):
            foot_a, image_a = stations[a][:2]
            foot_b, image_b = stations[b][:2]
            result[a+"-"+b+"/gap_mm"] = float(foot_a.distance(foot_b))-GAP_MM
            result[a+"-"+b+"/image_px"] = float(image_a.distance(image_b))-1e-10
        result["stand-cup/image_px"]=max(result["stand-cup/image_px"],self.stand_above_cup(rects)-1e-10)
        # Compare all independently possible centre differences against the
        # original rotated stand-base obstruction. A convex sweep over each
        # one-degree interval includes its entire motion by chord sagitta.
        aa,bb=rects["stand"],rects["cup"]
        differences=box(bb[0]-aa[2],bb[1]-aa[3],bb[2]-aa[0],bb[3]-aa[1])
        result["stand-cup/native_mm"]=min(shape.distance(differences) for shape in self.native_sweeps)-59-GAP_MM
        return result

    def valid(self, rects):
        return all(value >= 0 for value in self.margins(rects).values())


def legacy_lane_search():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    source = json.loads(SOURCE.read_bytes())
    geom = Geometry(source)
    candidates = []
    starts_list = [NOMINAL, {"stand":(-215,-255),"cup":(-213,-15),"rack":(-200,280)},
                   {"stand":(-230,-235),"cup":(-230,0),"rack":(-230,320)}]
    # A physical camera along the table needs X as well as Y alternatives.
    # Search coarse translated workstations on both sides of each native lane.
    grid = {"stand":(-450,-370,-290,-210,-130),"cup":(-120,-40,40,120,200),"rack":(220,330,440,550,660)}
    # Grow from positive-area interior seeds rather than scoring just loose centres.
    proposals = []
    for width in (45,25,10):
        options = {}
        for k in ROLES:
            options[k] = []
            for x,y in product((-300,-245,-190,-135,-80),grid[k]):
                r=(x-width,y-width,x+width,y+width)
                foot,image,support,frame,reach=geom.station(k,r)
                if support >= SUPPORT_MM and frame > 0 and reach <= 900:
                    options[k].append((r,foot,image))
        for a,b,c in product(*(options[k] for k in ROLES)):
            if b[0][1]-a[0][3] < 159 or c[0][1]-b[0][3] < 0:
                continue
            gaps=[s[2].distance(t[2]) for s,t in ((a,b),(a,c),(b,c))]
            if min(gaps) <= 0 or min(s[1].distance(t[1]) for s,t in ((a,b),(a,c),(b,c))) < GAP_MM:
                continue
            proposals.append((width,min(gaps),{k:v[0] for k,v in zip(ROLES,(a,b,c))}))
        if len(proposals) >= 3: break
    ranked=sorted(proposals,key=lambda row:(-row[0],-row[1]))
    for _,_,seed in ranked[:4]:
        candidates.append(joint_expand(seed,geom.valid))
    for starts in starts_list:
        seed = {k:[x-1,y-1,x+1,y+1] for k,(x,y) in starts.items()}
        if geom.valid(seed):
            rectangles = joint_expand(seed,geom.valid)
            candidates.append(rectangles)
    lanes, certificate = search(geom,GRIP_AXIS_RADIUS,grip_height=GRIP_HEIGHT)
    if geom.valid(lanes):
        candidates.append(joint_expand(lanes,geom.valid))
    if not candidates:
        raise ValueError("No certified seed with positive native image separation")
    rects = max(candidates,key=area_product)
    edges = {}
    for role in ROLES:
        for i, side in enumerate(SIDES):
            trial = {k:list(row) for k,row in rects.items()}
            trial[role][i] += -1 if i < 2 else 1
            margins = geom.margins(trial)
            edges[role+"/"+side] = {k:v for k,v in margins.items() if v < 0}
    out = {"scope":"geometry candidate; local single-side optimality on one-millimetre edges",
           "input_sha256":hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
           "rect_mm":rects,"margins":geom.margins(rects),"one_mm_outside":edges,
           "area_product_mm6":area_product(rects),"feasible_starts":candidates,
           "global_optimality":"open; relaxed upper bound also covers disjoint X intervals",
           "bound":certificate, "open_gap_mm6":certificate["global_upper_mm6"]-area_product(rects)}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(out,indent=2)+"\n",encoding="utf8")
    print(json.dumps(rects))


if __name__ == "__main__":
    # The production geometric screen covers all relative directions. The old
    # lane implementation is retained for reproduction of historical evidence.
    from tools.variation.position_profiles.pipette_global import main
    main()
