"""Display a ROS 2 Image topic without opening camera hardware."""
import os
import time
import cv2
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from cv_bridge import CvBridge

TITLE='ROS2 Camera Video - Q/Esc: quit'

class VideoViewer(Node):
    def __init__(self):
        super().__init__('video_viewer')
        self.declare_parameter('image_topic','/camera/color/image_raw')
        if not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
            raise RuntimeError('Cần desktop có màn hình để hiển thị video')
        self.bridge=CvBridge()
        self.frame=None
        self.last_received=None
        self.create_subscription(Image,self.get_parameter('image_topic').value,
                                 self.on_image,qos_profile_sensor_data)
        cv2.namedWindow(TITLE,cv2.WINDOW_NORMAL)
        cv2.resizeWindow(TITLE,960,720)
        self.create_timer(1/30,self.display)
        self.get_logger().info('Subscribing '+self.get_parameter('image_topic').value)

    def on_image(self,msg):
        try:
            self.frame=self.bridge.imgmsg_to_cv2(msg,desired_encoding='bgr8').copy()
            self.last_received=time.monotonic()
        except Exception as exc:
            self.get_logger().warning(f'Không chuyển được ảnh: {exc}',throttle_duration_sec=2.)

    def display(self):
        frame=self.frame.copy() if self.frame is not None else np.zeros((480,640,3),np.uint8)
        if self.last_received is None or time.monotonic()-self.last_received>1.:
            cv2.putText(frame,'WAITING FOR CAMERA IMAGES',(15,35),0,.7,(0,0,255),2)
        cv2.imshow(TITLE,frame)
        if cv2.waitKey(1)&255 in (ord('q'),27) or cv2.getWindowProperty(TITLE,cv2.WND_PROP_VISIBLE)<1:
            rclpy.shutdown()


def main():
    rclpy.init();node=None
    try:
        node=VideoViewer();rclpy.spin(node)
    except (KeyboardInterrupt,rclpy.executors.ExternalShutdownException): pass
    finally:
        if node is not None: node.destroy_node()
        cv2.destroyAllWindows();rclpy.try_shutdown()

if __name__=='__main__': main()
