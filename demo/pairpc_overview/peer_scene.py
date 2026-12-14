"""One live native scene with the authors' stage-specific placement data."""
import base64
from collections import deque
import csv
import io
import json
import math
from pathlib import Path
import secrets
import socket
import subprocess
import sys

HERE = Path(__file__).resolve().parent
RELEASE = HERE / ".runtime" / "peers"
PACKAGE = {"open": "OpenPackage", "extract": "ExtractApple", "long": "Long"}
OFFICE = {"OpenLaptop": "laptop", "TypeKeys": "keyboard", "ClickMouse": "mouse"}
LABELS = {"box": "纸箱", "plate": "盘子", "apple": "苹果", "laptop": "笔记本", "keyboard": "键盘", "mouse": "鼠标"}
COLORS = {"box": "#ed9c58", "plate": "#599be3", "apple": "#e46f7d",
          "laptop": "#5e9bea", "keyboard": "#66bf93", "mouse": "#db8ed9"}


def sources(stage):
    family = "office" if stage in OFFICE else "package_opening"
    root = RELEASE / family
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    import gymnasium as gym
    if stage in OFFICE:
        from tools.variation.position_profiles import register
        uid = register("office", "rectangular", stage)
        bounds = json.loads((root / "tasks/office_desk/shared_desk_bounds.json").read_bytes())["devices"]
        return uid, [], bounds
    from tasks.package_opening import package_opening_open_package, package_opening_extract_apple
    uid = "PackageOpening" + PACKAGE[stage] + "-Sharpa-v1"
    gym.spec(uid)
    evidence = root / "docs/variation/evidence/package_vr_validated_v3"
    with (evidence / "VR_TEST_HISTORY.csv").open() as stream:
        cases = [r for r in csv.DictReader(stream) if r["stage"] == stage and r["outcome"] == "operator_strict_pass"]
    return uid, cases, json.loads((evidence / "REGIONS.json").read_bytes())["objects"]


class Live:
    def __init__(self, stage):
        uid, self.cases, self.bounds = sources(stage)
        import gymnasium as gym
        from mani_skill.utils.sapien_utils import look_at
        self.stage = stage
        self.target = [-.14, -.02, .09]
        self.eye = [-1.55, .14, 1.50] if stage in OFFICE else [-1.22, .64, 1.18]
        self.env = gym.make(uid, num_envs=1, sim_backend="physx_cpu", render_backend="sapien_cuda:0",
                            reconfiguration_freq=0, obs_mode="state", render_mode="rgb_array", robot_init_qpos_noise=0.,
                            human_render_camera_configs=dict(width=960, height=600, fov=.92,
                                                             pose=look_at(self.eye, self.target)))
        self.base = self.env.unwrapped
        assert self.base.backend.render_device.is_cuda()
        self.camera = next(iter(self.base.scene.human_render_cameras.values()))
        self.number = 0
        self.frames = deque(maxlen=4)
        self.yaw = self.pitch = 0
        self.selected = None
        self.chosen = None
        self.arm = None
        self.reset(7, self.cases[0]["plot_id"] if self.cases else None)

    def reset(self, seed, case_id):
        import numpy as np
        import sapien
        from mani_skill.utils.structs.pose import Pose
        self.frames.clear()
        if self.cases:
            if case_id is None:
                row = secrets.choice([r for r in self.cases if r["plot_id"] != self.chosen])
            else:
                row = next((r for r in self.cases if r["plot_id"] == case_id), None)
                if row is None:
                    raise ValueError("当前阶段没有该通过记录")
            self.chosen, self.seed = row["plot_id"], int(row["seed"])
            self.env.reset(seed=self.seed)
            xy = np.array([float(row["box_x_m"]), float(row["box_y_m"])])
            angle = float(row["box_yaw_deg"])
            rad = math.radians(angle)
            self.rotation = np.array([[math.cos(rad), -math.sin(rad)], [math.sin(rad), math.cos(rad)]])
            local = [float(row["apple_local_x_m"]), float(row["apple_local_y_m"])]
            self.layout = {"box": [*xy, angle]}
            if row["apple_loaded"] == "True":
                self.layout["apple"] = [*(xy + self.rotation @ local), angle + float(row["apple_relative_yaw_deg"])]
            if row["plate_loaded"] == "True":
                self.layout["plate"] = [float(row["plate_x_m"]), float(row["plate_y_m"]), float(row["plate_yaw_deg"])]
            self.actors = {k: getattr(self.base, k) for k in self.layout}
            for k, (x, y, deg) in self.layout.items():
                actor = self.actors[k]
                z = actor.pose.sp.p[2]
                a = math.radians(deg) / 2
                actor.set_pose(Pose.create(sapien.Pose([x, y, z], [math.cos(a), 0, 0, math.sin(a)])))
        else:
            self.seed = secrets.randbelow(2**31) if seed is None else seed
            _, info = self.env.reset(seed=self.seed)
            rec = info["profile_layout"]["0"]
            assert rec["profile"] == "rectangular"
            self.layout = rec["layout"]
            self.actors = {k: obj for k, (obj, _) in self.base.profile_objects(0).items()}
        self.measured = {}
        for k, obj in self.actors.items():
            p, q = obj.pose.sp.p, obj.pose.sp.q
            theta = math.degrees(2 * math.atan2(q[3], q[0]))
            x, y, deg = self.layout[k]
            expected = deg + (180 if k == "mouse" else 0)
            assert np.linalg.norm(p[:2] - [x, y]) < .0001, (k, p, x, y)
            assert abs((theta-expected+180) % 360-180) < .05, (k, theta, expected)
            self.measured[k] = [float(p[0]), float(p[1]), float(theta)]
        arm = self.base.agent.robot.get_state().detach().cpu().numpy()
        if self.arm is None:
            self.arm = arm.copy()
        assert np.allclose(arm, self.arm, atol=1e-6, rtol=0), "重新摆放时机器人姿态改变"
        self.parts, self.lookup = {}, {}
        from sapien.render import RenderBodyComponent
        for k, obj in self.actors.items():
            parts = []
            # A ManiSkill merged articulation may have no merged links. Its
            # single PhysX articulation still owns the original rendered links.
            raw = obj._objs[0]
            items = raw.get_links() if isinstance(raw, sapien.physx.PhysxArticulation) else [raw]
            for item in items:
                ent = getattr(item, "entity", item)
                rb = ent.find_component_by_type(RenderBodyComponent)
                if rb is not None:
                    parts.append((int(ent.per_scene_id), rb))
                    self.lookup[int(ent.per_scene_id)] = k
            self.parts[k] = parts
            assert parts, k
        if self.selected not in self.parts:
            self.selected = None

    def guides(self, rgb, depth, stride=1):
        import numpy as np
        from PIL import Image, ImageColor, ImageDraw
        params = self.camera.get_params()
        extr = params["extrinsic_cv"][0].cpu().numpy()
        K = params["intrinsic_cv"][0].cpu().numpy().copy()
        K[:2] /= stride
        for k, obj in self.actors.items():
            if self.stage in OFFICE:
                x0,y0,x1,y1 = np.array(self.bounds[k]["rect_mm"])/1000
                xy = np.array([[x0,y0],[x1,y0],[x1,y1],[x0,y1]])
            else:
                xy = np.array(self.bounds["apple_local" if k=="apple" else k]["polygon"]["vertices"])
                if k=="apple":
                    xy = xy @ self.rotation.T + self.layout["box"][:2]
            z = float(obj.pose.sp.p[2]) if k=="apple" else .002
            plane = np.column_stack((xy, np.full(len(xy),z))) @ extr[:3,:3].T + extr[:3,3]
            if plane[:,2].min() <= 0:
                continue
            uv = plane @ K.T
            points = [tuple(p) for p in (uv[:,:2]/uv[:,2:]).round().astype(int).tolist()]
            mask = Image.new("L", (rgb.shape[1],rgb.shape[0]))
            pen = ImageDraw.Draw(mask)
            pen.polygon(points,fill=34)
            pen.line(points+[points[0]],fill=210,width=3)
            alpha = np.asarray(mask)
            ys,xs = np.nonzero(alpha)
            normal = extr[:3,2]
            rays = np.column_stack(((xs-K[0,2])/K[0,0],(ys-K[1,2])/K[1,1],np.ones(len(xs))))
            denom = rays @ normal
            dist = (z + normal @ extr[:3,3]) / np.where(abs(denom)>1e-8,denom,np.nan)
            d = depth[ys,xs] * .001
            visible = (dist>0) & ((d<=0)|(dist<=d+.006))
            ys,xs = ys[visible],xs[visible]
            w = alpha[ys,xs,None]/255
            rgb[ys,xs] = np.rint(rgb[ys,xs]*(1-w)+np.array(ImageColor.getrgb(COLORS[k]))*w)

    def apply(self, action, args):
        import numpy as np
        from PIL import Image
        import scene_display
        if action in ("reset","case"):
            self.reset(args.get("seed"), args.get("case"))
        elif action in ("view","motion"):
            from mani_skill.utils.sapien_utils import look_at
            self.yaw, self.pitch = args["yaw"], args["pitch"]
            delta = np.array(self.eye)-self.target
            a = math.atan2(delta[1],delta[0])+math.radians(self.yaw)
            b = math.atan2(delta[2],np.linalg.norm(delta[:2]))+math.radians(self.pitch)
            eye = self.target + np.linalg.norm(delta)*np.array([math.cos(a)*math.cos(b),math.sin(a)*math.cos(b),math.sin(b)])
            self.camera.camera.set_local_pose(look_at(eye,self.target).sp)
        elif action == "pick":
            ids = next((v for n,v in self.frames if n==args["frame"]), None)
            if ids is None:
                raise ValueError("请点击当前画面")
            h,w = ids.shape
            k = self.lookup.get(int(ids[min(h-1,int(args["y"]*h)), min(w-1,int(args["x"]*w))]))
            self.selected = k if k != self.selected else None
        elif action not in ("frame","inspect"):
            raise ValueError("此场景不支持该操作")
        stride = 2 if args.get("preview") else 1
        front = scene_display.capture(self.base,self.camera,stride)
        pixels, ids, depth = front
        if self.selected:
            pixels,depth,_ = scene_display.cutaway(self.base,self.camera,front,self.parts[self.selected],stride)
        self.guides(pixels,depth,stride)
        self.number += 1
        self.frames.append((self.number,ids))
        buf = io.BytesIO()
        Image.fromarray(pixels).save(buf, format="JPEG", quality=62 if stride==2 else 88)
        state = dict(scene=self.stage, frame=self.number, seed=self.seed, yaw=self.yaw, pitch=self.pitch,
                     angle=0, max_angle=0, selected=LABELS.get(self.selected), case=self.chosen,
                     cases=[[r["plot_id"],r["point_id"]] for r in self.cases], measured=self.measured,
                     layout=self.layout, colors={LABELS[k]:COLORS[k] for k in self.actors})
        if action == "inspect":
            state["visible_pixels"] = {k:int(np.isin(ids,[i for i,_ in parts]).sum()) for k,parts in self.parts.items()}
        return dict(state=state,jpeg=base64.b64encode(buf.getvalue()).decode())


class Peer:
    """A resident worker per family keeps its native registrations and scenes together."""
    def __init__(self, stage):
        self.stage = stage
        self.sock, other = socket.socketpair()
        try:
            self.proc = subprocess.Popen([sys.executable,"-B",str(Path(__file__)),stage,str(other.fileno())],
                                         pass_fds=(other.fileno(),),stdout=sys.stderr)
        finally:
            other.close()
        self.sock.settimeout(90)
        self.pipe = self.sock.makefile("rwb")

    def apply(self,action,args):
        self.pipe.write(json.dumps([action,args]).encode()+b"\n")
        self.pipe.flush()
        raw = self.pipe.readline(1<<20)
        if not raw:
            raise RuntimeError("原生场景未返回画面，请查看作业日志")
        reply = json.loads(raw)
        if "error" in reply:
            raise RuntimeError(reply["error"])
        return reply

    def close(self):
        self.pipe.close()
        self.sock.close()
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.terminate()
            self.proc.wait(timeout=5)


if __name__ == "__main__":
    if sys.argv[2] == "probe":
        import sapien
        assert callable(sapien.physx.PhysxArticulation.get_links)
        print(sources(sys.argv[1])[0])
    else:
        import traceback
        with socket.socket(fileno=int(sys.argv[2])) as sock, sock.makefile("rwb") as pipe:
            scenes = {}
            try:
                for line in pipe:
                    try:
                        action,args = json.loads(line)
                        stage = args.get("target",sys.argv[1])
                        if stage not in (OFFICE if sys.argv[1] in OFFICE else PACKAGE):
                            raise ValueError("场景家族不匹配")
                        if stage not in scenes:
                            scenes[stage] = Live(stage)
                        result = scenes[stage].apply(action,args)
                    except Exception as exc:
                        traceback.print_exc()
                        result = {"error": repr(exc)}
                    pipe.write(json.dumps(result, allow_nan=False).encode()+b"\n")
                    pipe.flush()
            finally:
                for scene in scenes.values():
                    scene.env.close()
