"""Loopback web controls for the unmodified PairPC Cabinet & Pouring scene."""
import argparse
import base64
from collections import deque
from meeting_scenes import ScenePool, STAGES
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import math
import os
from pathlib import Path
import secrets
import threading
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
IDENTITY = "cabinet-pairpc-overview-v1"


class Overview:
    def __init__(self):
        import demo
        import gymnasium as gym
        from mani_skill.utils.sapien_utils import look_at
        import scene_display as display

        self.seed = 0
        # Front of the cabinet on the left, Sharpa on the right, as in the Linux reference.
        self.target = [-.20, -.10, .255]
        self.eye = [-1.36, 1.12, .84]
        self.yaw = self.pitch = 0.
        self.env = gym.make(display.meeting_task(demo, gym), sim_backend="physx_cpu", render_backend="sapien_cuda:0", control_mode="pd_joint_pos",
                            num_envs=1, reconfiguration_freq=0, render_mode="rgb_array", random_seed=0,
                            robot_init_qpos_noise=0.,
                            human_render_camera_configs=dict(width=960,height=600,fov=.73,
                                                           pose=look_at(self.eye,self.target)))
        self.base = self.env.unwrapped
        assert self.base.backend.render_device.is_cuda(), "The assigned GPU renderer is required"
        self.env.reset(seed=self.seed)
        self.arm_reference = self.base.agent.robot.get_state().clone()
        self.objects, self.lookup = display.selectable(self.base)
        self.frames = deque(maxlen=4)
        self.number = 0
        self.selected = None
        self.shelf, self.grid_count = display.shelf_guide(self.base, demo)

    def orbit(self, yaw, pitch):
        import numpy as np
        from mani_skill.utils.sapien_utils import look_at
        self.yaw,self.pitch=yaw,pitch
        delta=np.array(self.eye)-self.target
        azimuth=np.arctan2(delta[1],delta[0])+np.deg2rad(yaw)
        el=np.arctan2(delta[2],np.linalg.norm(delta[:2]))+np.deg2rad(pitch)
        eye=np.array(self.target)+np.linalg.norm(delta)*np.array([
            np.cos(el)*np.cos(azimuth),np.cos(el)*np.sin(azimuth),np.sin(el)])
        camera=self.base.scene.human_render_cameras["render_camera"].camera
        camera.set_local_pose(look_at(eye,self.target).sp)

    def apply(self, action, args):
        import demo
        import scene_display as display
        import numpy as np
        import torch
        from PIL import Image
        e=self.base
        if action=="reset":
            seed=args.get("seed")
            self.seed=secrets.randbelow(2**31) if seed is None else seed
            self.env.reset(seed=self.seed)
            if not torch.equal(self.arm_reference, e.agent.robot.get_state()):
                raise RuntimeError("重置后机械臂状态发生变化")
            self.shelf, self.grid_count = display.shelf_guide(e,demo)
            self.frames.clear()
        if action=="door" or (action=="motion" and "degrees" in args):
            rad=np.deg2rad(min(args["degrees"],float(np.rad2deg(e.door_open_qpos[0].item()))))
            e.cabinet.set_qpos(torch.full_like(e.cabinet.qpos,rad))
            e.cabinet.set_qvel(torch.zeros_like(e.cabinet.qvel))
        if action in ("view","motion"):
            self.orbit(args["yaw"],args["pitch"])
        elif action=="pick":
            labels = next((ids for number,ids in self.frames if number==args["frame"]),None)
            if labels is None:
                raise ValueError("画面已更新，请在当前画面重新点选")
            h,w=labels.shape
            hit=self.lookup.get(int(labels[min(h-1,int(args["y"]*h)),min(w-1,int(args["x"]*w))]))
            self.selected = hit if hit != self.selected else None
        camera=e.scene.human_render_cameras["render_camera"]
        stride=2 if args.get("preview") else 1
        front=display.capture(e,camera,stride)
        pixels, labels, depth=front
        behind={}
        if self.selected:
            pixels,depth,behind=display.cutaway(e,camera,front,self.objects[self.selected],stride)
        counts=display.paint_ranges(pixels,depth,camera,e,demo,self.shelf,stride)
        self.number+=1
        self.frames.append((self.number,labels))
        assert pixels.dtype==np.uint8 and pixels.shape==(600//stride,960//stride,3)
        buf=io.BytesIO()
        Image.fromarray(pixels).save(buf,format="JPEG",quality=62 if stride==2 else 88)
        def pos(actor):return actor.pose.p[0].detach().cpu().tolist()
        state=dict(seed=self.seed,robot=e.robot_uids,renderer=str(e.backend.render_device),
                   physics=e.backend.sim_backend,frame=self.number,selected=self.selected,
                   angle=float(np.rad2deg(e.cabinet.qpos[0,0].item())),
                   max_angle=float(np.rad2deg(e.door_open_qpos[0].item())),yaw=self.yaw,pitch=self.pitch,
                   cabinet=pos(e.cabinet),shelf=pos(e.source),capped=pos(e.bottle_screw_fixed),
                   open_bottle=pos(e.source_open),cap=pos(e.cap_twin),bowl=pos(e.target))
        if action=="inspect":
            state["arm_state"]=e.agent.robot.get_state()[0].cpu().tolist()
            state["arm_links"]=[link.pose.raw_pose[0].cpu().tolist() for link in e.agent.robot.get_links()]
            state["range_pixels"]=counts
            state["revealed_pixels"]={key:sum(behind.get(i,0) for i,_ in parts) for key,parts in self.objects.items()}
            state["shelf_grid"]={"tested":self.grid_count,"accepted":len(self.shelf)-1}
            picks={}
            from scipy.ndimage import distance_transform_edt
            for key,parts in self.objects.items():
                ys,xs=np.nonzero(np.isin(labels,[ident for ident,_ in parts]))
                if len(xs):
                    x0,y0=xs.min(),ys.min()
                    patch=np.zeros((ys.max()-y0+3,xs.max()-x0+3),dtype=bool)
                    patch[ys-y0+1,xs-x0+1]=True
                    py,px=np.unravel_index(distance_transform_edt(patch).argmax(),patch.shape)
                    picks[key]=[(float(x0+px-1)+.5)/labels.shape[1],(float(y0+py-1)+.5)/labels.shape[0],
                                len(xs),float(xs.mean()/labels.shape[1])]
            state["pick_points"]=picks
        return dict(state=state,jpeg=base64.b64encode(buf.getvalue()).decode("ascii"))

    def close(self):
        self.env.close()


def validate(req):
    action=req.get("action")
    fields={"frame":(),"inspect":(),"reset":("seed",),"door":("degrees",),"view":("yaw","pitch"),
            "pick":("frame","x","y"),"scene":("scene",),"case":("case",),
            "motion":("yaw","pitch","degrees")}
    if action not in fields or set(req)-{"action","target","seq","preview",*fields[action]}:raise ValueError("未知操作")
    if "target" in req and req["target"] not in STAGES:raise ValueError("未知场景")
    if "seq" in req and (type(req["seq"]) is not int or not 0<=req["seq"]<2**53):raise ValueError("无效序号")
    if "preview" in req and (type(req["preview"]) is not bool or action!="motion"):raise ValueError("无效预览")
    if action=="scene" and req.get("scene") not in ("cabinet","open","extract","long","OpenLaptop","TypeKeys","ClickMouse"):
        raise ValueError("未知场景")
    if action=="case" and (not isinstance(req.get("case"),str) or len(req["case"])!=3):
        raise ValueError("无效样点")
    if action=="reset" and req.get("seed") is not None:
        if type(req["seed"]) is not int or not 0<=req["seed"]<2**31:raise ValueError("种子超出范围")
    if action=="pick" and (type(req.get("frame")) is not int or req["frame"]<1):
        raise ValueError("无效帧编号")
    for key,lo,hi in [("degrees",0,180),("yaw",-180,180),("pitch",-25,40),("x",0,1),("y",0,1)]:
        if action=="motion" and key=="degrees" and key not in req:continue
        if key in fields[action] and (type(req.get(key)) not in (int,float)
                or not lo<=req[key]<=hi or not math.isfinite(req[key])):
            raise ValueError("参数超出范围")
    return action


def serve(port):
    from peer_scene import Peer
    pool=ScenePool(Overview,Peer)
    class Handler(BaseHTTPRequestHandler):
        protocol_version="HTTP/1.1"
        disable_nagle_algorithm=True
        def log_message(self,*args):pass
        def setup(self):
            super().setup()
            self.connection.settimeout(12)
        def send(self,obj,status=200,content_type=None):
            data=obj if content_type else json.dumps(obj,allow_nan=False).encode()
            self.send_response(status)
            self.send_header("Content-Type",content_type or "application/json")
            self.send_header("Content-Length",str(len(data)));self.send_header("Cache-Control","no-store")
            self.end_headers();self.wfile.write(data)
        def send_frame(self,reply):
            if reply is None:
                self.send(b"",204,"application/octet-stream")
            elif "application/x-dex-frame" in self.headers.get("Accept",""):
                meta=json.dumps(reply["state"],ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()
                blob=len(meta).to_bytes(4,"big")+meta+base64.b64decode(reply["jpeg"])
                self.send(blob,content_type="application/x-dex-frame")
            else:
                self.send(reply)
        def do_GET(self):
            if self.path=="/api/health":self.send({"id":IDENTITY,"job":os.environ.get("SLURM_JOB_ID")})
            elif self.path=="/api/warm":self.send(pool.status())
            elif self.path.startswith("/api/cached/"):
                stage=self.path.removeprefix("/api/cached/")
                if stage not in STAGES:self.send({"error":"未知场景"},404)
                else:self.send_frame(pool.snapshot(stage))
            elif self.path=="/":self.send((HERE/"index.html").read_bytes(),content_type="text/html; charset=utf-8")
            elif self.path=="/controls.js":self.send((HERE/"controls.js").read_bytes(),content_type="text/javascript; charset=utf-8")
            else:self.send({"error":"未知路径"},404)
        def do_POST(self):
            origin=self.headers.get("Origin")
            if origin and (urlsplit(origin).hostname not in ("127.0.0.1","localhost") or
                           urlsplit(origin).netloc!=self.headers.get("Host")):
                self.send({"error":"无效来源"},403);return
            if self.headers.get_content_type()!="application/json":
                self.send({"error":"需要 JSON"},415);return
            try:
                n=int(self.headers.get("Content-Length","0"))
                if not 0<n<=512:raise ValueError("请求大小无效")
                req=json.loads(self.rfile.read(n))
                if not isinstance(req,dict):raise ValueError("无效请求")
                if self.path=="/api/close":
                    self.send({"closed":True})
                    threading.Thread(target=self.server.shutdown,daemon=True).start();return
                if self.path!="/api/action":self.send({"error":"未知路径"},404);return
                action=validate(req)
            except (ValueError,TypeError) as exc:
                self.send({"error":str(exc)},400);return
            try:
                stage=req["scene"] if action=="scene" else req.get("target",pool.active)
                if action=="scene":pool.active=stage
                self.send_frame(pool.frame(stage,action,req))
            except (BrokenPipeError, ConnectionResetError):
                self.close_connection=True
            except ValueError as exc:self.send({"error":str(exc)},400)
            except Exception as exc:
                import traceback
                traceback.print_exc()
                self.send({"error":str(exc)},500)
    with ThreadingHTTPServer(("127.0.0.1",port),Handler) as server:
        pool.loader.start()
        def expire():
            # Give the presenter 30 minutes after warm-up, bounded separately by the job supervisor.
            pool.finished.wait(120)
            if not pool.stop.wait(1800):
                server.shutdown()
        threading.Thread(target=expire,daemon=True).start()
        try:server.serve_forever(poll_interval=.25)
        finally:
            pool.close()
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int,required=True)
    serve(parser.parse_args().port)
