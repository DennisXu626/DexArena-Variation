"""Finite fixed-yaw exploratory grids; not a random sampling policy or final domain."""
import argparse
from itertools import product
import json
from pathlib import Path


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    native={'pan':[-.12,-.52],'bin':[-.12,.04]}
    domains={'pan':{'x':[-.265,-.215,-.165,-.115,-.065],'y':[-.67,-.62,-.57,-.52,-.47]},
        'bin':{'x':[-.27,-.22,-.17,-.12,-.07,-.02],'y':[.02,.07,.12,.17,.22]},
        'debris_1':{'x':[-.316,-.266,-.216,-.166,-.116],'y':[-.37,-.345,-.32]},
        'debris_2':{'x':[-.075,-.025,.025],'y':[-.33,-.28,-.23,-.18,-.13]},
        'debris_3':{'x':[-.28,-.23,-.18,-.13],'y':[-.28,-.23,-.18,-.13]}}
    anchor=[[-.1333441436290741,-.33055880665779114],[-.07150023430585861,-.27891695499420166],[-.13613316416740417,-.28534629940986633]]
    for name,grid in domains.items():
        points=[]
        for index,xy in enumerate(product(grid['x'],grid['y'])):
            origin=native.get(name,anchor[int(name.split('_')[1])-1] if name.startswith('debris') else None)
            offset=[(v-o)*100 for v,o in zip(xy,origin)]
            points.append({'id':f'{name}_coarse_{index:03d}','object':name,'offset_cm':offset,
                'world_xy_m':list(xy),'stages':['pick'] if name.startswith('debris') else ['pick','dump'],
                'fit_grid':True,'long_validate':True})
        report={'status':'planned_not_task_validated','units':'m','object':name,'grid':grid,
            'anchor_debris_xy_m':anchor,'points':points,
            'note':'Spatial debris partitions are geometric candidate constraints, not verified feasible regions'}
        (args.output/(name+'.json')).write_text(json.dumps(report,indent=2)+'\n')
        print(name,len(points))


if __name__=='__main__':main()
