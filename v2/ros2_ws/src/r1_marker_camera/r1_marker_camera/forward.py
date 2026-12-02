"""Distance/visibility subscriber requesting bounded forward SDK commands."""
import math
import time
import json
from pathlib import Path
import rclpy
from rclpy.node import Node
from std_msgs.msg import Float32,Bool,String
from geometry_msgs.msg import TwistStamped


class MarkerForward(Node):
    def __init__(self, client=None, parameter_overrides=None):
        super().__init__('marker_forward',parameter_overrides=parameter_overrides or [])
        for name,value in [('interface','enp4s0'),('speed_mps',.5),('duration',1.0),
                           ('threshold',.5),('rest',.5),('max_age',.5),('dry_run',True),('allow_code_127',False)]:
            self.declare_parameter(name,value)
        self.speed=self.get_parameter('speed_mps').value
        self.duration=self.get_parameter('duration').value
        self.threshold=self.get_parameter('threshold').value
        self.rest=self.get_parameter('rest').value
        self.max_age=self.get_parameter('max_age').value
        if not math.isfinite(self.speed) or not 0<self.speed<=.5: raise ValueError('speed_mps must be >0 and <=0.5 m/s')
        if not math.isfinite(self.duration) or not .1<=self.duration<=2.: raise ValueError('duration must be 0.1..2 seconds')
        if not all(map(math.isfinite,(self.threshold,self.rest,self.max_age))) or self.threshold<=0 or self.rest<0 or self.max_age<=0:
            raise ValueError('Invalid threshold/rest/max_age')
        self.client=client
        if client is None and not self.get_parameter('dry_run').value:
            nic=self.get_parameter('interface').value
            if not (Path('/sys/class/net')/nic).is_dir(): raise ValueError('Network interface does not exist')
            from unitree_sdk2py.core.channel import ChannelFactoryInitialize
            from unitree_sdk2py.r1.loco.r1_loco_client import LocoClient
            ChannelFactoryInitialize(0,nic)
            self.client=LocoClient();self.client.SetTimeout(.1);self.client.Init()
        self.distance=None;self.distance_time=None
        self.visible=False;self.visible_time=None
        self.moving=False;self.motion_sent=False;self.deadline=0.
        self.next_start=0.;self.finished_at=None;self.fault=None
        self.last_status=None
        self.status_pub=self.create_publisher(String,'/marker_forward/status',1)
        self.command_pub=self.create_publisher(TwistStamped,'/marker_forward/command',1)
        self.create_subscription(Float32,'/marker/distance',self.on_distance,1)
        self.create_subscription(Bool,'/marker/visible',self.on_visible,1)
        self.create_timer(.02,self.tick)
        self.get_logger().info(f'Forward: {self.speed} m/s ({self.speed*1000} mm/s), {self.duration}s, threshold>{self.threshold}m; dry_run={self.get_parameter("dry_run").value}')

    def on_distance(self,msg):
        self.distance=msg.data;self.distance_time=time.monotonic()

    def on_visible(self,msg):
        self.visible=msg.data;self.visible_time=time.monotonic()

    def eligible(self,now):
        return (self.visible and self.visible_time is not None and 0<=now-self.visible_time<=self.max_age
                and self.distance_time is not None and 0<=now-self.distance_time<=self.max_age
                and math.isfinite(self.distance) and self.distance>self.threshold)

    def status(self,text):
        self.status_pub.publish(String(data=text))
        if text!=self.last_status:
            self.get_logger().info(text);self.last_status=text

    def send(self,speed):
        request=TwistStamped();request.header.frame_id='base_link'
        request.header.stamp=self.get_clock().now().to_msg();request.twist.linear.x=speed
        self.command_pub.publish(request)
        if self.client is None: return
        duration=int(self.duration) if float(self.duration).is_integer() else self.duration
        code=self.client.SetVelocity(speed,0.,0.,duration)
        if code==127 and self.get_parameter('allow_code_127').value:
            self.get_logger().warning('SDK code127: outcome unconfirmed; verify physical movement/stop',throttle_duration_sec=2.)
        elif code!=0:
            raise RuntimeError(f'SetVelocity returned {code}')

    def check_mode(self):
        if self.client is None: return
        # R1 SDK ROBOT_API_ID_LOCO_GET_FSM_ID; read-only RPC, never changes FSM.
        code,data=self.client._Call(7001,'{}')
        if code!=0 or int(json.loads(data)['data'])!=811:
            raise RuntimeError('Robot locomotion FSM811 not confirmed; no forward command sent')

    def stop_motion(self,now):
        self.moving=False;self.finished_at=now;self.next_start=now+self.rest
        try: self.send(0.)
        except Exception as exc: self.fault='STOP_FAILED: '+str(exc)
        self.motion_sent=False

    def tick(self):
        now=time.monotonic()
        if self.fault is not None:
            self.status('FAULT: '+self.fault+'; use remote/E-stop, restart after diagnosis');return
        if self.moving:
            if now>=self.deadline or not self.eligible(now):
                self.stop_motion(now)
                self.status('STOP: wait for a new distance measurement')
            else: self.status('MOVING: one forward request in progress')
            return
        if not self.eligible(now):
            self.status('WAITING: marker not visible, distance stale/invalid, or distance <= threshold');return
        if now<self.next_start or (self.finished_at is not None and self.distance_time<=self.finished_at):
            self.status('REST: waiting for a new measurement');return
        try:
            self.check_mode()
            # A nonzero RPC error can still coincide with actuation: always attempt stop on failure.
            self.motion_sent=True
            started=time.monotonic()
            self.send(self.speed)
            self.moving=True;self.deadline=started+self.duration
            self.status('MOVING: one forward command sent')
        except Exception as exc:
            self.fault=str(exc)
            if self.motion_sent: self.stop_motion(time.monotonic())
            self.status('FAULT: '+self.fault)

    def shutdown_motion(self):
        if self.moving or self.motion_sent:
            self.stop_motion(time.monotonic())
            if self.fault: self.get_logger().error(self.fault+'; physical stop NOT confirmed')


def main():
    rclpy.init();node=None
    try:
        node=MarkerForward();rclpy.spin(node)
    except (KeyboardInterrupt,rclpy.executors.ExternalShutdownException): pass
    finally:
        if node is not None:
            node.shutdown_motion();node.destroy_node()
        rclpy.try_shutdown()

if __name__=='__main__': main()
