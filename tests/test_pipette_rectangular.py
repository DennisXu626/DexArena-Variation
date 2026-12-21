import numpy as np
import unittest

from tasks.pipette_transfer.rectangular_layout import hole_offset, parked_gun, sample_parked_gun


class PipetteRectangularTest(unittest.TestCase):
    def test_random_parked_gun_stays_supported(self):
        rng=np.random.default_rng(717)
        poses=[]
        for _ in range(100):
            offset,tilt=sample_parked_gun(rng,.239)
            poses.append(parked_gun([0.,0.],90.,offset,tilt,.239)[0])
        self.assertGreater(np.ptp(np.array(poses)[:,0]),.001)

    def test_rotating_nine_rack_targets(self):
        for angle in (-30,-15,0,15,30):
            offsets = np.array([hole_offset(i,angle) for i in range(9)]).reshape(3,3,2)
            np.testing.assert_array_equal(offsets[1,1], [0,0])
            np.testing.assert_allclose(np.linalg.norm(np.diff(offsets,axis=1),axis=2),.035)
            np.testing.assert_allclose(np.linalg.norm(np.diff(offsets,axis=0),axis=2),.035)
            expected=.035*np.array([np.cos(np.deg2rad(angle)),np.sin(np.deg2rad(angle))])
            np.testing.assert_allclose(offsets[1,2],expected)
        for invalid in (-1,9,True,4.0):
            with self.assertRaisesRegex(ValueError,"tube_hole"):
                hole_offset(invalid,0)


    def test_parked_tool_uses_both_guide_faces_and_world_heading(self):
        point,q=parked_gun([1.,2.],90,[.002,0.],[0.,0.],.239)
        np.testing.assert_allclose(point,[1.,2.002,.239])
        np.testing.assert_array_equal(q,[1.,0.,0.,0.])
        with self.assertRaisesRegex(ValueError,"guide"):
            parked_gun([1.,2.],90,[.005,0.],[0.,0.],.239)
        with self.assertRaisesRegex(ValueError,"guide"):
            parked_gun([1.,2.],90,[0.,0.],[5.,0.],.239)
        with self.assertRaisesRegex(ValueError,"support"):
            parked_gun([1.,2.],90,[.045,0.],[0.,0.],.239)
