import math
import unittest
from r1_autonav.core import velocity, fresh, ramp

class CoreTests(unittest.TestCase):
    def test_controller(self):
        self.assertEqual(velocity(1.5,0),(0,0))
        self.assertEqual(velocity(.5,0),(0,0))
        self.assertEqual(velocity(10,0),(.15,0))
        self.assertGreater(velocity(2,.3)[1],0)
        self.assertLess(velocity(2,-.3)[1],0)
        self.assertEqual(velocity(1,2)[0],0)
        for x in (float('nan'),float('inf'),-1): self.assertEqual(velocity(x,0),(0,0))
    def test_watchdog(self):
        self.assertTrue(fresh(10,9.9,.2))
        for stamp in (9,11,float('nan')): self.assertFalse(fresh(10,stamp,.2))
    def test_ramp(self):
        self.assertAlmostEqual(ramp(0,.15,.2,.05),.01)
        self.assertAlmostEqual(ramp(.1,0,.2,.05),.09)

if __name__ == '__main__': unittest.main()
