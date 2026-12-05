"""Export explicit metre coordinates without overstating joint validation."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser();p.add_argument('--regions',type=Path,required=True)
    p.add_argument('--single-summary',type=Path,required=True);p.add_argument('--joint-summary',type=Path)
    p.add_argument('--floor-audit',type=Path,action='append',default=[])
    p.add_argument('--support-long-report',type=Path,action='append',default=[])
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    candidate=json.loads(a.regions.read_text());single=json.loads(a.single_summary.read_text())
    if single['status']!='verified':raise ValueError('single-object evidence not verified')
    joint=json.loads(a.joint_summary.read_text()) if a.joint_summary else None
    joint_ok=bool(joint and joint.get('status')=='verified')
    result={'schema_version':1,'version':'table_cleaning_xy_v1','units':'m',
        'status':'finite_simulation_verified_pending_teleoperation' if joint_ok else 'single_object_verified_joint_pending',
        'scope':{'base_commit':'00cc8e0469207afa03e49981fa65aa5cb2d144fe','sim_backend':'physx_cpu',
            'num_envs':1,'robot_uids':'panda_sharpa_hand_right_angled_mobile_base','robot_init_qpos_noise':0,
            'initial_yaw_offset_rad':0,'height':'native task heights','random_sampling_policy':'not supplied',
            'independent_continuous_sampling_guarantee':False},'objects':{},
        'reference_layout':{'pan_xy':[-.12,-.52],'bin_xy':[-.12,.04],
            'debris_xy':[[-.1333441436290741,-.33055880665779114],[-.07150023430585861,-.27891695499420166],[-.13613316416740417,-.28534629940986633]]},
        'limits':['Single-object tests hold other objects at the reference layout',
            'Native loaded debris in Dump follow the pan; loose debris domains do not apply to that loaded state',
            'Finite joint tests do not prove the continuous Cartesian product or real-robot operability',
            'No global maximum feasibility or cross-seed robustness claim'],
        'evidence':{'single_object':single,'joint':joint,'candidate_sha256':digest(a.regions),
                    'single_summary_sha256':digest(a.single_summary)}}
    for name,row in candidate['objects'].items():
        rect=row['rectangle']
        result['objects'][name]={'frame':'world','applies_to':['pick','long'] if name.startswith('debris') else ['pick','dump','long'],
            'polygon':{'vertices':(np.array(row['polygon'])/100).tolist(),'edge_count':len(row['polygon']),
                'shape_kind':row['shape_kind'],'area_m2':row['area_cm2']/10000},
            'rectangle':{'vertices':(np.array(rect['vertices'])/100).tolist(),
                'x':(np.array(rect['x'])/100).tolist(),'y':(np.array(rect['y'])/100).tolist(),
                'area_m2':rect['area']/10000,'inward_margin_m':rect['inward_margin']/100}}
    from summarize_table_xy import physically_passed
    continuous_ids=set()
    for path in a.support_long_report:
        data=json.loads(path.read_text())
        if data.get('status')!='completed':raise ValueError('support Long report incomplete')
        continuous_ids.update(v['id'] for v in data['points'] if physically_passed(v,'long') and v.get('handoff_adaptation',{}).get('max_pose_error_m',0)<=.005)
    result['supplementary_floor_xy_audits']=[]
    for path in a.floor_audit:
        audit=json.loads(path.read_text())
        result['supplementary_floor_xy_audits'].append({key:audit[key] for key in ('scope','expected','audited','all_over_floor_xy')})
        result['supplementary_floor_xy_audits'][-1].update(sha256=digest(path),flagged_ids=[v['id'] for v in audit['points'] if not v['all_centres_over_floor_xy']])
        flags=result['supplementary_floor_xy_audits'][-1]['flagged_ids']
        result['supplementary_floor_xy_audits'][-1]['flagged_with_successful_continuous_long']=len(set(flags)&continuous_ids)
    result['limits'].append('Native Pick volume success does not certify actual support contacts; supplementary floor XY checks are proxies only')
    a.output.write_text(json.dumps(result,indent=2)+'\n');print(result['status'])

if __name__=='__main__':main()
