"""Rank physical pour motion in successful recordings, not just initial yaw."""
import argparse
import json
from pathlib import Path
import pickle
import numpy as np
from scipy.spatial.transform import Rotation
from table_xy_common import demos


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);args=p.parse_args();rows=[]
    for folder,meta in demos('dump'):
        raw=pickle.loads((folder/'raw_states.pkl').read_bytes())
        pan=np.array([np.asarray(frame['actors']['dustpan']).reshape(-1,13)[0,:7] for frame in raw])
        rotations=Rotation.from_quat(pan[:,[4,5,6,3]])
        tilts=np.arccos(np.clip(1-2*(pan[:,4]**2+pan[:,5]**2),-1,1))
        outlet=pan[:,:3]+rotations.apply(np.tile([.11,0,-.008],(len(pan),1)))
        inside=np.linalg.norm(outlet[:,:2]-[-.12,.04],axis=1)<.10
        clear=outlet[:,2]>.24;strong=tilts>np.deg2rad(65)
        rows.append({'source':folder.name,'steps':meta['num_actions'],
            'max_tilt_deg':float(np.rad2deg(tilts.max())),
            'frames_above_65deg':int(strong.sum()),'clear_corridor_frames':int((inside&clear&strong).sum()),
            'initial_yaw_deg':float(rotations[0].as_euler('xyz',degrees=True)[2]),
            'peak_pan_pose':pan[int(np.argmax(tilts))].tolist()})
    rows.sort(key=lambda v:(-v['clear_corridor_frames'],-v['frames_above_65deg'],abs(v['initial_yaw_deg']),v['steps']))
    args.output.write_text(json.dumps({'status':'ranked_for_actual_testing','candidates':rows},indent=2)+'\n')
    print(json.dumps(rows[:8]),flush=True)


if __name__=='__main__':main()
