"""Finite pairwise corner coverage and polygon extremes, not a sampler."""
import argparse,json
from pathlib import Path
import numpy as np

def multiply(a,b):
    value=0
    while b:
        if b&1:value^=a
        b>>=1;a<<=1
        if a&4:a^=7
    return value

def main():
    p=argparse.ArgumentParser();p.add_argument('--regions',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    data=json.loads(args.regions.read_text());names=('pan','bin','debris_1','debris_2','debris_3');points=[];levels=[]
    def add(label,coordinates):
        layout={'pan_xy':(np.array(coordinates[0])/100).tolist(),'bin_xy':(np.array(coordinates[1])/100).tolist(),
                'debris_xy':(np.array(coordinates[2:])/100).tolist()}
        points.append({'id':f'joint_{label}_{len(points):03d}','object':'layout','offset_cm':[0,0],
            'layout':layout,'stages':['pick','dump'],'long_validate':True})
    for a in range(4):
        for b in range(4):
            values=[a,b,a^b,a^multiply(2,b),a^multiply(3,b)];levels.append(values)
            add('rectangle',[data['objects'][name]['rectangle']['vertices'][v] for name,v in zip(names,values)])
    for i in range(5):
        for j in range(i):assert len({(r[i],r[j]) for r in levels})==16
    add('centres',[np.mean(data['objects'][name]['rectangle']['vertices'],axis=0) for name in names])
    for k in range(max(len(data['objects'][name]['polygon']) for name in names)):
        add('polygon',[data['objects'][name]['polygon'][(k+i)%len(data['objects'][name]['polygon'])] for i,name in enumerate(names)])
    result={'status':'planned_not_task_validated','units':'m','points':points,
        'coverage':'16 layouts cover all 16 rectangle-corner combinations of every pair of objects; plus centres and polygon extremes',
        'limit':'does not exhaust all 4^5 corner combinations or the continuous Cartesian product'}
    args.output.write_text(json.dumps(result,indent=2)+'\n');print(len(points),'joint layouts planned')

if __name__=='__main__':main()
