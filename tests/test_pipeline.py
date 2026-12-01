import time
import unittest
from types import SimpleNamespace
import rclpy
from rclpy.executors import SingleThreadedExecutor
from geometry_msgs.msg import PoseStamped
from std_msgs.msg import Float32
from r1_autonav.control import Control
from r1_autonav.bridge import Bridge
from r1_autonav.perception import Perception

class PipelineTest(unittest.TestCase):
    def test_stop_and_rearm(self):
        rclpy.init()
        c,b,p = Control(),Bridge(),Perception()
        ex = SingleThreadedExecutor()
        for n in (c,b,p): ex.add_node(n)
        try:
            pose = PoseStamped()
            pose.header.frame_id = 'base_link'
            pose.pose.position.x = 2.
            def feed():
                pose.header.stamp = c.get_clock().now().to_msg()
                c.on_pose(pose)
                c.on_depth(Float32(data=2.))
            def spin(seconds, feeding=False):
                end=time.monotonic()+seconds
                while time.monotonic()<end:
                    if feeding: feed()
                    ex.spin_once(timeout_sec=.01)
            spin(.15,True)
            req=SimpleNamespace(data=True)
            self.assertTrue(b.arm(req,SimpleNamespace()).success)
            self.assertTrue(c.enable(req,SimpleNamespace()).success)
            spin(.25,True)
            self.assertGreater(c.last[0],0)
            self.assertTrue(b.armed)
            spin(.55)
            self.assertFalse(c.enabled)
            self.assertEqual(c.last,(0.,0.))
            spin(.15,True)
            self.assertFalse(c.enabled)
            self.assertFalse(b.failed)
            ex.remove_node(c)
            spin(.4)
            self.assertFalse(b.armed)
        finally:
            ex.shutdown()
            for n in (c,b,p): n.destroy_node()
            rclpy.shutdown()

if __name__=='__main__': unittest.main()
