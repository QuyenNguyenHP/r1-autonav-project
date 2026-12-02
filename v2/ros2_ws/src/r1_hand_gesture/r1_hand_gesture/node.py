"""ROS image subscriber -> MediaPipe gestures; no motor or SDK dependencies."""
import json
import math
import os
import time
import uuid
from pathlib import Path
import cv2
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile,ReliabilityPolicy
from sensor_msgs.msg import Image
from std_msgs.msg import String,Bool,Float32
from cv_bridge import CvBridge
from ament_index_python.packages import get_package_share_directory
from .results import serialize_result,CONNECTIONS

TITLE='Hand Gestures - Q/Esc: quit - perception only'

class GestureNode(Node):
    def __init__(self,backend=None,parameter_overrides=None):
        super().__init__('hand_gesture',parameter_overrides=parameter_overrides or [])
        model=str(Path(get_package_share_directory('r1_hand_gesture'))/'models/gesture_recognizer.task')
        for name,value in [('model_path',model),('image_topic','/camera/color/image_raw'),('view',False),
                           ('auto_actions',False),('stable_time',0.7),('actions_enabled',False),('mapping_path',str(Path(get_package_share_directory('r1_hand_gesture'))/'config/gesture_actions.json')),('num_hands',2),('score_threshold',.6),('max_fps',30.),('max_image_age',.5)]:
            self.declare_parameter(name,value)
        self.threshold=self.get_parameter('score_threshold').value
        self.max_age=self.get_parameter('max_image_age').value
        fps=self.get_parameter('max_fps').value
        if not 0<=self.threshold<=1 or not math.isfinite(fps) or not 0<fps<=60 or not math.isfinite(self.max_age) or self.max_age<=0:
            raise ValueError('Invalid score_threshold/max_fps/max_image_age')
        if self.get_parameter('num_hands').value<1: raise ValueError('num_hands must be positive')
        self.view=self.get_parameter('view').value
        if self.view and not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
            raise RuntimeError('No desktop; set view:=false')
        if backend is None:
            from .backend import MediaPipeBackend
            path=Path(self.get_parameter('model_path').value)
            if not path.is_file(): raise RuntimeError('Model missing: run python3 v2/setup_gesture.py, then rebuild')
            backend=MediaPipeBackend(path,self.get_parameter('num_hands').value,self.threshold)
        self.actions_enabled=self.get_parameter('actions_enabled').value
        self.auto_actions=self.actions_enabled and self.get_parameter('auto_actions').value
        from .auto_gate import AutoGestureGate
        stable=self.get_parameter('stable_time').value
        if not math.isfinite(stable) or stable<.3: raise ValueError('stable_time must be >=0.3 seconds')
        self.auto_gate=AutoGestureGate(stable,.7)
        self.auto_paused=False;self.action_status_time=None
        self.actions={};self.presets=[];self.bank=0;self.action_payload=None
        self.action_gesture=None;self.action_stable_since=None;self.last_space=-100.
        self.action_status='WAITING: action node'
        self.action_request_pub=self.create_publisher(String,'/hand_gesture/action_request',1) if self.actions_enabled else None
        if self.actions_enabled:
            from .action_config import load_config
            self.actions,self.presets=load_config(self.get_parameter('mapping_path').value)
            self.create_subscription(String,'/hand_gesture/action_status',self.on_action_status,1)
        self.window_title=('Hand Gestures AUTO | SPACE: pause | R: resume | 1-4: preset | Q: quit' if self.auto_actions else 'Hand Gestures | SPACE: action | 1-4: preset | Q: quit') if self.actions_enabled else TITLE
        self.backend=backend;self.cv=CvBridge()
        self.latest=None;self.last_stamp=None;self.last_ms=0
        self.last_result_stamp=None;self.last_result_time=None
        self.current=False;self.state='WAITING_FOR_IMAGE';self.preview=None
        self.publishers_by_name={name:self.create_publisher(kind,'/hand_gesture/'+name,1) for name,kind in
            [('gesture',String),('confidence',Float32),('visible',Bool),('result',String),('status',String),('image',Image)]}
        self.create_subscription(Image,self.get_parameter('image_topic').value,self.on_image,
            QoSProfile(depth=1,reliability=ReliabilityPolicy.BEST_EFFORT))
        self.create_timer(1/fps,self.process)
        self.create_timer(.1,self.tick)
        if self.view: cv2.namedWindow(self.window_title,cv2.WINDOW_NORMAL)
        self.get_logger().info('Gesture node subscribing '+self.get_parameter('image_topic').value+'; no robot commands')

    def on_image(self,msg): self.latest=msg
    @staticmethod
    def stamp(header): return header.stamp.sec+header.stamp.nanosec*1e-9
    def fresh(self,stamp): return 0<=self.get_clock().now().nanoseconds*1e-9-stamp<=self.max_age

    def publish(self,hands,gesture,score,status,header=None):
        stamp={'sec':header.stamp.sec,'nanosec':header.stamp.nanosec} if header is not None else None
        payload={'header':{'stamp':stamp,'frame_id':header.frame_id if header is not None else ''},
                 'status':status,'hands':hands,'gesture':gesture,'confidence':score}
        self.publishers_by_name['result'].publish(String(data=json.dumps(payload,allow_nan=False)))
        self.publishers_by_name['gesture'].publish(String(data=gesture))
        self.publishers_by_name['confidence'].publish(Float32(data=score))
        self.publishers_by_name['visible'].publish(Bool(data=bool(hands)))
        self.publishers_by_name['status'].publish(String(data=status))
        self.state=status
        if self.actions_enabled:
            self.action_payload=payload
            if status=='TRACKING' and gesture in self.presets[self.bank]['mapping']:
                if self.action_gesture!=gesture:
                    self.action_gesture=gesture;self.action_stable_since=time.monotonic()
            else:
                self.action_gesture=None;self.action_stable_since=None

    def on_action_status(self,msg):
        self.action_status=msg.data;self.action_status_time=time.monotonic()

    def request_action(self,source):
        data=self.action_payload
        action=self.presets[self.bank]['mapping'].get(data['gesture'])
        if action is None: return False
        request=dict(data)
        now=self.get_clock().now().nanoseconds*1e-9
        request.update(request_id=uuid.uuid4().hex,pressed_at=now,triggered_at=now,trigger=source,
                       preset=self.bank,action_id=action)
        self.action_request_pub.publish(String(data=json.dumps(request,allow_nan=False)))
        self.action_status=f'{source.upper()} REQUEST: {action} {self.actions[action]}'
        return True

    def auto_tick(self):
        if not self.auto_actions: return
        from .action_config import fresh_gesture,source_stamp
        now=time.monotonic();ros_now=self.get_clock().now().nanoseconds*1e-9
        data=self.action_payload or {}
        stamp=source_stamp(data)
        valid=self.current and fresh_gesture(data,ros_now)
        gesture=data.get('gesture') if valid and data.get('gesture') in self.presets[self.bank]['mapping'] else None
        # Only a fresh, explicit No_Hand observation rearms the same gesture.
        # A camera outage, unknown pose or confidence flicker does not.
        clear=(self.current and data.get('status')=='NO_HAND' and stamp is not None and 0<=ros_now-stamp<=.5)
        ready=(not self.auto_paused and self.action_status.startswith('READY') and self.action_status_time is not None
               and 0<=now-self.action_status_time<=.5)
        if self.auto_gate.update(now,gesture,ready,clear=clear): self.request_action('automatic')

    def trigger_action(self):
        if not self.actions_enabled or self.auto_actions: return False
        from .action_config import fresh_gesture
        now=time.monotonic()
        # Debounce OS key-repeat, including its initial delay; cooldown is enforced by action node.
        repeated=now-self.last_space<1.2
        self.last_space=now
        if repeated: return False
        data=self.action_payload
        if (not self.current or data is None or not fresh_gesture(data,self.get_clock().now().nanoseconds*1e-9)
                or self.action_stable_since is None or now-self.action_stable_since<.3):
            self.action_status='BLOCKED: show a stable fresh gesture first';return False
        action=self.presets[self.bank]['mapping'].get(data['gesture'])
        if action is None: self.action_status='BLOCKED: gesture not mapped in this preset';return False
        return self.request_action('space')

    def action_panel(self,frame):
        if not self.actions_enabled: return frame
        h,w=frame.shape[:2]
        canvas=cv2.copyMakeBorder(frame,0,125,0,max(0,900-w),cv2.BORDER_CONSTANT,value=(25,25,25))
        data=self.action_payload or {}
        gesture=data.get('gesture','No_Hand') if self.current else 'No current gesture'
        action=self.presets[self.bank]['mapping'].get(gesture)
        selected=f'{action} {self.actions[action]}' if action is not None else 'No action selected'
        if canvas.shape[1]-w>=220:
            cv2.putText(canvas,f'PRESET {self.bank+1}: {self.presets[self.bank]["name"]}',(w+10,24),0,.45,(255,255,255),1)
            for i,(name,value) in enumerate(self.presets[self.bank]['mapping'].items()):
                colour=(0,255,255) if name==gesture else (190,190,190)
                cv2.putText(canvas,f'{name} -> {value}',(w+10,55+i*42),0,.43,colour,1)
                cv2.putText(canvas,self.actions[value][:32],(w+10,72+i*42),0,.35,colour,1)
        lines=[f"PRESET {self.bank+1}: {self.presets[self.bank]['name']}  |  {gesture} -> {selected}",
               ('AUTO '+('PAUSED' if self.auto_paused else 'ON')+' | stable gesture: one action | SPACE: pause | R: resume | 1-4: presets') if self.auto_actions else 'SPACE: send ONCE | 1-4: preset | Q/Esc: close (does NOT cancel firmware action)',
               self.action_status[:115], '99 Release Arm is NOT an emergency stop. Keep remote ready.']
        for i,line in enumerate(lines): cv2.putText(canvas,line,(10,h+25+i*27),0,.47,(0,255,255),1)
        return canvas

    def process(self):
        msg=self.latest;self.latest=None
        if msg is None: return
        stamp=self.stamp(msg.header)
        if not self.fresh(stamp) or (self.last_stamp is not None and stamp<=self.last_stamp):
            self.current=False;self.publish([],'Stale',0.,'STALE_OR_OUT_OF_ORDER_IMAGE',msg.header);return
        self.last_stamp=stamp
        try:
            bgr=self.cv.imgmsg_to_cv2(msg,'bgr8').copy()
            rgb=cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)
            ms=max(self.last_ms+1,int(time.monotonic()*1000));self.last_ms=ms
            result=self.backend.recognize(rgb,ms)
            hands,gesture,score=serialize_result(result,self.threshold)
            if not self.fresh(stamp):
                self.current=False;self.publish([],'Stale',0.,'INFERENCE_RESULT_TOO_OLD',msg.header);return
            h,w=bgr.shape[:2]
            for hand in hands:
                points=[(int(p['x']*w),int(p['y']*h)) for p in hand['landmarks']]
                for a,b in CONNECTIONS:
                    if a<len(points) and b<len(points): cv2.line(bgr,points[a],points[b],(0,200,0),2)
                for point in points: cv2.circle(bgr,point,3,(0,0,255),-1)
                if points:
                    label=f"{hand['handedness']} {hand['gesture']} {hand['score']:.2f}"
                    (text_width,_),_=cv2.getTextSize(label,0,.45,1)
                    anchor=(max(4,min(min(x for x,y in points),w-text_width-4)),max(52,min(y for x,y in points)-12))
                    cv2.putText(bgr,label,anchor,0,.45,(255,0,0),1)
            status='TRACKING' if hands else 'NO_HAND'
            cv2.putText(bgr,f'{gesture} {score:.2f}',(10,28),0,.7,(0,0,255),2)
            self.preview=bgr
            annotated=self.cv.cv2_to_imgmsg(bgr,'bgr8');annotated.header=msg.header
            self.publishers_by_name['image'].publish(annotated)
            self.publish(hands,gesture,score,status,msg.header)
            self.current=True;self.last_result_stamp=stamp;self.last_result_time=time.monotonic()
        except Exception as exc:
            self.current=False;self.publish([],'Error',0.,'ERROR: '+str(exc),msg.header)
            self.get_logger().error(str(exc),throttle_duration_sec=2.)

    def tick(self):
        if self.current and (time.monotonic()-self.last_result_time>self.max_age or not self.fresh(self.last_result_stamp)):
            self.current=False;self.publish([],'Stale',0.,'STALE_CAMERA')
        elif not self.current:
            # Refresh the validity heartbeat, but never replay an old gesture as new.
            self.publishers_by_name['visible'].publish(Bool(data=False))
            self.publishers_by_name['status'].publish(String(data=self.state))
        self.auto_tick()
        if self.view:
            frame=self.preview.copy() if self.preview is not None else np.zeros((480,640,3),np.uint8)
            if not self.current: cv2.putText(frame,'NO CURRENT RESULT',(10,60),0,.7,(0,0,255),2)
            cv2.imshow(self.window_title,self.action_panel(frame))
            key=cv2.waitKey(1)&255
            if key==32:
                if self.auto_actions:
                    self.auto_paused=True;self.auto_gate.reset_candidate()
                else: self.trigger_action()
            elif self.auto_actions and key==ord('r'):
                self.auto_paused=False;self.auto_gate.reset_candidate()
            elif self.actions_enabled and ord('1')<=key<ord('1')+len(self.presets):
                self.bank=key-ord('1');self.action_gesture=None;self.action_stable_since=None
                self.auto_gate.reset_candidate()
            elif key in (ord('q'),27) or cv2.getWindowProperty(self.window_title,cv2.WND_PROP_VISIBLE)<1:
                rclpy.shutdown()

    def destroy_node(self):
        self.backend.close()
        return super().destroy_node()


def main():
    rclpy.init();node=None
    try: node=GestureNode();rclpy.spin(node)
    except (KeyboardInterrupt,rclpy.executors.ExternalShutdownException): pass
    finally:
        if node is not None: node.destroy_node()
        cv2.destroyAllWindows();rclpy.try_shutdown()

if __name__=='__main__': main()
