import time
import unittest
import rclpy
from geometry_msgs.msg import PoseStamped
from std_msgs.msg import Bool
from r1_marker_camera.listener import MarkerListener

class ListenerTests(unittest.TestCase):
    def setUp(self):
        rclpy.init();self.node=MarkerListener()
        self.pose=PoseStamped();self.pose.header.frame_id='camera_color_optical_frame'
        self.pose.header.stamp=self.node.get_clock().now().to_msg()
        self.pose.pose.position.z=1.
    def tearDown(self): self.node.destroy_node();rclpy.try_shutdown()
    def test_consumer_accepts_only_visible_current_pose(self):
        self.node.on_pose(self.pose)
        self.assertIsNone(self.node.current_pose())
        self.node.on_visible(Bool(data=True))
        self.assertIs(self.node.current_pose(),self.pose)
        self.node.on_visible(Bool(data=False))
        self.assertIsNone(self.node.current_pose())
    def test_visibility_heartbeat_and_pose_expire(self):
        self.node.on_pose(self.pose);self.node.on_visible(Bool(data=True))
        self.node.visibility_received=time.monotonic()-1.
        self.assertIsNone(self.node.current_pose())
        self.node.on_visible(Bool(data=True));self.pose.header.stamp.sec-=1
        self.assertIsNone(self.node.current_pose())
    def test_invalid_values_are_not_consumed(self):
        self.pose.pose.position.x=float('nan')
        self.node.on_pose(self.pose);self.node.on_visible(Bool(data=True))
        self.assertIsNone(self.node.current_pose())

if __name__=='__main__': unittest.main()
