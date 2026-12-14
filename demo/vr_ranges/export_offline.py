"""Export actual scene renders into one standalone HTML with no network requests."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
from pathlib import Path
import time
import urllib.request

from PIL import Image

HERE=Path(__file__).resolve().parent
VIEWS=[dict(id='left60',yaw=-60,pitch=0,label='左侧 60°'),
       dict(id='left30',yaw=-30,pitch=0,label='左侧 30°'),
       dict(id='front',yaw=0,pitch=0,label='机器人视角'),
       dict(id='right30',yaw=30,pitch=0,label='右侧 30°'),
       dict(id='right60',yaw=60,pitch=0,label='右侧 60°'),
       dict(id='top',yaw=0,pitch=55,label='俯视')]

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--url',default='http://127.0.0.1:18773')
    parser.add_argument('--output',type=Path,default=HERE.parents[1]/'outputs/vr-range-demo/offline')
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    cache=args.output/'frames';cache.mkdir(exist_ok=True)
    with urllib.request.urlopen(args.url+'/api/data') as r:data=json.load(r)
    config=dict(views=VIEWS,families=data['families'],unit='cm')
    fingerprint=hashlib.sha256(json.dumps(config,sort_keys=True).encode()).hexdigest()[:16]
    images={};measurements={};counts={}
    def export_family(family):
        entries={};positions={};count=0
        spec=data['families'][family]
        for p in spec['presets']:
            for view in VIEWS:
                for door in ([0] if family=='table' else [0,75]):
                    for guides in (0,1):
                        key=f'{family}/{p["id"]}/{view["id"]}/{door}/{guides}'
                        path=cache/f'{fingerprint}_{key.replace("/","_")}.webp'
                        meta=path.with_suffix('.json')
                        if not path.exists() or not meta.exists():
                            payload=dict(family=family,preset=p['id'],yaw=view['yaw'],pitch=view['pitch'],door=door,guides=bool(guides))
                            request=urllib.request.Request(args.url+'/api/frame',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
                            for attempt in range(3):
                                try:
                                    with urllib.request.urlopen(request,timeout=90) as r:reply=json.load(r)
                                    break
                                except OSError:
                                    if attempt==2:raise
                                    time.sleep(1)
                            assert reply['family']==family and reply['preset']==p['id']
                            image=Image.open(io.BytesIO(base64.b64decode(reply['jpeg'])))
                            image.save(path,format='WEBP',quality=78,method=4)
                            meta.write_text(json.dumps(reply['measured']),encoding='utf-8')
                        entries[key]=base64.b64encode(path.read_bytes()).decode()
                        positions[p['id']]=json.loads(meta.read_text(encoding='utf-8'))
                        count+=1
            print(f'{family}/{p["id"]}: exported {count} frames',flush=True)
        return family,entries,positions,count
    with ThreadPoolExecutor(max_workers=3) as pool:
        for family,entries,positions,count in pool.map(export_family,data['families']):
            images.update(entries);measurements[family]=positions;counts[family]=count
    html=(HERE/'index.html').read_text(encoding='utf-8')
    css=(HERE/'style.css').read_text(encoding='utf-8')
    app=(HERE/'app.js').read_text(encoding='utf-8')
    offline=(HERE/'offline.js').read_text(encoding='utf-8')
    # Preserve the shared UI and range diagrams; replace only live image transport.
    a=app.index('async function requestFrame(')
    b=app.index("$('#presets').onchange",a)
    transport=offline[:offline.index('// BOOT')]
    app=app[:a]+transport+'\n'+app[b:]
    a=app.index("fetch('/api/data')")
    app=app[:a]+offline[offline.index('// BOOT'):]
    bundle=dict(data=data,views=VIEWS,images=images,measurements=measurements)
    embedded=json.dumps(bundle,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
    html=html.replace('<link rel="stylesheet" href="/style.css">','<style>'+css+'</style>')
    html=html.replace('<script src="/app.js"></script>','<script id="offline-data" type="application/json">'+embedded+'</script><script>'+app+'</script>')
    html=html.replace('三场景 · Long','离线版 · 三场景 Long').replace('拖动旋转 · 固定初态','拖动切换角度 · 固定初态').replace('正在连接场景…','正在读取本地画面…')
    html=html.replace('门 / 盒盖 <input id="door" type="range" min="0" max="90" value="0">','门 / 盒盖 <input id="door" type="range" min="0" max="75" step="75" value="0">')
    options=''.join(f'<option value="{v["id"]}">{v["label"]}</option>' for v in VIEWS)
    html=html.replace('<button id="top">俯视</button>','<button id="top">俯视</button><select id="offline-view" aria-label="离线视角">'+options+'</select>')
    output=args.output/'DexArena_VR_Ranges_Offline.html'
    output.write_text(html,encoding='utf-8')
    assert 'fetch(' not in app
    assert 'src="/' not in html and 'href="/' not in html
    expected=sum(len(f['presets'])*len(VIEWS)*(1 if name=='table' else 2)*2 for name,f in data['families'].items())
    assert len(images)==expected
    report=dict(frames=len(images),counts=counts,layouts=sum(len(f['presets']) for f in data['families'].values()),views=len(VIEWS),bytes=output.stat().st_size,sha256=hashlib.sha256(output.read_bytes()).hexdigest(),sources={k:f['source'] for k,f in data['families'].items()})
    (args.output/'EXPORT_REPORT.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(str(output),report,flush=True)

if __name__=='__main__':main()
