"""Display ROS camera frames and gesture results; no inference or robot control."""
from collections import deque
import json
import math
import os
import time
import cv2
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile,ReliabilityPolicy
from sensor_msgs.msg import Image
from std_msgs.msg import String
from cv_bridge import CvBridge
from .results import CONNECTIONS

TITLE='Camera + Hand Gesture - Q/Esc: close viewer'

class GestureViewer(Node):
    def __init__(self,parameter_overrides=None):
        super().__init__('gesture_viewer',parameter_overrides=parameter_overrides or [])
        for name,value in [('image_topic','/camera/color/image_raw'),('gesture_topic','/hand_gesture/result'),
                           ('view',True),('max_age',.5)]: self.declare_parameter(name,value)
        self.view=self.get_parameter('view').value
        self.max_age=self.get_parameter('max_age').value
        if not math.isfinite(self.max_age) or self.max_age<=0: raise ValueError('max_age must be positive')
        if self.view and not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
            raise RuntimeError('Cần desktop có màn hình để mở viewer')
        self.cv=CvBridge();self.frames=deque(maxlen=30)
        self.result=None;self.result_time=None;self.result_error=None
        self.create_subscription(Image,self.get_parameter('image_topic').value,self.on_image,
                                 QoSProfile(depth=1,reliability=ReliabilityPolicy.BEST_EFFORT))
        self.create_subscription(String,self.get_parameter('gesture_topic').value,self.on_result,1)
        if self.view:
            cv2.namedWindow(TITLE,cv2.WINDOW_NORMAL);cv2.resizeWindow(TITLE,960,720)
        self.create_timer(1/30,self.display)
        self.get_logger().info('Viewer subscribes camera + gesture result only; no model/SDK')

    @staticmethod
    def key(header):
        return (header.frame_id,header.stamp.sec,header.stamp.nanosec)

    def on_image(self,msg):
        try:
            self.frames.append((self.key(msg.header),self.cv.imgmsg_to_cv2(msg,'bgr8').copy(),time.monotonic()))
        except Exception as exc:
            self.get_logger().warning(str(exc),throttle_duration_sec=2.)

    def on_result(self,msg):
        try:
            data=json.loads(msg.data)
            if not isinstance(data,dict) or not isinstance(data.get('hands'),list): raise ValueError('Expected gesture JSON result')
            if not isinstance(data.get('gesture'),str) or not isinstance(data.get('status'),str): raise ValueError('Invalid labels')
            score=float(data.get('confidence',0.))
            if not math.isfinite(score) or not 0<=score<=1: raise ValueError('Invalid confidence')
            data['confidence']=score
            header=data.get('header',{})
            stamp=header.get('stamp')
            if stamp is not None:
                if type(stamp.get('sec')) is not int or type(stamp.get('nanosec')) is not int or not 0<=stamp['nanosec']<1_000_000_000:
                    raise ValueError('Invalid source timestamp')
                if not isinstance(header.get('frame_id'),str): raise ValueError('Invalid frame_id')
            for hand in data['hands']:
                points=hand.get('landmarks')
                if not isinstance(points,list) or len(points)!=21: raise ValueError('Expected 21 landmarks')
                if not all(math.isfinite(float(p[axis])) and abs(float(p[axis]))<=10 for p in points for axis in ('x','y','z')):
                    raise ValueError('Invalid landmarks')
                for point in points:
                    for axis in ('x','y','z'): point[axis]=float(point[axis])
                hand_score=float(hand.get('score',0.))
                if not math.isfinite(hand_score) or not 0<=hand_score<=1: raise ValueError('Invalid hand score')
                hand['score']=hand_score
            self.result=data;self.result_time=time.monotonic();self.result_error=None
        except (ValueError,TypeError,KeyError,AttributeError,OverflowError) as exc:
            self.result=None;self.result_error='INVALID GESTURE RESULT'
            self.get_logger().warning(str(exc),throttle_duration_sec=2.)

    def source_fresh(self,key):
        age=self.get_clock().now().nanoseconds*1e-9-(key[1]+key[2]*1e-9)
        return 0<=age<=self.max_age

    def compose(self):
        now=time.monotonic()
        camera_ok=bool(self.frames) and now-self.frames[-1][2]<=self.max_age and self.source_fresh(self.frames[-1][0])
        frame=self.frames[-1][1].copy() if self.frames else np.zeros((480,640,3),np.uint8)
        label=self.result_error or 'WAITING FOR GESTURE RESULT'
        data=self.result
        if not camera_ok:
            label='CAMERA MISSING / STALE'
        elif data is not None:
            header=data.get('header',{});stamp=header.get('stamp')
            if now-self.result_time>self.max_age:
                label='GESTURE RESULT STALE'
            elif stamp is None or data['status'] not in ('TRACKING','NO_HAND'):
                label=data['status'][:100]
            else:
                key=(header['frame_id'],stamp['sec'],stamp['nanosec'])
                match=next((item for item in reversed(self.frames) if item[0]==key),None)
                if not self.source_fresh(key): label='GESTURE RESULT STALE'
                elif match is None: label='WAITING FOR MATCHING CAMERA FRAME'
                else:
                    # Draw landmarks on their original source frame, never on a different frame.
                    frame=match[1].copy();h,w=frame.shape[:2]
                    label=f"{data['gesture']}  {data['confidence']:.2f}"
                    for hand in data['hands']:
                        points=[(int(p['x']*w),int(p['y']*h)) for p in hand['landmarks']]
                        for a,b in CONNECTIONS: cv2.line(frame,points[a],points[b],(0,220,0),2)
                        for point in points: cv2.circle(frame,point,3,(0,0,255),-1)
                        name=f"{hand.get('handedness','Unknown')} {hand.get('gesture','None')} {float(hand.get('score',0.)):.2f}"
                        (tw,_),_=cv2.getTextSize(name,0,.45,1)
                        anchor=(max(4,min(min(x for x,y in points),w-tw-4)),max(50,min(y for x,y in points)-10))
                        cv2.putText(frame,name,anchor,0,.45,(255,0,0),1)
        cv2.putText(frame,label,(10,28),0,.65,(0,0,0),3)
        cv2.putText(frame,label,(10,28),0,.65,(0,255,255),1)
        return frame,label

    def display(self):
        if not self.view: return
        frame,_=self.compose();cv2.imshow(TITLE,frame)
        if cv2.waitKey(1)&255 in (ord('q'),27) or cv2.getWindowProperty(TITLE,cv2.WND_PROP_VISIBLE)<1:
            rclpy.shutdown()


def main():
    rclpy.init();node=None
    try: node=GestureViewer();rclpy.spin(node)
    except (KeyboardInterrupt,rclpy.executors.ExternalShutdownException): pass
    finally:
        if node is not None: node.destroy_node()
        cv2.destroyAllWindows();rclpy.try_shutdown()

if __name__=='__main__': main()
