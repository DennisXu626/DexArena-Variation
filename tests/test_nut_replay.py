"""Check the request contract without requiring an active renderer."""
import unittest

from tools.variation.position_profiles.nut_bolt import seat_nut_replay


class HandoffReplay(unittest.TestCase):
    def setUp(self):
        self.point = dict(donor_index=66, axis_uv=[.5, .5], nut_xy_m=[-.04, -.735])
        self.record = dict(stage="SeatNut", profile="rectangular", native_reset_seed=717,
                           mode="fixed", request=self.point, coordinates=dict(self.point),
                           layout={"free_nut_yaw_deg": 30.03295})

    def test_omission_and_explicit_angle(self):
        for angle in (None, -30., 0., 30.):
            if angle is not None:
                self.point["nut_yaw_deg"] = angle
            seed, options = seat_nut_replay(self.record)
            self.assertEqual(seed, 717)
            replay = options["profile_layout"]["0"]
            self.assertEqual(replay, self.point)
            replay["nut_xy_m"][0] = 0
            self.assertEqual(self.point["nut_xy_m"][0], -.04)

    def test_partial_preserves_resolved_donor(self):
        self.record.update(mode="partial", request={"nut_xy_m": [-.04, -.735]})
        self.assertEqual(seat_nut_replay(self.record)[1]["profile_layout"]["0"], self.point)

    def test_wrong_scope(self):
        for field, value in (("stage", "Long"), ("native_reset_seed", None)):
            with self.assertRaises(ValueError):
                seat_nut_replay({**self.record, field: value})
