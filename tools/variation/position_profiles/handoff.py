"""Physical handoff between consecutive single-scene short tasks on the same physical backend."""
from copy import deepcopy

import numpy as np
import torch

from .geometry import UnavailableLayout


def transfer(source, target):
    if (not hasattr(target, "family_spec") or source.family_spec is not target.family_spec
            or source.profile != target.profile or source.overview or target.overview):
        raise ValueError("Both stages must belong to the same family and profile")
    spec = source.family_spec
    stages = [s for s in getattr(spec, "HANDOFF_STAGES", spec.STAGES) if s != "Long"]
    if source.profile_stage not in stages or target.profile_stage not in stages:
        raise ValueError("Short-task handoff requires two consecutive short stages")
    if not hasattr(spec, "transfer_channels") or stages.index(target.profile_stage) != stages.index(source.profile_stage) + 1:
        raise ValueError("These stages have no physical handoff")
    if source.num_envs != 1 or target.num_envs != 1 or source.device != target.device:
        raise ValueError("Physical transfer requires one scene per stage on the same physics device")
    if source.gpu_sim_enabled and not getattr(spec, "CUDA_HANDOFF", False):
        raise ValueError("This family supports physical transfer on CPU only")
    if int(target.elapsed_steps.item()) != 0 or 0 not in target.profile_records:
        raise ValueError("Reset the receiver before transferring a scene")
    if 0 not in source.profile_records:
        raise UnavailableLayout("Donor has no verified position record; use get_profile_checkpoint() for a resumable snapshot")
    if source._successful_step != int(source.elapsed_steps.item()):
        raise UnavailableLayout("The donor must reach native success through its task entry point")
    record = deepcopy(target.profile_records[0])
    before = deepcopy(target.get_state_dict())
    candidate = deepcopy(before)
    channels, notes = spec.transfer_channels(source, target, candidate)
    try:
        target.set_state_dict(candidate)
        checked = target.get_state_dict()
        errors = {}
        for section, key in channels:
            if key is None:
                after, wanted = checked[section], candidate[section]
            else:
                after, wanted = checked[section][key], candidate[section][key]
            error = float((after - wanted).abs().max().item())
            errors["/".join(x for x in (section,key) if x is not None)] = error
        if not all(np.isfinite(err) and err <= 2e-5 for err in errors.values()):
            raise ValueError(f"Physical transfer readback differs: {errors}")
        robot = target.agent.uid
        if not torch.equal(checked["articulations"][robot], before["articulations"][robot]):
            raise ValueError("Transfer moved the receiver's native robot start")
        receiver_check = getattr(spec, "check_received_scene", None)
        if receiver_check:
            receiver_check(target)
    except Exception:
        target.set_state_dict(before)
        target._restore_profile_record(0, record, {})
        raise
    result = dict(source=source.stage, target=target.stage, donor_step=int(source.elapsed_steps.item()),
                  channels_max_abs_error=errors, representation=notes,
                  poses_xyz_wxyz={k:a.pose.raw_pose[i].detach().cpu().tolist()
                                  for k,(a,i) in target.profile_objects(0).items() if a is not None})
    record["handoff"] = deepcopy(result)
    target._restore_profile_record(0, record, {})
    return result


def physical_objects(source, candidate):
    state = source.get_state_dict()
    channels = []
    for section in ("actors","articulations"):
        for name, tensor in state[section].items():
            if name == source.agent.uid:
                continue
            if name not in candidate[section] or tensor.shape != candidate[section][name].shape:
                raise ValueError(f"Receiver lacks the physical channel {section}/{name}")
            candidate[section][name] = tensor.clone()
            channels.append((section,name))
    return state, channels
