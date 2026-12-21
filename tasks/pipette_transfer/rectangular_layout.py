"""Rigid transforms and native support checks for the pipette station layout (metres)."""
from numbers import Integral
import math

import numpy as np


HOLE_PITCH_M = 0.035
CENTER_HOLE = 4
RACK_YAW_DEG = (-30.0, 30.0)


def sample_parked_gun(rng, root_height):
    """Sample positions at the two guide faces, then validate the entire supported shaft."""
    def disc(radius):
        angle=rng.uniform(-np.pi,np.pi)
        return radius*np.sqrt(rng.random())*np.array([np.cos(angle),np.sin(angle)])
    tip_z=root_height-.220
    for _ in range(128):
        lower=disc(.016-.0035)
        upper=disc(.016-.012)
        slope=(upper-lower)/(.171-.079)
        offset=lower-(.079-tip_z)*slope
        tilt=np.rad2deg(np.arctan(slope))
        try:
            parked_gun([0.,0.],0.,offset,tilt,root_height)
        except ValueError:
            continue
        return offset.tolist(),tilt.tolist()
    raise RuntimeError("Could not sample a shaft that passes both native guides")


def hole_offset(hole, rack_yaw_deg):
    """Holes 0..8 are row-major in rack-local XY, increasing X across each row."""
    if isinstance(hole, (bool, np.bool_)) or not isinstance(hole, Integral) or not 0 <= hole < 9:
        raise ValueError("tube_hole must be an integer from 0 to 8 (centre 4)")
    angle = math.radians(rack_yaw_deg)
    co, si = math.cos(angle), math.sin(angle)
    x, y = (hole % 3 - 1) * HOLE_PITCH_M, (hole // 3 - 1) * HOLE_PITCH_M
    return np.array([co * x - si * y, si * x + co * y])


def parked_gun(stand_xy, heading_deg, local_xy, tilt_deg, root_height):
    """Place the gun around its tip. Keep native tip clearance at the neutral start."""
    shift = np.asarray(local_xy, dtype=float)
    tilt = np.asarray(tilt_deg, dtype=float)
    if any(v.shape != (2,) or not np.isfinite(v).all() for v in (shift, tilt)):
        raise ValueError("gun offset and tilt each require two finite coordinates")
    if np.max(np.abs(tilt)) >= 45:
        raise ValueError("Parked gun cannot pass both stand guides at this tilt")
    slope = np.tan(np.deg2rad(tilt))
    normalizer = math.sqrt(1 + float(slope @ slope))
    tip_height = root_height - 0.220
    if np.linalg.norm(shift) + 0.0035 * normalizer > 0.045:
        raise ValueError("Parked gun tip exceeds its circular support")
    # The lower slab sees the 3.5 mm tip; the upper slab sees up to the 12 mm barrel.
    # Check both faces of each slab including the projected oblique cross section.
    for center_z, radius in ((0.085, 0.0035), (0.165, 0.012)):
        for face in (center_z - 0.006, center_z + 0.006):
            axis_xy = shift + (face - tip_height) * slope
            if np.linalg.norm(axis_xy) + radius * normalizer > 0.016 + 1e-12:
                raise ValueError("Parked gun intersects a stand guide at the requested offset and tilt")
    co, si = math.cos(math.radians(heading_deg)), math.sin(math.radians(heading_deg))
    rotate_xy = np.array([[co, -si], [si, co]])
    axis = np.r_[rotate_xy @ slope, 1.0] / normalizer
    quat = np.array([1.0 + axis[2], -axis[1], axis[0], 0.0])
    quat /= np.linalg.norm(quat)
    tip = np.r_[np.asarray(stand_xy) + rotate_xy @ shift, tip_height]
    return (tip + 0.220 * axis).tolist(), quat.tolist()
