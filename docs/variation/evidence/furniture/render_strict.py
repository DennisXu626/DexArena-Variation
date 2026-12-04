"""Re-render a cold, frozen, strict process and compare its object poses step by step."""
import argparse,hashlib,json
from pathlib import Path
from unittest.mock import patch
import gymnasium as gym
import numpy as np
import torch
from PIL import Image,ImageDraw
from chain import setup,CLASSES,NAMES,arr
from utils.camera_configs import build_family_base_camera

def go():
    root=Path(__file__).parent
    cli=argparse.ArgumentParser();cli.add_argument('--full',action='store_true');cli.add_argument('--source',type=Path);cli.add_argument('--destination',type=Path)
    cli.add_argument('--publication',action='store_true',help='Keep lossless RGB and require exact pose and event replay.')
    cli.add_argument('--nominal-photo',action='store_true',help='Capture only the verified nominal furniture reset.')
    cli.add_argument('--complete',action='store_true',help='Encode every measured step, retaining the existing sampled archive.')
    args=cli.parse_args()
    def cameras(self):return [build_family_base_camera('furniture')]
    if args.nominal_photo:
        from chain import start
        pair=json.loads((root/'step1-movement.json').read_text())['LayFlatPanel']['nominal']
        setup(0)
        with patch.object(CLASSES[0],'_default_sensor_configs',property(cameras)),gym.make('FurnitureAssemblyLayFlatPanel-Sharpa-v1',num_envs=1,sim_backend='physx_cpu',render_backend='cpu',obs_mode='state',control_mode='pd_joint_pos',reconfiguration_freq=0,render_mode=None,place_random_x=0,place_random_y=0) as env:
            e=env.unwrapped;env.reset(seed=717,options={'measured_furniture':start(pair['declared_rack'],pair['declared_free_rail'],1)})
            e.scene.update_render(update_sensors=True,update_human_render_cameras=False);cam=e.scene.sensors['base_camera'];cam.capture()
            rich=cam.get_obs(rgb=True,depth=False,segmentation=True,position=False);img=Image.fromarray(arr(rich['rgb'])[0].astype(np.uint8))
            xyz={role:arr(getattr(e,role).pose.raw_pose)[0].tolist() for role in ('rack','rail','panel')}
            for role,field in (('rack','declared_rack'),('rail','declared_free_rail')):np.testing.assert_allclose(xyz[role][:2],pair[field][:2],rtol=0,atol=1e-7)
            photo=root/'video/native-reset.png';img.save(photo)
            photo.with_suffix('.json').write_text(json.dumps(dict(poses=xyz,seed=717,rgb_sha256=hashlib.sha256(photo.read_bytes()).hexdigest(),camera='FAMILY_CAMERA_RIGS[furniture].base',source='step1-movement.json'),indent=2)+'\n')
        return
    src=args.source if args.source else root/('frozen-cold-three/717' if args.full else 'verify-cold/717-0.45-302-0.1--0.004/717')
    rec=json.loads((src/'receipt.json').read_text())
    dst=args.destination if args.destination else root/'video'/('cold-three' if args.full else 'strict');dst.mkdir(parents=True,exist_ok=True)
    images=[];meta=[];segs=[];keys={};movie_steps=[];movie_digest=hashlib.sha256();writer=None
    if args.complete:
        import imageio_ffmpeg
        assert args.publication and not (dst/'main-camera.mp4').exists()
        writer=imageio_ffmpeg.write_frames(str(dst/'main-camera.mp4'),(256,256),fps=20,codec='libx264',pix_fmt_in='rgb24',
                                           output_params=['-threads','2','-filter_threads','1','-movflags','+faststart'])
        writer.send(None)
    stages=list(enumerate(rec['stages'],start=0 if args.full else 1))
    for stage,st in stages:
        setup(stage)
        name=NAMES[stage]
        expected=json.loads((src/(name+'_trace.json')).read_text())
        markers=None
        if args.source:
            native=st['native_first'][0];markers={0,native} if stage==0 else {native} if stage==2 else {native}
            if args.publication:
                markers.update(t for t in st.get('handoff_steps',{}).values() if t is not None)
            if stage==1:
                from rail_solid_tip_analysis import compute
                steel=compute(np.asarray([f['rail'][0]for f in expected]),st['initial']['panel'][0]);mouth=next(iter(steel['mouth_entries']),None)
                if mouth is not None:markers.update({mouth,(mouth+native)//2})
        file=Path(st['tape']);assert hashlib.sha256(file.read_bytes()).hexdigest()==st['tape_sha256']
        actions=np.load(file)['actions']
        settings=dict(place_random_x=0,place_random_y=0) if stage==0 else {}
        with patch.object(CLASSES[stage],'_default_sensor_configs',property(cameras)),gym.make(st['task_id'],num_envs=1,sim_backend='physx_cpu',render_backend='cpu',obs_mode='state',control_mode='pd_joint_pos',reconfiguration_freq=0,render_mode=None,**settings) as env:
            initial=st['initial']
            if args.full:
                from chain import start
                initial=start(rec['rack'],rec['rail'],1) if stage==0 else rec['stages'][stage-1]['handoff']
            _,info=env.reset(seed=rec['seeds'][0],options={'measured_furniture':initial})
            e=env.unwrapped;cam=e.scene.sensors['base_camera']
            ids={k:int(v.per_scene_id[0]) for k,v in [('rack',e.rack),('panel',e.panel),('rail',e.rail.links_map['rail_body']),('screw',e.rail.links_map['screw_head'])]}
            first=None;largest=dict(panel=0.,rail=0.,screw_q=0.)
            def capture(t, archive=True):
                e.scene.update_render(update_sensors=True,update_human_render_cameras=False);cam.capture()
                dat=cam.get_obs(rgb=True,depth=False,segmentation=archive,position=False)
                rgb=arr(dat['rgb'])[0].astype(np.uint8)
                if writer is not None:
                    movie_steps.append((name,t));payload=rgb.tobytes();writer.send(payload);movie_digest.update(payload)
                if not archive:return
                seg=arr(dat['segmentation'])[0].squeeze().copy()
                im=Image.fromarray(rgb);images.append(im);segs.append(seg)
                meta.append(dict(stage=name,frame=t,native=bool(info['success'][0]),ids=ids,visible_px={k:int(np.count_nonzero(seg==v)) for k,v in ids.items()}))
                show=((0,0),(0,143),(1,242),(1,380),(1,646),(2,160)) if args.full else ((1,0),(1,245),(1,380),(1,616),(2,1),(2,181))
                if (t in markers) if markers is not None else ((stage,t) in show):
                    keys[name+f' {t}']=im
            capture(0)
            for i,ref in enumerate(expected):
                _,_,_,_,info=env.step(torch.as_tensor(actions[min(i,len(actions)-1)][None],dtype=torch.float32))
                for k,v in [('panel',e.panel.pose.raw_pose),('rail',e.rail.pose.raw_pose),('screw_q',e.rail.qpos)]:
                    largest[k]=max(largest[k],float(np.max(np.abs(arr(v)-ref[k]))))
                if bool(info['success'][0]) and first is None:first=i+1
                sampled=(i+1)%12==0 or (markers is not None and i+1 in markers) or i+1 in (1,143,160,181,242,245,380,616,646,len(expected))
                if sampled or writer is not None:capture(i+1,sampled)
            (dst/(name+'.json')).write_text(json.dumps(dict(first=first,original_first=st['native_first'][0],
                 compared_steps=len(expected),largest_component_gap=largest,source_sha256=st['tape_sha256'],fresh=True),indent=2))
            if args.publication:
                assert first==st['native_first'][0] and all(delta==0 for delta in largest.values()), (name,first,largest)
    images[0].save(dst/'chain.gif',save_all=True,append_images=images[1:],duration=110,loop=0)
    board=Image.new('RGB',(768,2*280),'#f3f3ee')
    draw=ImageDraw.Draw(board)
    for i,(lab,im) in enumerate(keys.items()):
        x=(i%3)*256;y=(i//3)*280;board.paste(im,(x,y));draw.text((x+8,y+256),lab,fill='#152c21')
    board.save(dst/'contact-sheet.png')
    np.savez_compressed(dst/'segmentation.npz',seg=segs)
    if args.publication:
        np.savez_compressed(dst/'rgb.npz',rgb=[np.asarray(image) for image in images])
    (dst/'receipt.json').write_text(json.dumps(dict(official='FAMILY_CAMERA_RIGS[furniture].base',source=src.relative_to(root).as_posix(),
       stage_proofs=[json.loads((dst/(NAMES[i]+'.json')).read_text()) for i,st in stages],frames=meta),indent=2))
    if writer is not None:
        writer.close()
        spans={NAMES[i]:json.loads((dst/(NAMES[i]+'.json')).read_text())['compared_steps'] for i,_ in stages}
        assert movie_steps==[(name,step) for name,total in spans.items() for step in range(total+1)]
        result=dict(frame_count=len(movie_steps),fps=20,stages=spans,rgb_sha256=movie_digest.hexdigest(),
                    movie_sha256=hashlib.sha256((dst/'main-camera.mp4').read_bytes()).hexdigest(),
                    original_receipt_sha256=hashlib.sha256((src/'receipt.json').read_bytes()).hexdigest())
        (dst/'movie.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':go()
