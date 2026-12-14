"""Check each fixed layout via the live API and save representative renders."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import time
import urllib.request

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--url',default='http://127.0.0.1:18773');parser.add_argument('--output',type=Path,default=Path('outputs/vr-range-demo/checks'))
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    data=json.load(urllib.request.urlopen(args.url+'/api/data'))
    result=[]
    def frame(family,preset,**extra):
        request=urllib.request.Request(args.url+'/api/frame',data=json.dumps(dict(family=family,preset=preset,**extra)).encode(),headers={'Content-Type':'application/json'})
        return json.load(urllib.request.urlopen(request,timeout=180))
    for family,spec in data['families'].items():
        for p in spec['presets']:
            start=time.monotonic();reply=frame(family,p['id'])
            assert reply['preset']==p['id'] and reply['family']==family
            assert reply['renderer']=='cuda:0'
            for key,xy in p['layout'].items():
                if key=='apple':
                    import math
                    parent='box' if family=='package' else 'fridge'
                    angle=math.radians(p.get('yaw_deg',{}).get(parent,0))
                    xy=[p['layout'][parent][0]+math.cos(angle)*xy[0]-math.sin(angle)*xy[1],p['layout'][parent][1]+math.sin(angle)*xy[0]+math.cos(angle)*xy[1]]
                assert max(abs(a-b) for a,b in zip(xy,reply['measured'][key]))<.001,(family,p['id'],key,xy,reply['measured'][key])
            result.append(dict(family=family,preset=p['id'],seconds=round(time.monotonic()-start,2),measured=reply['measured']))
            if p['id'] in ('reference','center','long_boundary'):
                (args.output/f'{family}_{p["id"]}.jpg').write_bytes(base64.b64decode(reply['jpeg']))
            print(f'{family}/{p["id"]}: OK',flush=True)
        # Reapplying a fixture after all other fixtures must produce the same image.
        a=frame(family,'reference');b=frame(family,'reference')
        assert a['measured']==b['measured']
        assert hashlib.sha256(base64.b64decode(a['jpeg'])).digest()==hashlib.sha256(base64.b64decode(b['jpeg'])).digest()
        top=frame(family,'reference',pitch=55,guides=False)
        assert top['measured']==a['measured'] and top['jpeg']!=a['jpeg']
        (args.output/f'{family}_top.jpg').write_bytes(base64.b64decode(top['jpeg']))
        if family!='table':
            opened=frame(family,'reference',door=75)
            assert opened['measured']==a['measured']
    (args.output/'results.json').write_text(json.dumps(dict(checked=len(result),results=result),indent=2),encoding='utf-8')
    print(f'Checked {len(result)} layouts; coordinate readbacks, repeatability, camera and door controls passed.')
if __name__=='__main__':main()
