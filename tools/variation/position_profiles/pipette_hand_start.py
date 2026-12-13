"""Check the actual robot finger positions used by the three native Pipette tasks."""
from hashlib import sha256
import json
from pathlib import Path

HAND_REFERENCE = Path(__file__).resolve().parents[3] / (
    "docs/variation/position_profiles/pipette/screen/global-coarse/initial-cpu.json"
)


def hand_reference(stage):
    row=json.loads(HAND_REFERENCE.read_bytes())["results"][stage+"/default/1"][0]
    return {n:row["qpos"][i] for i,n in enumerate(row["joint_names"]) if i not in row["arm_indices"]}


def fixed_hand_identity():
    row=json.loads(HAND_REFERENCE.read_bytes())["results"]["AspirateLiquid/default/1"][0]
    return dict(method="native reset with measured CPU finger joints",arm_noise_rad=row["native_noise"],
                reference_sha256=sha256(HAND_REFERENCE.read_bytes()).hexdigest())


def verify_hand(base, stage, row=0):
    """Verify the measured fixed finger positions and native controller targets at this reset."""
    reference=hand_reference(stage)
    joints=[j.name for j in base.agent.robot.active_joints]
    observed=base.agent.robot.qpos[row].detach().cpu().tolist()
    physical={name:observed[joints.index(name)] for name in reference}
    targets={}
    for name,child in base.agent.controller.controllers.items():
        if "hand" not in name:
            continue
        indices=child.active_joint_indices.detach().cpu().tolist()
        actual=child._target_qpos[row].detach().cpu().tolist()
        targets.update({joints[j]:v for j,v in zip(indices,actual)})
    if physical!=reference or targets!=reference:
        raise ValueError("Native finger positions or hand targets differ from the frozen reference")
    return dict(**fixed_hand_identity(),finger_qpos_rad=physical,hand_target_qpos_rad=targets)
