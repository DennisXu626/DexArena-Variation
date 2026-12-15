from unittest.mock import patch
import json, sys
from tools.variation.position_profiles import furniture as spec, verify_boundaries as checker
from contextlib import closing
import gymnasium as gym
request=dict(rack_uv=[.5,.5], rack_yaw_deg=0, rail_uv=[.5,.5], rail_yaw_deg=0)
native=spec.layout
def shifted(*args):
    layout=native(*args)
    layout["rack"][0]+=.010
    return layout
with closing(gym.make(checker.register("furniture","rectangular","LayFlatPanel"), **checker.KW)) as env:
    b=env.unwrapped
    def trial():
        _,info=env.reset(seed=17,options={"profile_layout":{"0":request}})
        result=checker.readback(b,"furniture",spec,info["profile_layout"]["0"],checker.nominal_geometry(b,spec,"furniture"),checker.TABLE)
        return dict(x_measured=b.rack.pose.p[0,0].item(),reported_max_error_m=result[1],would_pass=result[1]<checker.XY_TOL_M)
    control=trial()
    with patch.object(spec,"layout",shifted):
        fault=trial()
    print(json.dumps(dict(request=request,control=control,shift_10mm=fault)))
