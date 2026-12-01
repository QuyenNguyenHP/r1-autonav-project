import unittest
import cv2
import numpy as np
import rclpy
from rclpy.time import Time
from sensor_msgs.msg import CameraInfo
from geometry_msgs.msg import TransformStamped
from r1_autonav.perception import Perception

class Capture:
    def __init__(self): self.messages=[]
    def publish(self,msg): self.messages.append(msg)

class PerceptionTest(unittest.TestCase):
    def test_synthetic_marker_and_depth_rejection(self):
        rclpy.init()
        n=Perception()
        try:
            capture=Capture()
            n.pose_pub=capture
            image=np.full((480,640,3),255,np.uint8)
            marker=cv2.aruco.drawMarker(n.dictionary,0,90) if not hasattr(cv2.aruco,'generateImageMarker') else cv2.aruco.generateImageMarker(n.dictionary,0,90)
            image[195:285,275:365]=cv2.cvtColor(marker,cv2.COLOR_GRAY2BGR)
            rgb=n.cv.cv2_to_imgmsg(image,'bgr8')
            rgb.header.frame_id='optical'
            rgb.header.stamp=n.get_clock().now().to_msg()
            info=CameraInfo()
            info.header=rgb.header
            info.width=640; info.height=480
            info.k=[600.,0.,320.,0.,600.,240.,0.,0.,1.]
            info.d=[0.]*5
            n.camera_info(info)
            tf=TransformStamped()
            tf.header.frame_id='base_link'
            tf.child_frame_id='optical'
            tf.transform.rotation.w=1.
            n.tf.set_transform_static(tf,'test')
            depth=n.cv.cv2_to_imgmsg(np.full((480,640),1000,np.uint16),'16UC1')
            depth.header=rgb.header
            n.on_depth(depth)
            n.image(rgb)
            self.assertEqual(len(capture.messages),1)
            self.assertAlmostEqual(capture.messages[0].pose.position.z,1.,delta=.03)
            depth=n.cv.cv2_to_imgmsg(np.full((480,640),2000,np.uint16),'16UC1')
            depth.header=rgb.header
            n.on_depth(depth)
            n.image(rgb)
            self.assertEqual(len(capture.messages),1)
        finally:
            n.destroy_node()
            rclpy.try_shutdown()

if __name__=='__main__': unittest.main()
