"""Initial separation screen for the closed cabinet and left Sharpa hand."""

from functools import lru_cache
from pathlib import Path

import numpy as np

MIN_START_CLEARANCE_MM = 60.0
MAX_PLACEMENT_DRAWS = 48


@lru_cache(maxsize=1)
def geometry():
    path = Path(__file__).with_name("open_cabinet_start_geometry.npz")
    with np.load(path, allow_pickle=False) as data:
        return data["frames"], data["corners"], data["boxes"]


def wrist_pose(arm_qpos):
    """Return the world position and rotation of link7 from the seven arm joints."""
    frames, _, _ = geometry()
    position = np.zeros(3)
    rotation = np.eye(3)
    for joint_angle, frame in zip(arm_qpos, frames, strict=True):
        position += rotation @ frame[:3, 3]
        joint_rotation = rotation @ frame[:3, :3]
        c, s = np.cos(joint_angle), np.sin(joint_angle)
        joint_rotation[:, :2] = joint_rotation[:, :2] @ np.array([[c, -s], [s, c]])
        rotation = joint_rotation
    return position, rotation


def clearance_mm(xy, yaw_deg, arm_qpos):
    """Return the minimum enclosing-box gap from wrist and hand to cabinet."""
    _, hand_corners, cabinet_boxes = geometry()
    position, rotation = wrist_pose(arm_qpos)
    yaw = np.deg2rad(yaw_deg)
    c, s = np.cos(yaw), np.sin(yaw)
    cabinet_axes = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    # Cabinet boxes use the tabletop as their vertical reference.
    corners_in_cabinet = hand_corners @ (rotation.T @ cabinet_axes)
    corners_in_cabinet += (position - np.r_[xy, 0.]) @ cabinet_axes
    hand_min = corners_in_cabinet.min(axis=1)
    hand_max = corners_in_cabinet.max(axis=1)
    axis_gap = np.maximum(
        0.0, np.maximum(
            hand_min[:, None] - cabinet_boxes[:, 1],
            cabinet_boxes[:, 0] - hand_max[:, None],
        ),
    )
    return float(1000.0 * np.linalg.norm(axis_gap, axis=-1).min())
