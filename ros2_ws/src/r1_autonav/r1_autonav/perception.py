import math
import cv2
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import Image, CameraInfo
from geometry_msgs.msg import PoseStamped
from std_msgs.msg import Float32
from cv_bridge import CvBridge
from tf2_ros import Buffer, TransformListener
from tf2_geometry_msgs import do_transform_pose_stamped

class Perception(Node):
    def __init__(self):
        super().__init__('perception')
        self.declare_parameter('marker_id', 0)
        self.declare_parameter('marker_size', .15)
        self.info = None
        self.depth = None
        self.previous = None
        self.cv = CvBridge()
        self.tf = Buffer()
        self.listener = TransformListener(self.tf,self)
        self.dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
        self.detector = cv2.aruco.ArucoDetector(self.dictionary) if hasattr(cv2.aruco, 'ArucoDetector') else None
        self.pose_pub = self.create_publisher(PoseStamped,'/target/pose',1)
        self.obstacle_pub = self.create_publisher(Float32,'/obstacle/distance',1)
        self.create_subscription(CameraInfo,'/camera/color/camera_info',self.camera_info,qos_profile_sensor_data)
        self.create_subscription(Image,'/camera/aligned_depth_to_color/image_raw',self.on_depth,qos_profile_sensor_data)
        self.create_subscription(Image,'/camera/color/image_raw',self.image,qos_profile_sensor_data)

    @staticmethod
    def stamp(header):
        return header.stamp.sec + header.stamp.nanosec*1e-9

    def camera_info(self,msg): self.info = msg

    def on_depth(self,msg):
        try:
            if msg.encoding not in ('16UC1','32FC1'): raise ValueError('Unsupported depth encoding')
            depth = self.cv.imgmsg_to_cv2(msg).astype(float)
            if msg.encoding == '16UC1': depth *= .001
            self.depth = (msg,depth)
        except Exception as exc:
            self.depth = None
            self.get_logger().warning(str(exc))

    def image(self,msg):
        try:
            age = self.get_clock().now().nanoseconds*1e-9-self.stamp(msg.header)
            if not 0 <= age <= .25 or self.info is None or self.depth is None: return
            dm,depth = self.depth
            if abs(self.stamp(dm.header)-self.stamp(msg.header)) > .08: return
            rgb = self.cv.imgmsg_to_cv2(msg,'bgr8')
            h,w = depth.shape
            if rgb.shape[:2] != (h,w) or (self.info.width,self.info.height) != (w,h): return
            if self.info.header.frame_id != msg.header.frame_id: return
            # Conservative central field: reject blind/invalid areas, stop before turning too.
            region = depth[h//4:3*h//4,w//5:4*w//5]
            valid = np.isfinite(region) & (region > .1) & (region < 10)
            obstacle = float(np.min(region[valid])) if valid.mean() > .95 else float('nan')
            self.obstacle_pub.publish(Float32(data=obstacle))
            corners,ids,_ = (self.detector.detectMarkers(rgb) if self.detector else cv2.aruco.detectMarkers(rgb,self.dictionary))
            if ids is None: return
            matches = np.flatnonzero(ids.flatten() == self.get_parameter('marker_id').value)
            if len(matches) != 1: return
            c = corners[int(matches[0])].reshape(4,2)
            s = self.get_parameter('marker_size').value/2
            if s <= 0: return
            obj = np.array([[-s,s,0],[s,s,0],[s,-s,0],[-s,-s,0]],dtype=np.float32)
            ok,rv,tv = cv2.solvePnP(obj,c,np.array(self.info.k).reshape(3,3),np.array(self.info.d),flags=cv2.SOLVEPNP_IPPE_SQUARE)
            if not ok or not np.isfinite(tv).all() or tv[2,0] <= 0: return
            u,v = np.rint(c.mean(axis=0)).astype(int)
            patch = depth[max(0,v-3):min(h,v+4),max(0,u-3):min(w,u+4)]
            good = patch[np.isfinite(patch) & (patch > .1)]
            if good.size < 10 or abs(float(np.median(good))-tv[2,0]) > .2: return
            pose = PoseStamped()
            pose.header = msg.header
            pose.pose.position.x,pose.pose.position.y,pose.pose.position.z = map(float,tv.flatten())
            pose.pose.orientation.w = 1.
            transform = self.tf.lookup_transform('base_link',msg.header.frame_id,Time.from_msg(msg.header.stamp))
            pose = do_transform_pose_stamped(pose,transform)
            point = np.array([pose.pose.position.x,pose.pose.position.y,pose.pose.position.z])
            ts = self.stamp(msg.header)
            if self.previous is not None:
                old,old_ts = self.previous
                if ts <= old_ts: return
                if ts-old_ts < .3 and np.linalg.norm(point-old) > .25: return
                if ts-old_ts < .3:
                    point = .6*point+.4*old
                    pose.pose.position.x,pose.pose.position.y,pose.pose.position.z = map(float,point)
            self.previous = (point,ts)
            # Orientation is unspecified: only target position is consumed.
            pose.pose.orientation.x = pose.pose.orientation.y = pose.pose.orientation.z = 0.
            pose.pose.orientation.w = 1.
            self.pose_pub.publish(pose)
        except Exception as exc:
            self.get_logger().debug(f'Rejected frame: {exc}')

def main():
    rclpy.init()
    node = Perception()
    try: rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException): pass
    finally: node.destroy_node(); rclpy.try_shutdown()
