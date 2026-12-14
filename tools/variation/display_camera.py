"""Fixed, independently rendered views for placement review. Importing needs only NumPy."""
from hashlib import sha256
import json
from math import atan, degrees
from pathlib import Path

import numpy as np

EYE_M = (-0.39048197, 0.10000, 1.08000)
TARGET_M = (-0.12114399, 0.10000, 0.34000)
SIZES = {"coarse": (256, 256), "still": (1024, 1024), "video": (1440, 1080)}
VFOV_DEG = 90.0


def camera_spec(kind):
    w, h = SIZES[kind]
    return dict(name="position_" + kind, eye_in_world_m=list(EYE_M),
                target_in_world_m=list(TARGET_M), image_up_in_world=[0.,0.,1.],
                width=w, height=h, near_m=.01, far_m=100., vertical_fov_deg=VFOV_DEG)


def calibration(kind):
    """Ideal pixel intrinsics and world-to-CV transform. X right, Y down, Z forward."""
    return _projection(camera_spec(kind))


def detail_config(values):
    """Optional scene-specific close-up. The three primary views stay immutable."""
    params = np.asarray(values, dtype=float)
    if params.shape != (7,) or not np.isfinite(params).all() or not 1 < params[6] < 150:
        raise ValueError("Expected finite eye xyz, target xyz and a vertical angle in degrees")
    if np.linalg.norm(params[:2]-params[3:5]) < 1e-5:
        raise ValueError("The close-up must have a defined world-up orientation")
    return dict(camera_spec("still"), name="position_detail", eye_in_world_m=params[:3].tolist(),
                target_in_world_m=params[3:6].tolist(), vertical_fov_deg=float(params[6]))


def closeups(values):
    """One auxiliary camera per contact region. Old flat requests still work."""
    if values is True:
        return {}
    data=np.asarray(values,dtype=float)
    if data.ndim==1:
        data=data[None]
    if data.ndim!=2 or data.shape[1]!=7 or not len(data):
        raise ValueError("Expected one or more seven-value views")
    result={}
    for index,row in enumerate(data):
        label="detail" if index==0 else "detail"+str(index+1)
        result[label]=dict(detail_config(row),name="position_"+label)
    return result


def detail_argument(parser):
    parser.add_argument("--detail", action="append", type=float, nargs=7, metavar=("EX","EY","EZ","TX","TY","TZ","VFOV"),
                        help="Record a synchronized close-up (world m, degrees). Repeat for more views.")


def _projection(cfg):
    w,h = cfg["width"],cfg["height"]
    f = h / (2*np.tan(np.radians(cfg["vertical_fov_deg"]/2)))
    eye = cfg["eye_in_world_m"]
    direction = np.subtract(cfg["target_in_world_m"],eye)
    direction /= np.linalg.norm(direction)
    right = np.cross(direction,cfg["image_up_in_world"])
    right /= np.linalg.norm(right)
    r = np.stack([right,np.cross(direction,right),direction])
    return dict(**cfg, horizontal_fov_deg=degrees(2*atan(w/(2*f))),
                intrinsic_cv=[[f,0,w/2],[0,f,h/2],[0,0,1]],
                extrinsic_cv=np.c_[r,-r@eye].tolist())


def _pixels(frame, kind):
    w,h=SIZES[kind]
    a=np.asarray(frame)
    if a.dtype != np.uint8 or a.shape != (h,w,3):
        raise ValueError(f"Expected {w} by {h} RGB8 from {kind}, got {a.shape} {a.dtype}")
    return np.ascontiguousarray(a)


class _Stream:
    def __init__(self, path, fps, kind="video", projection=None):
        import imageio_ffmpeg
        import subprocess
        path=Path(path)
        if not np.isfinite(fps) or fps<=0:
            raise ValueError("Expected positive finite frame rate")
        path.parent.mkdir(parents=True, exist_ok=True)
        self.kind=kind
        self.projection=projection or calibration(kind)
        w,h=SIZES[kind]
        self.path,self.frames,self.fps=path,0,float(fps)
        command=[imageio_ffmpeg.get_ffmpeg_exe(),"-hide_banner","-loglevel","error","-y",
                 "-f","rawvideo","-pix_fmt","rgb24","-s",f"{w}x{h}","-r",str(self.fps),
                 "-i","-","-an","-c:v","libx264","-threads","2","-preset","veryfast",
                 "-crf","17","-pix_fmt","yuv420p","-movflags","+faststart",str(path)]
        self.process=subprocess.Popen(command,stdin=subprocess.PIPE)

    def write(self, rgb):
        self.process.stdin.write(_pixels(rgb,self.kind).tobytes())
        self.frames+=1

    def close(self):
        if self.process.stdin.closed:
            return
        self.process.stdin.close()
        if self.process.wait()!=0 or not self.frames:
            raise RuntimeError(f"Empty or incomplete video {self.path}")
        meta=dict(camera=self.projection,frames=self.frames,fps=self.fps,
                  sha256=sha256(self.path.read_bytes()).hexdigest())
        self.path.with_suffix(".video.json").write_text(json.dumps(meta,indent=2)+"\n")

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.close()


class _PairedStream:
    """One write per simulated instant. A missing view invalidates the pair."""
    def __init__(self, display, path, fps):
        self.display = display
        self.path = Path(path)
        self.calibration = display.record()
        from contextlib import ExitStack
        self.streams=ExitStack()
        with self.streams as stream:
            self.main=stream.enter_context(_Stream(path, fps))
            self.views={name:stream.enter_context(_Stream(
                self.path.with_suffix("."+name+".mp4"),fps,kind="still",projection=spec["expected"]))
                for name,spec in self.calibration.items() if name.startswith("detail")}
            self.detail=self.views["detail"]
            self.streams=stream.pop_all()
        self.steps = []

    def write(self, rgb):
        tick = int(self.display.base.elapsed_steps[0].item())
        if self.steps and tick <= self.steps[-1]:
            raise RuntimeError("Non-monotone paired frame")
        self.main.write(rgb)
        for name,stream in self.views.items():
            stream.write(self.display.frame(name))
        if int(self.display.base.elapsed_steps[0].item()) != tick:
            raise RuntimeError("Close-up and primary exposure differ in time")
        self.steps.append(tick)

    def close(self):
        self.streams.close()
        if any(self.main.frames!=v.frames for v in self.views.values()) or len(self.steps)!=self.main.frames:
            raise RuntimeError("Unpaired close-up")
        receipt=dict(control_steps=self.steps,fps=self.main.fps,calibration=self.calibration,
                     main_sha256=sha256(self.path.read_bytes()).hexdigest())
        for key,stream in self.views.items():
            receipt[key+"_sha256"]=sha256(stream.path.read_bytes()).hexdigest()
        self.path.with_suffix(".sync.json").write_text(json.dumps(receipt,indent=2)+"\n")

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.close()


def install_display_cameras(base):
    """Create render-only cameras before SAPIEN finalises its GPU scene."""
    from mani_skill.sensors.camera import Camera, CameraConfig
    from mani_skill.utils import sapien_utils
    if base.num_envs!=1:
        raise ValueError("Display recording requires a single environment")
    scene=base.scene
    target=scene.human_render_cameras
    if any(camera_spec(kind)["name"] in target for kind in ("still","video")):
        raise RuntimeError("Duplicate display camera registration")
    configs = [camera_spec(kind) for kind in ("still","video")]
    configs.extend(closeups(base._display_views).values())
    for cfg in configs:
        config=CameraConfig(uid=cfg["name"],pose=sapien_utils.look_at(eye=cfg["eye_in_world_m"],target=cfg["target_in_world_m"]),
                            width=cfg["width"],height=cfg["height"],fov=np.radians(cfg["vertical_fov_deg"]),
                            near=cfg["near_m"],far=cfg["far_m"])
        target[cfg["name"]]=Camera(config,scene)


class DisplayCamera:
    """Bind after reset to cameras requested using gym.make(..., display_views=True)."""
    def __init__(self, base):
        self.base=base
        self.scene=base.scene
        self.native=tuple((k,id(v)) for k,v in self.scene.sensors.items())
        try:
            self.cameras={k:self.scene.human_render_cameras[camera_spec(k)["name"]] for k in ("still","video")}
            self.views=closeups(base._display_views)
            for label,spec in self.views.items():
                self.cameras[label]=self.scene.human_render_cameras[spec["name"]]
        except KeyError as exc:
            raise RuntimeError("Request display_views=True at creation, before the first sensor render") from exc

    def frame(self, kind):
        import torch
        if self.scene is not self.base.scene or self.native!=tuple((k,id(v)) for k,v in self.scene.sensors.items()):
            raise RuntimeError("The scene or its task sensors were reconfigured")
        camera=self.cameras[kind]
        self.scene.update_render(update_sensors=False,update_human_render_cameras=True)
        camera.capture()
        rgb=camera.get_obs(rgb=True,depth=False,position=False,segmentation=False)["rgb"][0,:,:,:3]
        if torch.is_tensor(rgb):
            rgb=rgb.detach().cpu().numpy()
        return _pixels(rgb,"still" if kind in self.views else kind).copy()

    def record(self):
        results={}
        for kind,camera in self.cameras.items():
            ideal=(_projection(self.views[kind]) if kind in self.views else calibration(kind))
            observed={}
            for key,value in camera.get_params().items():
                if hasattr(value,"detach"):
                    value=value.detach().cpu().numpy()
                m=np.asarray(value)
                if m.ndim==3:
                    m=m[0]
                if key in ("intrinsic_cv","extrinsic_cv"):
                    expected=np.asarray(ideal[key])
                    if not np.allclose(m[:3],expected,rtol=0,atol=2e-3 if key=="intrinsic_cv" else 2e-5):
                        raise ValueError(f"Incorrect {kind} {key}: {m}")
                observed[key]=m.tolist()
            if not {"intrinsic_cv","extrinsic_cv"}<=observed.keys():
                raise RuntimeError("Camera calibration is unavailable")
            results[kind]=dict(expected=ideal,measured=observed)
        return results

    def save(self,path,kind="still",step=0):
        from PIL import Image
        path=Path(path)
        if path.suffix.lower()!=".png":
            raise ValueError("A raw display frame must be a PNG")
        path.parent.mkdir(parents=True,exist_ok=True)
        pixels=self.frame(kind)
        Image.fromarray(pixels).save(path)
        record=dict(step=int(step),kind=kind,calibration=self.record()[kind],
                    native_sensors=[k for k,_ in self.native],backend=self.base.backend.sim_backend,
                    sha256=sha256(path.read_bytes()).hexdigest())
        path.with_suffix(".json").write_text(json.dumps(record,indent=2)+"\n")
        return record

    def recording(self,path,fps):
        if "detail" in self.cameras:
            return _PairedStream(self,path,fps)
        return self.stream(path,fps)

    @staticmethod
    def stream(path,fps):
        return _Stream(path,fps)
