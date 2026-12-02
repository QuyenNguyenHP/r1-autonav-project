import time
import copy
import unittest
import cv2
import numpy as np
import rclpy
from rclpy.parameter import Parameter
from sensor_msgs.msg import CameraInfo
from r1_marker_camera.detector import MarkerDetector
from r1_marker_camera.geometry import rotation_quaternion

class Capture:
    def __init__(self): self.messages=[]
    def publish(self,msg): self.messages.append(msg)

class DetectorTests(unittest.TestCase):
    def setUp(self):
        rclpy.init();self.node=MarkerDetector()
        self.capture=Capture();self.node.pose_pub=self.capture
        self.distances=Capture();self.node.distance_pub=self.distances

    def tearDown(self):
        self.node.destroy_node();rclpy.try_shutdown()

    def frame(self,marker_id=0,offset_x=0):
        image=np.full((480,640,3),255,np.uint8)
        if marker_id is not None:
            d=self.node.dictionary
            marker=cv2.aruco.generateImageMarker(d,marker_id,72) if hasattr(cv2.aruco,'generateImageMarker') else cv2.aruco.drawMarker(d,marker_id,72)
            image[204:276,284+offset_x:356+offset_x]=cv2.cvtColor(marker,cv2.COLOR_GRAY2BGR)
        msg=self.node.cv.cv2_to_imgmsg(image,'bgr8')
        msg.header.frame_id='camera_color_optical_frame'
        msg.header.stamp=self.node.get_clock().now().to_msg()
        info=CameraInfo();info.header=copy.deepcopy(msg.header);info.width=640;info.height=480
        info.k=[600.,0.,320.,0.,600.,240.,0.,0.,1.];info.d=[0.]*5;info.distortion_model='plumb_bob'
        self.node.camera_info(info)
        return msg

    def test_pose_in_camera_without_tf_depth_or_robot(self):
        self.node.image(self.frame())
        self.assertTrue(self.node.visible)
        self.assertEqual(len(self.capture.messages),1)
        msg=self.capture.messages[-1]
        self.assertEqual(msg.header.frame_id,'camera_color_optical_frame')
        self.assertAlmostEqual(msg.pose.position.z,.3,delta=.015)
        self.assertAlmostEqual(msg.pose.position.x,0.,delta=.005)
        q=msg.pose.orientation
        self.assertAlmostEqual(q.x*q.x+q.y*q.y+q.z*q.z+q.w*q.w,1.,places=6)
        self.assertAlmostEqual(self.distances.messages[-1].data,.3,delta=.015)
        self.node.image(self.frame(offset_x=40))
        self.assertGreater(self.capture.messages[-1].pose.position.x,.01)
        self.node.image(self.frame(offset_x=-40))
        self.assertLess(self.capture.messages[-1].pose.position.x,-.01)

    def test_no_fake_pose_when_lost_wrong_id_or_stale(self):
        self.node.image(self.frame())
        self.node.image(self.frame(marker_id=None))
        self.assertFalse(self.node.visible);self.assertEqual(len(self.capture.messages),1)
        self.node.image(self.frame(marker_id=1))
        self.assertFalse(self.node.visible);self.assertEqual(len(self.capture.messages),1)
        old=self.frame();old.header.stamp.sec-=1
        self.node.image(old)
        self.assertFalse(self.node.visible);self.assertEqual(len(self.capture.messages),1)

    def test_stream_watchdog_and_no_duplicate_pose(self):
        msg=self.frame();self.node.image(msg);self.node.image(msg)
        self.assertEqual(len(self.capture.messages),1)
        self.node.image(self.frame())
        self.assertTrue(self.node.visible)
        count=len(self.capture.messages)
        self.node.last_valid=time.monotonic()-1.
        self.node.tick()
        self.assertFalse(self.node.visible);self.assertEqual(len(self.capture.messages),count)

    def test_requires_matching_calibration(self):
        msg=self.frame();self.node.info=None;self.node.image(msg)
        self.assertFalse(self.node.visible)
        msg=self.frame();self.node.info.header.frame_id='wrong_frame'
        self.node.image(msg);self.assertFalse(self.node.visible)
        msg=self.frame();self.node.info.k=[0.]*9
        self.node.image(msg);self.assertFalse(self.node.visible)
        self.assertEqual(len(self.capture.messages),0)

    def test_only_camera_inputs_and_no_motion_publishers(self):
        subscriptions={s.topic_name for s in self.node.subscriptions}
        self.assertEqual(subscriptions,{'/camera/color/image_raw','/camera/color/camera_info'})
        publishers={p.topic_name for p in self.node.publishers}
        self.assertFalse(any('cmd_vel' in name or 'lowcmd' in name for name in publishers))

class GeometryTests(unittest.TestCase):
    def test_identity_and_half_turn_quaternions(self):
        np.testing.assert_allclose(rotation_quaternion(np.eye(3)),[0,0,0,1],atol=1e-6)
        for matrix in (np.diag([1,-1,-1]),np.diag([-1,1,-1]),np.diag([-1,-1,1])):
            q=rotation_quaternion(matrix)
            self.assertTrue(np.isfinite(q).all());self.assertAlmostEqual(np.linalg.norm(q),1.)

if __name__=='__main__': unittest.main()
