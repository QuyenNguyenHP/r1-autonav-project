"""ROS2 camera-only ArUco pose node. No robot/SDK/TF dependency."""
import math
import os
import time
import cv2
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image,CameraInfo
from geometry_msgs.msg import PoseStamped
from std_msgs.msg import Bool,Float32,String
from cv_bridge import CvBridge
from .geometry import estimate_pose

TITLE='V2 Marker Camera - Q/Esc: close - NO ROBOT CONTROL'

class MarkerDetector(Node):
    def __init__(self, parameter_overrides=None):
        super().__init__('marker_detector',parameter_overrides=parameter_overrides or [])
        for name,value in [('marker_id',0),('marker_size',.036),('dictionary','DICT_4X4_50'),
                           ('image_topic','/camera/color/image_raw'),('info_topic','/camera/color/camera_info'),
                           ('view',False),('max_image_age',.5)]:
            self.declare_parameter(name,value)
        self.size=self.get_parameter('marker_size').value
        self.marker_id=self.get_parameter('marker_id').value
        self.max_age=self.get_parameter('max_image_age').value
        name=self.get_parameter('dictionary').value
        if not math.isfinite(self.size) or self.size<=0 or not math.isfinite(self.max_age) or self.max_age<=0:
            raise ValueError('marker_size/max_image_age phải dương và hữu hạn')
        if not name.startswith('DICT_') or not hasattr(cv2.aruco,name): raise ValueError('Unknown ArUco dictionary')
        self.dictionary=cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco,name))
        if not 0<=self.marker_id<len(self.dictionary.bytesList): raise ValueError('marker_id ngoài dictionary')
        params=cv2.aruco.DetectorParameters() if hasattr(cv2.aruco,'ArucoDetector') else cv2.aruco.DetectorParameters_create()
        params.cornerRefinementMethod=cv2.aruco.CORNER_REFINE_SUBPIX
        self.detector=cv2.aruco.ArucoDetector(self.dictionary,params) if hasattr(cv2.aruco,'ArucoDetector') else None
        self.params=params
        self.cv=CvBridge();self.info=None;self.preview=None
        self.last_valid=None;self.last_stamp=None;self.source_stamp=None
        self.visible=False;self.reason='WAITING: camera image and CameraInfo'
        self.pose_pub=self.create_publisher(PoseStamped,'/marker/pose',1)
        self.visible_pub=self.create_publisher(Bool,'/marker/visible',1)
        self.distance_pub=self.create_publisher(Float32,'/marker/distance',1)
        self.status_pub=self.create_publisher(String,'/marker/status',1)
        self.image_pub=self.create_publisher(Image,'/marker/image',1)
        self.create_subscription(CameraInfo,self.get_parameter('info_topic').value,self.camera_info,qos_profile_sensor_data)
        self.create_subscription(Image,self.get_parameter('image_topic').value,self.image,qos_profile_sensor_data)
        self.view=self.get_parameter('view').value
        if self.view:
            if not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
                raise RuntimeError('Không có desktop. Dùng --no-view để chạy không cửa sổ.')
            cv2.namedWindow(TITLE,cv2.WINDOW_NORMAL);cv2.resizeWindow(TITLE,960,720)
        self.create_timer(.1,self.tick)
        self.get_logger().info(f'Camera-only node: {name}, ID {self.marker_id}, size {self.size}m. No motion commands.')

    def camera_info(self,msg): self.info=msg

    @staticmethod
    def stamp(header): return header.stamp.sec+header.stamp.nanosec*1e-9

    def reject(self,reason):
        self.visible=False;self.reason=reason

    def image(self,msg):
        output=None
        try:
            output=self.cv.imgmsg_to_cv2(msg,'bgr8').copy()
            stamp=self.stamp(msg.header)
            age=self.get_clock().now().nanoseconds*1e-9-stamp
            if not 0<=age<=self.max_age: raise ValueError('image timestamp stale or future')
            if self.last_stamp is not None and stamp<=self.last_stamp: raise ValueError('duplicate/out-of-order image')
            self.last_stamp=stamp
            if self.info is None: raise ValueError('waiting for CameraInfo')
            info=self.info
            if info.header.frame_id!=msg.header.frame_id or not msg.header.frame_id:
                raise ValueError('CameraInfo/image frame mismatch')
            if (info.width,info.height)!=(output.shape[1],output.shape[0]): raise ValueError('CameraInfo/image size mismatch')
            if info.distortion_model not in ('','plumb_bob','rational_polynomial'):
                raise ValueError('unsupported distortion model; use a calibrated pinhole stream')
            matrix=np.asarray(info.k,dtype=float).reshape(3,3)
            distortion=np.asarray(info.d,dtype=float)
            if not np.isfinite(matrix).all() or not np.isfinite(distortion).all() or matrix[0,0]<=0 or matrix[1,1]<=0:
                raise ValueError('invalid camera intrinsics')
            gray=cv2.cvtColor(output,cv2.COLOR_BGR2GRAY)
            corners,ids,_=(self.detector.detectMarkers(gray) if self.detector else cv2.aruco.detectMarkers(gray,self.dictionary,parameters=self.params))
            if ids is None: raise ValueError('marker not detected')
            cv2.aruco.drawDetectedMarkers(output,corners,ids)
            matches=np.flatnonzero(ids.flatten()==self.marker_id)
            if len(matches)!=1: raise ValueError('expected exactly one configured marker ID')
            position,quaternion,rvec,tvec=estimate_pose(corners[int(matches[0])],self.size,matrix,distortion)
            cv2.drawFrameAxes(output,matrix,distortion,rvec,tvec,self.size/2)
            pose=PoseStamped();pose.header=msg.header
            pose.pose.position.x,pose.pose.position.y,pose.pose.position.z=map(float,position)
            pose.pose.orientation.x,pose.pose.orientation.y,pose.pose.orientation.z,pose.pose.orientation.w=map(float,quaternion)
            self.pose_pub.publish(pose)
            self.distance_pub.publish(Float32(data=float(np.linalg.norm(position))))
            self.visible=True;self.last_valid=time.monotonic();self.source_stamp=stamp
            self.reason=f'TRACKING ID={self.marker_id} x={position[0]:.3f} y={position[1]:.3f} z={position[2]:.3f} m'
        except Exception as exc:
            self.reject('WAITING: '+str(exc))
        if output is not None:
            cv2.putText(output,self.reason,(10,25),cv2.FONT_HERSHEY_SIMPLEX,.5,(0,0,0),3)
            cv2.putText(output,self.reason,(10,25),cv2.FONT_HERSHEY_SIMPLEX,.5,(0,255,0) if self.visible else (0,0,255),1)
            self.preview=output
            annotated=self.cv.cv2_to_imgmsg(output,'bgr8');annotated.header=msg.header
            self.image_pub.publish(annotated)
        self.publish_status()

    def publish_status(self):
        self.visible_pub.publish(Bool(data=self.visible))
        self.status_pub.publish(String(data=self.reason))

    def tick(self):
        now=self.get_clock().now().nanoseconds*1e-9
        if self.visible and (self.last_valid is None or time.monotonic()-self.last_valid>self.max_age or not 0<=now-self.source_stamp<=self.max_age):
            self.reject('WAITING: image stream stale')
        self.publish_status()
        if self.view:
            frame=self.preview.copy() if self.preview is not None else np.zeros((480,640,3),np.uint8)
            if not self.visible:
                cv2.putText(frame,'NOT VISIBLE / NO CURRENT POSE',(10,60),0,.6,(0,0,255),2)
            cv2.imshow(TITLE,frame)
            if cv2.waitKey(1)&255 in (ord('q'),27) or cv2.getWindowProperty(TITLE,cv2.WND_PROP_VISIBLE)<1:
                rclpy.shutdown()


def main():
    rclpy.init();node=None
    try:
        node=MarkerDetector();rclpy.spin(node)
    except (KeyboardInterrupt,rclpy.executors.ExternalShutdownException): pass
    finally:
        if node is not None: node.destroy_node()
        cv2.destroyAllWindows();rclpy.try_shutdown()

if __name__=='__main__': main()
