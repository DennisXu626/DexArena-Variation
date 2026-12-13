"""Capture the registered main sensor on a fresh full replay of the qualified single-arm axis witness."""
import argparse
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import json
from unittest.mock import patch
import numpy as np
from PIL import Image,PngImagePlugin
import native as n
import single_chain as sc
from cpu_rng import isolate_cpu_rng
from short_packed_compare import compare
from utils.camera_configs import FAMILY_CAMERA_RIGS,build_family_base_camera
ROOT=Path(__file__).resolve().parent
CASE='short-axis-005-+30-cut109-yaw28.7-blend0.6604506-turn-T-Y-20-origin717'
def go(case, out, save_segmentation, complete=False):
    source=ROOT/'short-co-table'/case/'shared/cpu-717';ref=sc.read(source/'summary.json')
    out.mkdir(exist_ok=True,parents=True);replay=out/'replay'
    def camera(self):return [build_family_base_camera('screwing')]
    timeline=[];pixels=sha256();movie_file=out/'main-camera.mp4';fps=20
    def env(name,backend,lanes):
        assert backend=='cpu' and lanes==1
        g=n.gym.make(name,num_envs=1,sim_backend='physx_cpu',render_backend='sapien_cuda',obs_mode='state',render_mode=None,control_mode='pd_joint_pos',reconfiguration_freq=0,enhanced_determinism=True)
        e=g.unwrapped;rawstep=g.step;stage=next(k for k in sc.STAGES if 'NutBolt'+k+'-' in name)
        expected=ref['stages'][stage];frames={expected['first_native'][0]:stage}
        if stage=='TurnNut':frames[expected['frames']]='TurnNut-open-tail'
        if complete:frames[0]=stage+'-start'
        def capture(t,native):
            key=t in frames
            if not complete and not key:return
            e.scene.update_render(update_sensors=True,update_human_render_cameras=False);c=e._sensors['base_camera'];c.capture()
            def host_images(keys):
                return [n.torch.as_tensor(np.array(c.camera._render_cameras[0].get_picture(name),copy=True))[None] for name in keys]
            with patch.object(c.camera,'get_picture',host_images):
                images=c.get_obs(rgb=True,depth=False,segmentation=key,position=False)
            rgb=images['rgb'][0].cpu().numpy()
            if complete:
                buf=rgb.tobytes();writer.send(buf);pixels.update(buf);timeline.append(dict(stage=stage,step=t))
            if not key:return
            seg=images['segmentation'][0].cpu().numpy().squeeze()
            def actor_id(a):
                obj=a._objs[0];return getattr(obj,'entity',obj).per_scene_id
            actual=e.nut_revolute.links_map['threaded_nut'] if bool(e._nut_engaged[0]) else e.nut
            params=c.get_params();rt=n.take(params['extrinsic_cv']).reshape(3,4);eye=-rt[:,:3].T@rt[:,3];np.testing.assert_allclose(eye,FAMILY_CAMERA_RIGS['screwing'].base.eye_in_world_m,atol=1e-5)
            ids={'bolt':actor_id(e.bolt),'nut':actor_id(actual)}
            meta=dict(registration=name,case=case,seed=717,step=t,native=native,source_sha256=ref['frozen_source_sha256'],actual_pose=n.snapshot(e,0),eye_world_m=eye.tolist(),body_pixels={key:int((seg==value).sum()) for key,value in ids.items()})
            tag=frames[t]
            if save_segmentation:
                mask=out/(tag+'-segmentation.npz');np.savez_compressed(mask,segmentation=seg)
                meta.update(segmentation_ids=ids,segmentation_sha256=n.sha(mask))
            png=PngImagePlugin.PngInfo();png.add_text('Capture',json.dumps(meta));Image.fromarray(rgb).save(out/(tag+'.png'),pnginfo=png)
            (out/(tag+'.json')).write_text(json.dumps(meta,indent=2))
        def step(action):
            if complete and not e.elapsed_steps.item():capture(0,False)
            ret=rawstep(action);capture(e.elapsed_steps.item(),bool(ret[-1]['success'][0]));return ret
        g.step=step;return g
    with ExitStack() as cleanup:
        if complete:
            import imageio_ffmpeg
            assert not movie_file.exists(), movie_file
            writer=imageio_ffmpeg.write_frames(str(movie_file),(256,256),fps=fps,codec='libx264',pix_fmt_in='rgb24',
                                                output_params=['-threads','2','-filter_threads','1','-movflags','+faststart'])
            cleanup.callback(writer.close);writer.send(None)
        cleanup.enter_context(patch.object(n.NutBoltLongEnv,'_default_sensor_configs',property(camera)))
        cleanup.enter_context(patch.object(sc,'make',env))
        sc.formal(case,'shared','cpu','717',replay)
    grade=compare(source,replay/case/'shared/cpu-717');(out/'same-native-history.json').write_text(json.dumps(grade,indent=2))
    assert grade['equal'],grade
    if complete:
        expected=[dict(stage=stage,step=i) for stage,row in ref['stages'].items() for i in range(row['frames']+1)]
        assert timeline==expected
        report=dict(frame_count=len(timeline),fps=fps,rgb_sha256=pixels.hexdigest(),movie_sha256=n.sha(movie_file),
                    original_receipt_sha256=n.sha(source/'summary.json'),stages={s:row['frames'] for s,row in ref['stages'].items()},
                    frozen_sha256=ref['frozen_source_sha256'],same_history_sha256=n.sha(out/'same-native-history.json'))
        (out/'movie.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case',default=CASE)
    parser.add_argument('--out',type=Path,default=ROOT/'short-axis-native-frames')
    parser.add_argument('--save-segmentation',action='store_true')
    parser.add_argument('--complete',action='store_true')
    options=parser.parse_args()
    isolate_cpu_rng();go(options.case,options.out,options.save_segmentation,options.complete)
