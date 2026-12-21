"""Run and record the registered Pipette physics backend without an RGB renderer.

Preflight measures reset and physical hold. Replay takes a frozen source policy.
Neither result alone is full task clearance certification.
"""
import argparse
from contextlib import ExitStack, closing
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import platform

import gymnasium as gym
import numpy as np
import sapien
import torch

from . import register
from .pipette_guide import measure
from .pipette_trace import Trace
from .geometry import UnavailableLayout
from tasks.pipette_transfer.rectangular_layout import hole_offset, parked_gun


STAGES = ("AspirateLiquid", "DispenseLiquid", "Long")
LEGACY_POLICY_POINT = {"stand_xy_m": [-.232, -.243], "cup_xy_m": [-.173, .029], "rack_xy_m": [-.188, .370],
         "stand_yaw_deg": 90.0, "rack_yaw_deg": 0.0, "tube_hole": 4,
         "pipette_tip_offset_xy_m": [0., 0.], "pipette_tilt_xy_deg": [0., 0.]}
_CFG=Path(__file__).resolve().parents[3]/"tasks/pipette_transfer/rectangular_bounds.json"
POINT={**LEGACY_POLICY_POINT, **{k+"_xy_m":[v/1000 for v in xy] for k,xy in
                                 json.loads(_CFG.read_bytes())["review_anchor_mm"].items()}}



def xyz(actor, row=0):
    return actor.pose.raw_pose[row].detach().cpu().double().numpy()


def physical(env, row=0):
    return {name: xyz(getattr(env, name),row).tolist() for name in
            ("pipette_stand", "sample_cup", "tube_rack", "test_tube", "pipette")}


def transition_readback(base, step, action):
    def plain(value):
        if isinstance(value, dict):
            return {name: plain(v) for name, v in value.items()}
        return value[0].detach().cpu().tolist()

    robot = base.agent.robot
    return {
        "control_step": step,
        "action": None if action is None else action.tolist(),
        "state": plain(base.get_state_dict()),
        "controller_order": dict(base.agent.controller.action_mapping),
        "robot_active_joint_names": [joint.name for joint in robot.active_joints],
        "drive_position": plain(robot.get_drive_targets()),
        "drive_velocity": plain(robot.get_drive_velocities()),
    }


def reset_readback(base, point, row=0):
    poses = physical(base,row)
    tube = np.asarray(point["rack_xy_m"]) + hole_offset(point["tube_hole"],point["rack_yaw_deg"])
    errors = {key:float(np.linalg.norm(np.asarray(poses[actor][:2])-target)*1000)
              for key,actor,target in (("stand","pipette_stand",point["stand_xy_m"]),("cup","sample_cup",point["cup_xy_m"]),
                                       ("rack","tube_rack",point["rack_xy_m"]),("tube","test_tube",tube))}
    q = poses["tube_rack"][3:]
    rack_yaw = np.degrees(2*np.arctan2(q[3],q[0]))
    q = poses["pipette_stand"][3:]
    stand_yaw = np.degrees(2*np.arctan2(q[3],q[0]))
    expected,q=parked_gun(point["stand_xy_m"],point["stand_yaw_deg"],point.get("pipette_tip_offset_xy_m",[0,0]),
                          point.get("pipette_tilt_xy_deg",[0,0]),base.cfg.pipette_stand_z)
    expected[2]+=base.cfg.table_z
    actual=np.asarray(poses["pipette"][3:]);actual/=np.linalg.norm(actual)
    delta_q=min(np.linalg.norm(actual-q),np.linalg.norm(actual+q))
    gun_angle=float(np.degrees(4*np.arcsin(min(1,delta_q/2))))
    gun_error=float(np.linalg.norm(np.asarray(poses["pipette"][:3])-expected)*1000)
    return {"poses_xyz_wxyz":poses,"xy_errors_mm":errors,"stand_yaw_deg":float(stand_yaw),
            "rack_yaw_deg":float(rack_yaw),"gun_root_error_mm":gun_error,"gun_orientation_error_deg":gun_angle,
            "passed":bool(max(errors.values())<.01 and gun_error<.01 and gun_angle<.001 and
                abs(rack_yaw-point["rack_yaw_deg"])<.001 and abs(stand_yaw-point["stand_yaw_deg"])<.001)}


def environment(stage, backend, capture=False, display_views=False, fixed_hand_start=False):
    uid = register("pipette","rectangular",stage)
    renderer = ("sapien_cuda" if backend == "physx_cuda" else "sapien_cpu") if capture else "none"
    options={}
    if fixed_hand_start:
        from .pipette_hand_start import hand_reference
        options["fixed_finger_qpos"]=hand_reference(stage)
    env = gym.make(uid, num_envs=1, sim_backend=backend, render_backend=renderer, obs_mode="state",
                   control_mode="pd_joint_pos", reconfiguration_freq=0,
                   **({"display_views":display_views} if display_views else {}),**options)
    if env.unwrapped.device.type != ("cpu" if backend=="physx_cpu" else "cuda"):
        env.close()
        raise RuntimeError("Runtime selected a different physics device")
    return env


def capture_rgb(base, path):
    from PIL import Image
    base.scene.update_render(update_sensors=True, update_human_render_cameras=False)
    base.capture_sensor_data()
    sensor = base.scene.sensors["base_camera"]
    observed = sensor.get_obs(rgb=True,depth=False,position=False,segmentation=True)
    rgb = observed["rgb"][0].detach().cpu().numpy()
    config = sensor.config
    if rgb.dtype != np.uint8 or rgb.shape != (config.height,config.width,3):
        raise ValueError(f"Unexpected native camera buffer {rgb.shape} {rgb.dtype}")
    seg = observed["segmentation"][0].detach().cpu().numpy().squeeze()
    path.parent.mkdir(parents=True,exist_ok=True)
    Image.fromarray(rgb).save(path)
    raw = path.with_name(path.stem + "-sensor.npz")
    np.savez_compressed(raw, rgb=rgb, segmentation=seg, **{
        k:v.detach().cpu().numpy() for k,v in sensor.get_params().items()})
    ids = {k:[int(link.per_scene_id[0]) for link in (base.pipette.links if k=="pipette" else [getattr(base,k)])]
           for k in ("sample_cup","pipette_stand","tube_rack","test_tube","pipette")}
    return {"sensor":"base_camera","step":0,"size_wh":[config.width,config.height],
            "image":path.name,"image_sha256":sha256(path.read_bytes()).hexdigest(),
            "raw":raw.name,"raw_sha256":sha256(raw.read_bytes()).hexdigest(),"actor_ids":ids,
            "visible_pixels":{k:int(np.isin(seg,values).sum()) for k,values in ids.items()}}


class DisplayTrial:
    def __init__(self, base, directory, video, start, count):
        from tools.variation.display_camera import DisplayCamera
        self.camera=DisplayCamera(base)
        self.directory=directory
        self.first=0 if video else start
        self.last=None if video else start+count-1
        self.output=video if video else directory/"trial.mp4"
        self.output.parent.mkdir(parents=True,exist_ok=True)
        if directory:directory.mkdir(parents=True,exist_ok=True)
        self.stream=self.camera.recording(self.output,base.control_freq)
        self.frames=0;self.stills={};self.closed=False
        self.fps=base.control_freq
        self.record(0,["reset"])

    def record(self,step,events):
        if self.first<=step and (self.last is None or step<=self.last):
            self.stream.write(self.camera.frame("video"));self.frames+=1
        if self.directory:
            for event in events:
                if event in self.stills:continue
                path=self.directory/f"{event}-step{step}.png"
                self.camera.save(path,kind="still",step=step)
                self.stills[event]={"path":path.name,"step":step,"sha256":sha256(path.read_bytes()).hexdigest()}

    def close(self):
        if not self.closed:
            self.closed=True;self.stream.close()

    def receipt(self):
        self.close()
        return {"path":self.output.name,"sha256":sha256(self.output.read_bytes()).hexdigest(),
                "camera":self.camera.record(),"first_control_step":self.first,
                "last_control_step":self.first+self.frames-1,"frames":self.frames,"fps":self.fps,"stills":self.stills}


def reset_matrix(args, point):
    rows = []
    with closing(environment(args.stage, args.backend)) as env:
        base = env.unwrapped
        for hole, rack_yaw, stand_yaw in product(range(9), (-30,-15,0,15,30), (60,90,120)):
            request = dict(point, tube_hole=hole, rack_yaw_deg=rack_yaw, stand_yaw_deg=stand_yaw)
            env.reset(seed=args.seed, options={"profile_layout":{"0":request}})
            actual = reset_readback(base,request)
            guides = measure(base)
            rows.append({"tube_hole":hole,"rack_yaw_deg":rack_yaw,"stand_yaw_deg":stand_yaw,
                         "actual":actual,"guides":guides,
                         "passed":bool(actual["passed"] and guides["axis_inside"] and guides["wall_inside"])})
    return {"mode":"geometry readback at reset","stage":args.stage,"backend":args.backend,
            "point":point,"rows":rows,"passed":all(r["passed"] for r in rows),"formal_vote":None}


def run(args, point):
    with ExitStack() as sessions:
        video=getattr(args,"video",None)
        trial_dir=getattr(args,"trial_dir",None)
        show=bool(video or trial_dir)
        fixed_hand=getattr(args,"fixed_hand_start",False)
        env=sessions.enter_context(closing(environment(args.stage,args.backend,bool(args.rgb or show),display_views=(getattr(args,"detail",None) or True) if show else False,fixed_hand_start=fixed_hand)))
        base=env.unwrapped
        _, info = env.reset(seed=args.seed, options={"profile_layout":{"0":point}})
        reset=reset_readback(base,point)
        if fixed_hand:
            from .pipette_hand_start import verify_hand
            reset["fixed_hand"]=verify_hand(base,args.stage)
        if not reset["passed"]:
            raise RuntimeError(f"Unexpected physical reset: {reset}")
        handoff=None
        if args.source_tape:
            source=sessions.enter_context(closing(environment("AspirateLiquid",args.backend,fixed_hand_start=fixed_hand)))
            _,source_info=source.reset(seed=args.seed,options={"profile_layout":{"0":point}})
            source_hand=verify_hand(source.unwrapped,"AspirateLiquid") if fixed_hand else None
            source_trace=None
            source_trace_path=getattr(args,"source_trace",None)
            if source_trace_path:
                source_trace=Trace(source.unwrapped)
                source_trace.control(source_info)
                source.unwrapped._after_simulation_step=source_trace.step
            with np.load(args.source_tape,allow_pickle=False) as tape:
                source_actions=tape[args.source_key].copy()
            for action in source_actions:
                _,_,_,truncated,source_info=source.step(torch.as_tensor(action[None],device=base.device,dtype=torch.float32))
                if source_trace:source_trace.control(source_info)
                if truncated.item():break
            if source_trace:source_trace.write(source_trace_path)
            attempted=dict(source_tape_sha256=sha256(args.source_tape.read_bytes()).hexdigest(),
                source_trace_sha256=sha256(source_trace_path.read_bytes()).hexdigest() if source_trace else None,
                source_steps=int(source.unwrapped.elapsed_steps.item()),source_native_success=bool(source_info["success"].item()),
                source_poses=physical(source.unwrapped),initial_fixed_hand=source_hand)
            try:
                handoff=source.unwrapped.transfer_to(base)
            except UnavailableLayout as exc:
                return dict(mode="blocked receiver",stage=args.stage,backend=args.backend,seed=args.seed,point=point,
                    reset_readback=reset,actual_predecessor=attempted,blocked_reason=str(exc),formal_vote="U",fixed_hand_start=fixed_hand,
                    first_native_events={},final_native_success=None,trace_sha256=None,control_steps=0)
            handoff.update(**attempted,receiver_poses=physical(base))
            info=base.get_info()
        first_guide = measure(base)
        frame = capture_rgb(base,args.rgb) if args.rgb else None
        movie=None
        if video or trial_dir:
            movie=DisplayTrial(base,trial_dir,video,getattr(args,"trial_start",0),getattr(args,"trial_steps",32))
            sessions.callback(movie.close)
        if args.tape is None:
            controller = base.agent.controller
            qpos = base.agent.robot.qpos[0]
            policy = np.empty(env.action_space.shape[-1], dtype=np.float32)
            for name, (start, stop) in controller.action_mapping.items():
                indices = controller.controllers[name].active_joint_indices
                policy[start:stop] = qpos[indices].detach().cpu().numpy()
            actions = np.repeat(policy[None, :], args.hold_steps, axis=0)
            tape_hash = None
        else:
            with np.load(args.tape,allow_pickle=False) as archive:
                actions=archive[args.key].copy()
            tape_hash=sha256(args.tape.read_bytes()).hexdigest()
        if actions.ndim != 2 or tuple(actions.shape[1:]) != tuple(env.action_space.shape[-1:]) or not np.isfinite(actions).all():
            raise ValueError(f"Expected {env.action_space.shape[-1]} target joints")
        trace = None
        if args.trace:
            trace = Trace(base)
            trace.control(info)
            base._after_simulation_step = trace.step
        firsts={}
        transitions={}
        next_stage_step=None
        first_stage={str(int(info["stage"].item())):0}
        for step,action in enumerate(actions,1):
            _,_,_,truncated,info=env.step(torch.as_tensor(action[None],device=base.device,dtype=torch.float32))
            stage=str(int(info["stage"].item()))
            events=[]
            if step==next_stage_step:
                transitions[str(step)]=transition_readback(base,step,action)
            if stage not in first_stage:
                if args.stage=="Long":
                    transitions[str(step)]=transition_readback(base,step,action)
                    next_stage_step=step+1
                events.append("stage-"+stage)
                first_stage[stage]=step
            if trace:
                trace.control(info)
            for k in ("first_press","tip_was_in_cup","second_press","pipette_returned","tip_in_tube","success"):
                if k in info and bool(info[k].item()):
                    if k not in firsts and k in ("first_press","tip_in_tube","second_press","success"):events.append(k)
                    firsts.setdefault(k,step)
            if movie is not None:movie.record(step,events)
            if truncated.item(): break
        if trace:
            trace.write(args.trace)
        recording=None
        if movie is not None:
            recording=movie.receipt()
        return {"mode":"reset and hold" if args.tape is None else "action diagnostic",
                "backend":args.backend,"actual_device":str(base.device),"stage":args.stage,"seed":args.seed,
                "fixed_hand_start":fixed_hand,
                "sapien":sapien.__version__,"binding_sha256":sha256(Path(sapien.pysapien.__file__).read_bytes()).hexdigest(),
                "platform":platform.platform(),"torch":str(torch.__version__),"point":point,"reset_readback":reset,
                "initial_guides":first_guide,"final_guides":measure(base),"final_physical":physical(base),
                "reset_frame":frame,
                "recording":recording,
                "actual_predecessor":handoff,
                "control_steps":step,"first_native_events":firsts,"first_native_stage":first_stage,
                "transition_readback":transitions,
                "final_native_success":bool(info["success"].item()),
                "trace_sha256":sha256(args.trace.read_bytes()).hexdigest() if trace else None,
                "tape_sha256":tape_hash,"array":args.key if args.tape else None,
                "hard_clearance_verified":False,"formal_vote":None}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--backend",choices=("physx_cpu","physx_cuda"),required=True)
    p.add_argument("--fixed-hand-start",action="store_true",help="Use the original recorded CPU finger start through native reset")
    p.add_argument("--stage",choices=STAGES,default="Long")
    point=p.add_mutually_exclusive_group()
    point.add_argument("--point",type=json.loads,default=POINT)
    point.add_argument("--point-file",type=Path,help="Read a frozen explicit layout from a JSON file")
    p.add_argument("--seed",type=int,default=717)
    p.add_argument("--hold-steps",type=int,default=16)
    p.add_argument("--reset-matrix",action="store_true",help="Read all 135 hole/angle combinations at one centre")
    p.add_argument("--tape",type=Path)
    p.add_argument("--source-tape",type=Path,help="Physically run aspiration on this backend, then transfer its full returned state")
    p.add_argument("--source-key",default="right")
    p.add_argument("--source-trace",type=Path,help="Store every physical substep of the actual aspiration donor")
    p.add_argument("--trace",type=Path,help="Save every physics substep and original collision shapes to NPZ")
    p.add_argument("--rgb",type=Path,help="Save the unmodified registered base_camera reset PNG and native buffers")
    p.add_argument("--video",type=Path,help="Record every actual control step on the shared 1440x1080 presentation camera")
    p.add_argument("--trial-dir",type=Path,help="Save 1024x1024 representative stages plus a continuous framing trial")
    p.add_argument("--trial-start",type=int,default=0)
    p.add_argument("--trial-steps",type=int,default=32)
    p.add_argument("--key")
    p.add_argument("--out",type=Path,required=True)
    from tools.variation.display_camera import detail_argument
    detail_argument(p)
    args=p.parse_args()
    if args.point_file:
        args.point=json.loads(args.point_file.read_bytes())
    if args.hold_steps<1 or args.tape is not None and not args.key:
        p.error("Supply a positive hold budget or a tape and key")
    if args.trial_start<0 or args.trial_steps<1:p.error("Trial start must be nonnegative and number of frames positive")
    if args.reset_matrix and (args.rgb or args.trace or args.tape or args.video or args.trial_dir):
        p.error("Matrix mode reads all reset poses; run a single case for RGB, trace or actions")
    if args.reset_matrix and args.fixed_hand_start:p.error("Use pipette_initial for a fixed-hand calibration")
    if args.source_tape and (args.stage!="DispenseLiquid" or args.tape is None):
        p.error("A physical predecessor requires a DispenseLiquid receiver action")
    result=reset_matrix(args,args.point) if args.reset_matrix else run(args,args.point)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,allow_nan=False,indent=2)+"\n",encoding="utf8")
    if args.reset_matrix:
        print(args.stage, args.backend, sum(r["passed"] for r in result["rows"]), "/", len(result["rows"]))
        return int(not result["passed"])
    print(result["mode"],result.get("actual_device",args.backend),result["stage"],result["reset_readback"]["passed"],
          result.get("first_native_events",result.get("blocked_reason")))


if __name__=="__main__":
    raise SystemExit(main())
