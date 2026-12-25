"""Rank real successful dump demonstrations by closeness to fixed native yaw."""
import argparse
import json
from pathlib import Path
import pickle
import numpy as np
from scipy.spatial.transform import Rotation
from table_xy_common import demos


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    rows=[]
    for folder,meta in demos('dump'):
        if meta['num_actions']>350:continue
        raw=pickle.loads((folder/'raw_states.pkl').read_bytes())
        pan=np.asarray(raw[0]['actors']['dustpan']).reshape(-1,13)[0,:7]
        yaw=float(Rotation.from_quat(pan[[4,5,6,3]]).as_euler('xyz')[2])
        rows.append({'source':folder.name,'steps':meta['num_actions'],'initial_pan_xy_m':pan[:2].tolist(),
            'initial_yaw_rad':yaw,'initial_yaw_deg':float(np.rad2deg(yaw))})
    rows.sort(key=lambda v:(abs(v['initial_yaw_rad']),v['steps']))
    args.output.write_text(json.dumps({'status':'ranked_not_task_validated','candidates':rows},indent=2)+'\n')
    print(json.dumps(rows[:3]),flush=True)


if __name__=='__main__':main()
