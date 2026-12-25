"""Inspect actual debris transport timing without relying on lift height alone."""
import argparse
import json
from pathlib import Path
import pickle
import numpy as np
from table_xy_common import demos


def transport_events(paths):
    events=[]
    for i,path in enumerate(paths):
        initial=path[0,:2];final=np.median(path[-15:,:2],axis=0);v=final-initial
        progress=(path[:,:2]-initial)@v/max(float(v@v),1e-10)
        moved=np.linalg.norm(path[:,:2]-initial,axis=1)
        departed=np.flatnonzero((progress>.12)&(moved>.02))
        lift=int(departed[0]) if len(departed) else None
        arrived=np.flatnonzero((np.linalg.norm(path[:,:2]-final,axis=1)<.02)&(np.arange(len(path))>(lift or 0)))
        drop=int(arrived[0]) if len(arrived) else len(path)-1
        events.append({'index':i,'depart':lift,'drop':drop,
            'max_z_m':float(path[:,2].max()),'initial_xy_m':initial.tolist(),'final_xy_m':final.tolist()})
    events.sort(key=lambda v:float('inf') if v['depart'] is None else v['depart'])
    independent=all(v['depart'] is not None for v in events)
    independent &= all(a['drop']<b['depart'] for a,b in zip(events,events[1:]))
    return events,independent


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    rows=[]
    for folder,meta in demos('pick'):
        raw=pickle.loads((folder/'raw_states.pkl').read_bytes())
        paths=[np.array([np.asarray(frame['actors'][f'debris_{i}']).reshape(-1,13)[0,:3] for frame in raw]) for i in range(3)]
        events,independent=transport_events(paths)
        rows.append({'source':folder.name,'steps':meta['num_actions'],'events':events,'independent_transports':independent})
    args.output.write_text(json.dumps({'status':'timing_analysis_not_task_success','candidates':rows},indent=2)+'\n')
    print(json.dumps(rows[:3]),flush=True)
    print('separate-transport candidates',sum(v['independent_transports'] for v in rows),'/',len(rows))


if __name__=='__main__':main()
