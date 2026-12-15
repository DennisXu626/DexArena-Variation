"""Check the Pipette review bundle, measured chain and camera asset identities."""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np


def verify(path):
    with ZipFile(path) as pack:
        assert pack.testzip() is None
        contents = json.loads(pack.read('checksums.json'))
        assert set(pack.namelist()) == set(contents) | {'checksums.json'}
        for name, digest in contents.items():
            assert sha256(pack.read(name)).hexdigest() == digest, name

        replay = json.loads(pack.read('camera/replay.json'))
        raw = 'movement/physical.npz'
        control = 'movement/actions.npy'
        receipt = json.loads(pack.read('movement/receipt.json'))
        layout = json.loads(pack.read('movement/plan.json'))
        frames = json.loads(pack.read('camera/frames.json'))
        assert contents[raw] == replay['raw_sha256'] == receipt['raw_sha256']
        assert contents[control] == replay['frozen_control_sha256'] == layout['sha256'] == receipt['controls_sha256']
        assert contents['movement/receipt.json'] == replay['receipt_sha256']
        assert contents['camera/frames.json'] == replay['camera_index_sha256']
        assert contents[replay['movie']] == replay['sha256']
        assert layout['layout'] == replay['layout'] == receipt['layout'] == frames['layout']
        assert contents['movement/true-right-end.npz'] == receipt['actual_right_end_sha256']
        slot, limit = frames['slot'], replay['split_before_left_step']
        assert replay['seed'] == frames['seed'] == receipt['slot_order'][slot] == 1917
        assert receipt['rows'][slot]['left_allowed_from_held_right']
        with np.load(BytesIO(pack.read(raw)), allow_pickle=False) as state:
            observed = [int(np.flatnonzero(test)[0]) + 1 for test in
                        (state['tip_in_cup'][:, slot], state['first_press'][:, slot], state['stage'][:, slot] >= 1,
                         state['tip_in_tube'][:, slot], state['second_press'][:, slot], state['stage'][:, slot] >= 3)]
            assert observed == [150, 168, 312, 658, 667, 1239]
            assert len(state['stage']) == replay['recorded_steps'] == 1307 and limit == 352
            assert replay['frame_count'] == len(state['stage']) + 2 and replay['frame_rate'] == 20
        for name, frame in frames['frames'].items():
            check = replay['keyframe_checks'][name]
            assert not check['changed_rgb_pixels'] and not any(check['changed_object_mask_pixels'].values())
            assert contents['camera/' + frame['rgb']] == check['original_rgb_sha256']
            assert contents['camera/' + frame['calibration_and_mask']] == frame['raw_sha256']
        for frame in replay['event_images'].values():
            assert contents['camera/' + frame['rgb']] == frame['sha256']
        projection = json.loads(pack.read('range-source.json'))
        assert contents['range.jpg'] == projection['sha256']
        assert contents['range/nominal.png'] == projection['source_photo_sha256']
        assert contents['range/nominal.npz'] == projection['camera_and_mask_sha256']
        assert contents['range/native-geometry.json'] == projection['native_geometry_sha256']
        return dict(files=len(contents), seed=replay['seed'], video_frames=replay['frame_count'],
                    fps=replay['frame_rate'], checked_prior_frames=len(replay['keyframe_checks']), measured_events=observed)


if __name__ == '__main__':
    print(json.dumps(verify(Path(sys.argv[1])), ensure_ascii=False))
