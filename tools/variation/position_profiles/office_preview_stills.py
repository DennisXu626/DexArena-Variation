"""Record three zero-action task resets with the shared 1024 px Office display camera."""
import argparse
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from .office_entrypoints import compare, physics_poses, SEED
from .office_ordered_entries import BASE, LIVE


def capture(output):
    import gymnasium as gym
    from . import register
    from ..display_camera import DisplayCamera

    output.mkdir(parents=True,exist_ok=False)
    uid=register("office","rectangular","Long")
    config=dict(sim_backend="physx_cpu",render_backend="sapien_cpu",num_envs=1,control_mode="pd_joint_pos",
                obs_mode="state",reconfiguration_freq=0,display_views=True)
    bounds=json.loads(LIVE.read_bytes())["rectangles_mm"]
    receipt=dict(uid=uid,config=config,seed=SEED,version=subprocess.check_output(
        ["git","rev-parse","HEAD"],cwd=BASE).decode().strip(),registry_sha256=sha256(LIVE.read_bytes()).hexdigest(),
        driver_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),actions=0,frames={})
    with closing(gym.make(uid,**config)) as env:
        for label in ("centre","random","edge"):
            request={}
            for role,(x,y,u,v) in bounds.items():
                xy,angle=([(x+u)/2000,(y+v)/2000],0.)
                if label=="edge":
                    xy=[u/1000,(y if role=="mouse" else v)/1000]
                    angle={"keyboard":-30.,"mouse":-30.,"laptop":15.}[role]
                request[role+"_xy_m"]=xy
                request[role+"_yaw_deg"]=angle
            options={} if label=="random" else {"profile_layout":{"0":request}}
            _,info=env.reset(seed=SEED,options=options)
            scene=env.unwrapped
            record=info["profile_layout"]["0"]
            poses=physics_poses(scene,"Long",0)
            errors=compare(poses,record["layout"],bounds)
            if options:
                compare(poses,{r:[*request[r+"_xy_m"],request[r+"_yaw_deg"]]for r in bounds},bounds)
            if int(scene.elapsed_steps[0]) or scene.gpu_sim_enabled:
                raise ValueError("Expected a fresh CPU reset")
            frame=DisplayCamera(scene).save(output/(label+".png"))
            receipt["frames"][label]=dict(options=options,record=record,physical_poses=poses,errors=errors,
                    sha256=frame["sha256"],metadata_sha256=sha256((output/(label+".json")).read_bytes()).hexdigest())
            print(label,frame["sha256"],flush=True)
    (output/"resets.json").write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n",encoding="utf8")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    capture(parser.parse_args().output)
