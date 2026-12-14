"""Build the three-family presentation from frozen operator-confirmed sources."""
import csv
import io
import json
from pathlib import Path
import hashlib

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
SOURCES=HERE/'sources'
LOCK=json.loads((SOURCES/'lock.json').read_text())
for item in LOCK:
    assert hashlib.sha256((SOURCES/item['snapshot']).read_bytes()).hexdigest()==item['sha256']
def snapshot(name):
    return (SOURCES/name).read_bytes()
def rect(x0,x1,y0,y1):
    return [[x0,y0],[x1,y0],[x1,y1],[x0,y1]]
def region(label,bounds,color,frame='world'):
    return dict(label=label,polygon=rect(*bounds),color=color,frame=frame)
def preset(key,label,layout):
    return dict(id=key,label=label,layout=layout)

package=json.loads(snapshot('package_regions.json'))
juice=json.loads(snapshot('juice_ranges.json'))
table_doc=snapshot('table_ranges.md').decode()
assert '−38.5' in table_doc and '−3.75' in table_doc
families={
 'package':dict(title='拆包与放盘',english='Package Opening',env='PackageOpeningLong-Sharpa-v1',
   module='tasks.package_opening.package_opening_long',steps=['双手开盒','取出苹果','稳定放盘'],
   source=dict(pr=58,sha=LOCK[0]['commit']),
   regions=dict(box=region('纸箱',[-27,-7,-32,-11],'#db9554'),plate=region('餐盘',[-29,-5,23,39],'#689fee'),apple=region('苹果 · 盒内局部',[-3.5,4.5,-4.5,4.5],'#dc7c90','box')),
   base=dict(box=[-17.5,-14],plate=[-17.5,32],apple=[0,0]),presets=[]),
 'table':dict(title='桌面清理',english='Table Cleaning',env='TableCleaningLong-Sharpa-v1',
   module='tasks.table_cleaning.table_cleaning_long',steps=['拾取三块碎屑','放入簸箕','搬运并倒入桶'],
   source=dict(pr=59,sha=LOCK[2]['commit']),
   regions=dict(pan=region('簸箕 · Pick',[-30,-1.5,-70,-47],'#db9554'),bin=region('垃圾桶',[-27.5,5,-3.75,13.75],'#689fee'),debris=region('碎屑共享区',[-38.5,2.5,-38,-12],'#79b9a3')),
   extra_regions=dict(pan_dump=region('簸箕 · Dump',[-42.5,-1.5,-70,-47],'#b8a2dc')),
   base=dict(pan=[-12,-52],bin=[-12,4],debris_1=[-13.334414,-33.055881],debris_2=[-7.150023,-27.891695],debris_3=[-13.613316,-28.534630]),presets=[]),
 'juice':dict(title='果汁制作',english='Juice Preparation',env='JuicePreparationLong-Sharpa-v1',
   module='tasks.juice_preparation.juice_preparation_long',steps=['开冰箱取苹果','苹果入搅拌机','关门与盖盖','按下按钮'],
   source=dict(pr=60,sha='c82b2ada03acb3556dfaed5fd1328e1c95fe1e3f'),
   regions=dict(fridge=region('冰箱',[-4,28.5,12,38],'#b8a2dc'),blender=region('搅拌机',[-32,2,-32,-16],'#79b9a3'),lid=region('独立盖子',[-35,-7,-85.7,-53],'#db9554'),apple=region('苹果 · 冰箱局部',[-12,-1,-3.5,3.5],'#dc7c90','fridge')),
   base=dict(fridge=[7,18],blender=[-16,-22],lid=[-22,-62],apple=[-10,-3.5]),presets=[])
}
for fam,f in families.items():
    f['presets'].append(preset('reference','01 · 参考布局',f['base'].copy()))
    center=f['base'].copy()
    for k,r in f['regions'].items():
        if k!='debris':center[k]=[(r['polygon'][0][i]+r['polygon'][2][i])/2 for i in (0,1)]
    f['presets'].append(preset('center','02 · 各物体区域中心',center))
    if fam=='table':
        f['presets'].append(preset('long_boundary','03 · 已完成的 Long 边界布局',dict(pan=[-1.5,-70],bin=[5,13.75],debris_1=[-38.5,-36],debris_2=[-38.5,-24],debris_3=[-38.5,-12])))
    for k,r in f['regions'].items():
        for i,xy in enumerate(r['polygon'],1):
            layout=f['base'].copy()
            if k=='debris':
                # Fixed three-piece arrangement, all in the shared area, >=3.5 cm apart.
                x,y=xy; step=4 if y==-38 else -4
                layout.update({f'debris_{j+1}':[x,y+j*step] for j in range(3)})
            else:layout[k]=xy
            f['presets'].append(preset(f'{k}_c{i}',f'{r["label"]} · C{i}',layout))
    if fam=='package':
        history=list(csv.DictReader(io.StringIO(snapshot('package_history.csv').decode())))
        for row in history:
            if row['stage']=='long' and row['outcome']=='operator_strict_pass':
                layout=dict(box=[float(row['box_x_m'])*100,float(row['box_y_m'])*100],plate=[float(row['plate_x_m'])*100,float(row['plate_y_m'])*100],apple=[float(row['apple_local_x_m'])*100,float(row['apple_local_y_m'])*100])
                entry=preset('vr_'+row['plot_id'],'VR Long · '+row['plot_id'],layout)
                entry['yaw_deg']=dict(box=float(row['box_yaw_deg']),plate=float(row['plate_yaw_deg']),apple=float(row['box_yaw_deg'])+float(row['apple_relative_yaw_deg']))
                f['presets'].append(entry)
    if fam=='juice':
        assert juice['fridge_world_corners']==f['regions']['fridge']['polygon']
        assert juice['lid_world_corners']==f['regions']['lid']['polygon']
for name,f in families.items():
    if name=='package':
        for key,r in f['regions'].items():
            native=package['objects']['apple_local' if key=='apple' else key]['rectangle']['vertices']
            assert all(abs(a-b*100)<1e-8 for p,q in zip(r['polygon'],native) for a,b in zip(p,q))
    if name=='juice':
        for key,r in f['regions'].items():
            field='apple_fridge_local_corners' if key=='apple' else key+'_world_corners'
            assert r['polygon']==juice[field]
    for p in f['presets']:
        if name=='table':
            import math
            pts=[p['layout'][f'debris_{i}'] for i in (1,2,3)]
            assert all(math.dist(a,b)>=3.5 for i,a in enumerate(pts) for b in pts[i+1:])
(HERE/'ranges.json').write_text(json.dumps(dict(unit='cm',families=families),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print({k:len(v['presets']) for k,v in families.items()})
