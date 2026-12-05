"""Supplementary XY floor-footprint audit, not a contact-force proof.

Preserves native task success; separately flags centres outside the measured
pan floor footprint after transforming by the actual final pan pose.
"""
import argparse,json
from pathlib import Path
import numpy as np
p=argparse.ArgumentParser();p.add_argument('--report',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();d=json.loads(a.report.read_text());rows=[]
for row in d['points']:
 state=row.get('final_state',{});actors=state.get('actors',{});floor=state.get('pan_floor_local',{})
 if 'pan' not in actors or not floor:continue
 pan=np.array(actors['pan']);w,x,y,z=pan[3:]/np.linalg.norm(pan[3:]);r=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
 positions={key:((np.array(value[:3])-pan[:3])@r).tolist() for key,value in actors.items() if key.startswith('debris_')}
 inside={key:all(floor[axis][0]-.001<=v[i]<=floor[axis][1]+.001 for i,axis in enumerate(('x','y'))) for key,v in positions.items()}
 rows.append({'id':row['id'],'native_final_success':row.get('final_success',False),'all_centres_over_floor_xy':len(inside)==3 and all(inside.values()),'centres_local_m':positions,'per_cube':inside})
out={'scope':'XY centre-footprint proxy with 1mm tolerance, not support contacts or trajectory success','source':str(a.report),'expected':len(d['points']),'audited':len(rows),'all_over_floor_xy':sum(v['all_centres_over_floor_xy'] for v in rows),'points':rows};a.output.write_text(json.dumps(out,indent=2)+'\n');print({k:v for k,v in out.items() if k!='points'})
