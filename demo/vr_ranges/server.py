"""Three Long task range presentation. CPU physics, allocated GPU rendering."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import subprocess
import sys
import threading
import traceback

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
DATA=json.loads((HERE/'ranges.json').read_text(encoding='utf-8'))

class Scene:
    def __init__(self,family):
        import importlib
        import math
        import numpy as np
        import gymnasium as gym
        from mani_skill.utils.sapien_utils import look_at
        sys.path.insert(0,str(ROOT))
        importlib.import_module(DATA['families'][family]['module'])
        self.family=family; self.spec=DATA['families'][family]
        self.target=np.array([-.12,-.03,.16])
        self.eye=np.array([-1.5,.65,1.35])
        self.env=gym.make(self.spec['env'],num_envs=1,sim_backend='physx_cpu',
             render_backend='sapien_cuda:0',obs_mode='state',render_mode='rgb_array',
             robot_init_qpos_noise=0.,reconfiguration_freq=0,
             human_render_camera_configs=dict(width=1100,height=740,fov=.95,pose=look_at(self.eye,self.target)))
        self.base=self.env.unwrapped
        self.env.reset(seed=7)
        e=self.base
        self.actors=dict(box=e.box,plate=e.plate,apple=e.apple) if family=='package' else (
            dict(pan=e.pan,bin=e.bin,**{f'debris_{i+1}':d for i,d in enumerate(e.debris)}) if family=='table' else
            dict(fridge=e.fridge,blender=e.blender,lid=e.lid,apple=e.apple))
        self.original={k:(v.pose.sp.p.copy(),v.pose.sp.q.copy()) for k,v in self.actors.items()}
        self.arm=self.base.agent.robot.get_state().clone()
        self.camera=next(iter(e.scene.human_render_cameras.values()))
        self.current=None

    def apply(self,request):
        import math
        import numpy as np
        import sapien
        from mani_skill.utils.structs import Pose
        from mani_skill.utils.sapien_utils import look_at
        from PIL import Image,ImageDraw,ImageColor
        case=next(p for p in self.spec['presets'] if p['id']==request.get('preset','reference'))
        layout=case['layout']
        measured={}
        for key,obj in self.actors.items():
            p,q=[v.copy() for v in self.original[key]]
            angles=case.get('yaw_deg',{})
            if self.family=='package' or key in angles:
                angle=math.radians(angles.get(key,0))/2
                q=np.array([math.cos(angle),0,0,math.sin(angle)])
            xy=np.array(layout[key],dtype=float)/100
            if key=='apple':
                parent='box' if self.family=='package' else 'fridge'
                # Local coordinates are rotated with the actual parent pose.
                parent_q=self.actors[parent].pose.sp.q
                rot=sapien.Pose(q=parent_q).to_transformation_matrix()[:2,:2]
                xy=np.array(layout[parent])/100+rot@xy
                p[2]+=self.actors[parent].pose.sp.p[2]-self.original[parent][0][2]
            p[:2]=xy
            obj.set_pose(Pose.create(sapien.Pose(p,q)))
            measured[key]=[round(float(v)*100,5) for v in obj.pose.sp.p[:2]]
            assert np.linalg.norm(np.array(measured[key])/100-xy)<1e-5,(key,xy,measured[key])
        assert self.base.agent.robot.get_state().equal(self.arm),'Robot pose changed'
        door=float(request.get('door',0))
        if self.family=='juice':
            q=self.base.fridge.get_qpos().clone(); q[:]=math.radians(door)
            self.base.fridge.set_qpos(q)
        elif self.family=='package' and door:
            q=self.base.box.get_qpos().clone(); q[:]=math.radians(door)
            self.base.box.set_qpos(q)
        elif self.family=='package':
            q=self.base.box.get_qpos().clone(); q[:]=0
            self.base.box.set_qpos(q)
        yaw=math.radians(float(request.get('yaw',0))); pitch=math.radians(float(request.get('pitch',0)))
        delta=self.eye-self.target
        a=math.atan2(delta[1],delta[0])+yaw
        b=min(1.53,max(.12,math.atan2(delta[2],np.linalg.norm(delta[:2]))+pitch))
        eye=self.target+np.linalg.norm(delta)*np.array([math.cos(a)*math.cos(b),math.sin(a)*math.cos(b),math.sin(b)])
        self.camera.camera.set_local_pose(look_at(eye,self.target).sp)
        sys.path.insert(0,str(ROOT/'demo/pairpc_overview'))
        from scene_display import capture
        pixels,ids,depth=capture(self.base,self.camera,2 if request.get('preview') else 1)
        image=Image.fromarray(pixels)
        if request.get('guides',True):
            stride=2 if request.get('preview') else 1
            params=self.camera.get_params()
            extr=params['extrinsic_cv'][0].cpu().numpy()
            K=params['intrinsic_cv'][0].cpu().numpy().copy(); K[:2]/=stride
            overlay=Image.new('RGBA',image.size); pen=ImageDraw.Draw(overlay)
            for key,r in self.spec['regions'].items():
                xy=np.array(r['polygon'])/100
                z=.003
                if r['frame']!='world':
                    parent=r['frame']; pq=self.actors[parent].pose.sp
                    xy=xy@pq.to_transformation_matrix()[:2,:2].T+pq.p[:2]
                    z=float(self.actors['apple'].pose.sp.p[2])
                pts=np.column_stack([xy,np.full(len(xy),z)])
                plane=pts@extr[:3,:3].T+extr[:3,3]
                if plane[:,2].min()<=0:continue
                uv=plane@K.T; pts=[tuple(v) for v in (uv[:,:2]/uv[:,2:]).tolist()]
                rgb=ImageColor.getrgb(r['color'])
                pen.polygon(pts,fill=(*rgb,40));pen.line(pts+[pts[0]],fill=(*rgb,230),width=3)
                for i,(x,y) in enumerate(pts,1):
                    pen.ellipse((x-4,y-4,x+4,y+4),fill=(*rgb,255))
                    pen.text((x+5,y+4),f'C{i}',fill=(*rgb,255))
            image=Image.alpha_composite(image.convert('RGBA'),overlay).convert('RGB')
        buf=io.BytesIO();image.save(buf,format='JPEG',quality=85)
        visible={}
        for key,obj in self.actors.items():
            raw=obj._objs[0]
            pieces=raw.get_links() if hasattr(raw,'get_links') else [raw]
            identifiers=[int(getattr(v,'entity',v).per_scene_id) for v in pieces]
            visible[key]=int(np.isin(ids,identifiers).sum())
        return dict(jpeg=base64.b64encode(buf.getvalue()).decode(),measured=measured,
                    xyz_cm={k:[float(v)*100 for v in obj.pose.sp.p] for k,obj in self.actors.items()},
                    visible_pixels=visible,preset=case['id'],family=self.family,renderer=str(self.base.backend.render_device))

class Worker:
    def __init__(self,family):
        self.proc=subprocess.Popen([sys.executable,'-B',__file__,'--worker',family],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1)
    def frame(self,request):
        self.proc.stdin.write(json.dumps(request)+'\n');self.proc.stdin.flush()
        line=self.proc.stdout.readline()
        if not line:raise RuntimeError('场景进程已退出，请查看服务器日志')
        result=json.loads(line)
        if 'error' in result:raise RuntimeError(result['error'])
        return result

def worker(family):
    # Simulator logs go to stderr; stdout carries only the line protocol.
    protocol=sys.stdout;sys.stdout=sys.stderr
    scene=None
    try:
        for line in sys.stdin:
            try:
                if scene is None:scene=Scene(family)
                result=scene.apply(json.loads(line))
            except Exception as e:
                traceback.print_exc();result={'error':str(e)}
            protocol.write(json.dumps(result)+'\n');protocol.flush()
    finally:
        if scene:scene.env.close()

def serve(port):
    workers={}; executors={k:ThreadPoolExecutor(max_workers=1) for k in DATA['families']}
    lock=threading.Lock()
    def frame(req):
        family=req['family']
        if family not in executors:raise ValueError('未知场景')
        def run():
            if family not in workers:workers[family]=Worker(family)
            return workers[family].frame(req)
        return executors[family].submit(run).result()
    class Handler(BaseHTTPRequestHandler):
        def send(self,status,content,mime):
            self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(content)));self.end_headers();self.wfile.write(content)
        def do_GET(self):
            if self.path=='/api/data':return self.send(200,json.dumps(DATA,ensure_ascii=False).encode(),'application/json; charset=utf-8')
            names={'/':'index.html','/app.js':'app.js','/style.css':'style.css'}
            if self.path not in names:return self.send(404,b'Not found','text/plain')
            p=HERE/names[self.path]
            self.send(200,p.read_bytes(),{'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css'}[p.suffix])
        def do_POST(self):
            try:
                if self.path!='/api/frame':return self.send(404,b'Not found','text/plain')
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<8192:raise ValueError('请求过大')
                result=frame(json.loads(self.rfile.read(n)))
                self.send(200,json.dumps(result).encode(),'application/json')
            except Exception as e:
                traceback.print_exc();self.send(500,json.dumps({'error':str(e)}).encode(),'application/json')
    server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    print(f'VR range demo http://127.0.0.1:{port}',flush=True)
    try:server.serve_forever()
    finally:
        server.server_close()
        for w in workers.values():w.proc.terminate()

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--worker');parser.add_argument('--port',type=int,default=18773)
    args=parser.parse_args()
    worker(args.worker) if args.worker else serve(args.port)
