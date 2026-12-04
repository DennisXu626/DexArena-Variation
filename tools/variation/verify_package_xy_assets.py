"""Compare geometry inputs with every corresponding runtime OBJ/XML/URDF."""
import argparse
import hashlib
import json
from pathlib import Path


def main():
    p=argparse.ArgumentParser();p.add_argument('--geometry',type=Path,required=True)
    p.add_argument('--runtime',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();g=json.loads(args.geometry.read_text());rows=[]
    for name,expected in g['asset_sha256'].items():
        parts=name.replace('\\','/').split('/')
        if parts[0]=='package':path=args.runtime.joinpath(*parts)
        elif parts[0]=='apple_0':path=args.runtime/'robocasa/objects/objaverse/apple'/Path(*parts)
        elif parts[0]=='plate_1':path=args.runtime/'robocasa/objects/objaverse/plate'/Path(*parts)
        else:raise ValueError('unrecognized asset root: '+name)
        actual=hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None
        rows.append({'geometry_asset':name,'runtime_path':str(path),'expected':expected,'actual':actual,'match':actual==expected})
    report={'all_match':all(r['match'] for r in rows),'files':rows}
    args.output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'all_match':report['all_match'],'files':len(rows)}))
    if not report['all_match']:raise SystemExit(1)


if __name__=='__main__':main()
