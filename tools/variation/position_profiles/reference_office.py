"""Independent decoding of the public Office centre rectangle."""
from pathlib import Path
import json

import numpy as np

from .reference import point


def expected(stage, mode, values):
    if mode!="rectangular":
        raise ValueError("Unavailable Office profile")
    domains=json.loads(Path(__file__).with_name("office_rectangles.json").read_bytes())["rectangles_mm"]
    if not domains:
        raise ValueError("No released Office rectangles")
    result={}
    for role,rectangle in domains.items():
        bounds=np.asarray(rectangle,dtype=float).reshape(2,2)/1000
        x,y=point(values,role,bounds)
        result[role]=[x,y,values[role+"_yaw_deg"]+(180 if role=="mouse" else 0)]
    return result
