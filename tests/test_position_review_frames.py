"""Lossless comparison of selected and held camera rows."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from tools.variation.position_profiles.verify import save_pair


class FrameChecks(unittest.TestCase):
    def test_lossless_channel_and_pixel(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = np.zeros((2, 4, 3), dtype=np.uint8)
            b = a.copy()
            b[1, 0, 2] = 1
            row = save_pair(root, {("view", 0): a, ("view", 1): a},
                            {("view", 0): a, ("view", 1): b})
            self.assertEqual(row["view/env0"]["pixels"], 0)
            self.assertEqual(row["view/env1"]["pixels"], 1)
            self.assertEqual(row["view/env1"]["max_abs"], 1)
            self.assertEqual(len(list(root.glob("*.png"))), 2)
            with self.assertRaises(RuntimeError):
                save_pair(root, {("view", 1): a}, {})
