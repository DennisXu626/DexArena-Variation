"""Read-only CPU asset extraction, no SAPIEN or GPU; run where trimesh is installed."""
from pathlib import Path
import argparse, hashlib, json
import numpy as np
import trimesh

def main():
    p=argparse.ArgumentParser();p.add_argument('--assets',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False)
    ids={'pan':'21901bdd81f649e89af087ae6f67ca7e','bin':'bb540fc9fcb04a5aa13a5d9b72918f8f'}
    meta={'method':'trimesh.load(process=False,force=mesh), same as task glb_frame; raw pre-CoACD vertices','assets':{}}
    points={}
    for name,uid in ids.items():
        path=a.assets/'glb_cache'/f'{uid}.glb'
        m=trimesh.load(path,process=False,force='mesh')
        points[name]=np.asarray(m.vertices,dtype=np.float64)
        meta['assets'][name]={'path':str(path),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'vertices':len(m.vertices),'faces':len(m.faces)}
    np.savez_compressed(a.output/'raw_vertices.npz',**points)
    meta['npz_sha256']=hashlib.sha256((a.output/'raw_vertices.npz').read_bytes()).hexdigest()
    (a.output/'identity.json').write_text(json.dumps(meta,indent=2)+'\n')
    print(json.dumps(meta,indent=2))

if __name__=='__main__':main()
