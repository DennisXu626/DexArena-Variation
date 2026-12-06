"""Bind a position record and its sampling stream to one row of a native state snapshot."""
from copy import deepcopy
from hashlib import sha256
import json
from numbers import Integral

import numpy as np
import torch


def portable_request(value):
    """Store the accepted NumPy and sequence input forms as plain replay data."""
    if isinstance(value, dict):
        return {key: portable_request(child) for key, child in value.items()}
    if isinstance(value, (np.ndarray, np.generic)):
        return value.tolist()
    if isinstance(value, (tuple, list)):
        return [portable_request(child) for child in value]
    return value


def selected_rows(selection, count):
    if selection is None:
        return list(range(count))
    if hasattr(selection, "tolist"):
        selection = selection.tolist()
    if not isinstance(selection, (list, tuple, range)) or not len(selection):
        raise ValueError("env_idx must be a nonempty sequence of row indices")
    if any(isinstance(i, bool) or not isinstance(i, Integral) or not 0 <= i < count for i in selection):
        raise ValueError("Invalid profile environment selection")
    if len(set(selection)) != len(selection):
        raise ValueError("Duplicate profile environment index")
    return list(map(int, selection))


def take_rows(value, order, count, field):
    """Select along the batch axis without modifying caller-owned tensors or mappings."""
    if isinstance(value, dict):
        return {key: take_rows(child, order, count, field + "/" + key) for key, child in value.items()}
    if not isinstance(value, (torch.Tensor, np.ndarray)):
        value = np.asarray(value)
    if value.ndim == 0 or value.shape[0] != count:
        raise ValueError(f"{field} needs {count} batch rows, got shape {tuple(value.shape)}")
    return value if order is None else value[order]


def identity(env):
    return dict(version=1, family=env.family_spec.__name__.rsplit(".", 1)[-1],
                profile=env.profile, stage="overview" if env.overview else env.stage)


def row_digest(header, record, stream, state, slot):
    def encoded(value):
        return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode() + b"\0"

    digest = sha256(encoded([header, record, stream]))

    def visit(path, value):
        if isinstance(value, dict):
            for name in sorted(value):
                visit([*path, name], value[name])
        else:
            data = value[slot]
            if torch.is_tensor(data):
                data = data.detach().cpu().numpy()
            data = np.asarray(data)
            digest.update(encoded([path, data.dtype.str, data.shape]))
            digest.update(data.tobytes(order="C"))

    visit([], state)
    return digest.hexdigest()


def capture(env, env_idx):
    selected = selected_rows(env_idx, env.num_envs)
    if any(i not in env.profile_records for i in selected):
        raise ValueError("A verified position record is required to save a profile checkpoint")
    state = take_rows(env.get_state_dict(), selected, env.num_envs, "env_states")
    header = identity(env)
    rows = []
    for slot, i in enumerate(selected):
        record = deepcopy(env.profile_records[i])
        stream = list(env._profile_streams[i])
        rows.append(dict(record=record, stream=stream, sha256=row_digest(header, record, stream, state, slot)))
    return dict(env_states=state, profile_checkpoint=dict(**header, rows=rows))


def verify(env, metadata, state, destinations):
    header = identity(env)
    if not isinstance(metadata, dict) or any(metadata.get(k) != v for k, v in header.items()):
        raise ValueError("Profile checkpoint family, stage, profile or version differs")
    rows = metadata.get("rows")
    if not isinstance(state, dict) or not isinstance(rows, list) or len(rows) != len(destinations):
        raise ValueError("Profile checkpoint needs a structured state and one record per requested row")
    records, streams = {}, {}
    for slot, dest in enumerate(destinations):
        row = rows[slot]
        if not isinstance(row, dict):
            raise ValueError("Invalid profile checkpoint row")
        record, stream = row.get("record"), row.get("stream")
        if (not isinstance(record, dict) or record.get("profile") != env.profile or record.get("stage") != header["stage"]
                or not isinstance(stream, (list, tuple)) or len(stream) != 2
                or any(type(n) is not int or n < 0 for n in stream) or stream[0] >= 2**32):
            raise ValueError(f"Invalid profile checkpoint position record or stream for env {dest}")
        if row.get("sha256") != row_digest(header, record, stream, state, slot):
            raise ValueError(f"Profile checkpoint state, position record or stream differs for env {dest}")
        records[dest], streams[dest] = deepcopy(record), tuple(stream)
    return records, streams
