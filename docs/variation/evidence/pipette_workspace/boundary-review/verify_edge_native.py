"""Offline check of the downloaded fine-boundary evidence. Run with the path to the ZIP."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile
import numpy as np

def sha(data):
    return hashlib.sha256(data).hexdigest()

def check(bundle):
    with ZipFile(bundle) as z:
        assert z.testzip() is None
        manifest=json.loads(z.read('manifest.json'))
        groups=manifest['groups']
        rows=manifest['rows']
        proved=set()
        for row in rows:
            name=row['case']
            get=lambda n:z.read(name+'/'+n)
            plan=json.loads(get('plan.json'))
            receipt=json.loads(get('receipt.json'))
            assert sha(get('actions.npy'))==row['source']==plan['sha256']==receipt['controls_sha256']
            numeric=get('physical.npz')
            end=get('true-right-end.npz')
            assert sha(numeric)==row['raw']==receipt['raw_sha256']
            assert sha(end)==row['right']==receipt['actual_right_end_sha256']
            slot=row['slot']
            assert row['seed']==receipt['slot_order'][slot] and plan['layout']==receipt['layout']
            sw=plan['switch_before_zero_index']
            r=receipt['rows'][slot]
            assert r['left_allowed_from_held_right'] and max(receipt['common_state_and_flags_max_delta_at_handoff'].values())<=2e-5
            with np.load(BytesIO(numeric)) as raw,np.load(BytesIO(end)) as state:
                d=int(np.flatnonzero(raw['stage'][sw:,slot]>=3)[0])+sw+1
                dose=int(np.flatnonzero(raw['second_press'][sw:,slot])[0])+sw+1
                a=int(np.flatnonzero(raw['stage'][:sw,slot]>=1)[0])+1
                assert (a,dose,d)==(row['asp'],row['dose'],row['disp']) and a<=sw<=800 and d-sw<=1100 and d<=1600
                assert raw['success'][d-1,slot] and raw['tip_in_tube'][dose-1,slot] and raw['plunger'][dose-1,slot]>=.0075
                assert np.array_equal(state['flags'][slot],[1,1,0,0,1,1]) and row['right_final_seated']
            if row['sdk']:
                sdk=get('sdk.json')
                assert sha(sdk)==row['sdk'] and json.loads(sdk)['finished']
            proved.add(name)
        assert len(groups)==168 and len(proved)==len(rows)
        for g in groups:
            assert len(set(g['original']))==g['N'] and g['N']//2+1==g['T'] and g['S']+g['U']+g['F']==g['N']
            decision='probe_5mm' if g['F']>=g['T'] else 'retain' if g['F']+g['U']<g['T'] else 'needs_evidence'
            assert g['decision']==decision
            if g['stage']=='dispense':
                voters=g['sufficient_native_from_this_package']
                assert set(voters)<=proved and set(voters)<=set(g['original'])
                assert len(set(voters))>=min(g['S'],g['N']-g['T']+1)
        return dict(groups=len(groups),native_positions=len(proved),decisions=manifest['counts'])

if __name__=='__main__':
    print(json.dumps(check(Path(sys.argv[1])),ensure_ascii=False))
