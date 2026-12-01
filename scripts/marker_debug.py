#!/usr/bin/env python3
"""Inspect ArUco markers without TF, depth, SDK, or motion commands."""
import cv2
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from cv_bridge import CvBridge

class MarkerDebug(Node):
    def __init__(self):
        super().__init__('marker_debug')
        self.cv = CvBridge()
        names = ['DICT_4X4_50','DICT_4X4_100','DICT_4X4_250','DICT_4X4_1000',
                 'DICT_5X5_1000','DICT_6X6_1000','DICT_7X7_1000','DICT_ARUCO_ORIGINAL',
                 'DICT_APRILTAG_16h5','DICT_APRILTAG_25h9','DICT_APRILTAG_36h10','DICT_APRILTAG_36h11']
        self.dictionaries = [(name, cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco,name)))
                             for name in names if hasattr(cv2.aruco,name)]
        self.pub = self.create_publisher(Image,'/debug/marker/image',1)
        self.previous = None
        self.busy = False
        self.last = 0
        self.create_subscription(Image,'/camera/color/image_raw',self.image,qos_profile_sensor_data)
        self.get_logger().info('View /debug/marker/image in rqt_image_view; no motion control')

    def image(self,msg):
        now = self.get_clock().now().nanoseconds
        if now-self.last < 200_000_000: return
        self.last = now
        try:
            image = self.cv.imgmsg_to_cv2(msg,'bgr8')
            gray = cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
            found = []
            drawn = False
            for name,dictionary in self.dictionaries:
                if hasattr(cv2.aruco,'ArucoDetector'):
                    corners,ids,_ = cv2.aruco.ArucoDetector(dictionary).detectMarkers(gray)
                else:
                    corners,ids,_ = cv2.aruco.detectMarkers(gray,dictionary)
                if ids is not None:
                    found.append(name+': '+','.join(map(str,ids.flatten())))
                    if not drawn:
                        cv2.aruco.drawDetectedMarkers(image,corners,ids)
                        drawn = True
            text = ' | '.join(found) if found else 'No supported marker detected'
            # Dictionary families can share patterns; report every match.
            for i,line in enumerate(found or ['No supported marker detected']):
                cv2.putText(image,line,(10,25+25*i),cv2.FONT_HERSHEY_SIMPLEX,.55,(0,255,0) if found else (0,0,255),2)
            if text != self.previous:
                self.get_logger().info(text)
                self.previous = text
            out = self.cv.cv2_to_imgmsg(image,'bgr8')
            out.header = msg.header
            self.pub.publish(out)
        except Exception as exc:
            self.get_logger().error(str(exc))

def main():
    rclpy.init()
    node = MarkerDebug()
    try: rclpy.spin(node)
    except (KeyboardInterrupt,rclpy.executors.ExternalShutdownException): pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()

if __name__ == '__main__': main()
