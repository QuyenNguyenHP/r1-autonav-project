import math
import time
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import TwistStamped
from std_srvs.srv import SetBool
from .core import fresh

class Bridge(Node):
    def __init__(self):
        super().__init__('bridge')
        self.declare_parameter('dry_run', True)
        self.declare_parameter('interface', '')
        self.client = None
        self.armed = False
        self.command = None
        self.failed = False
        if not self.get_parameter('dry_run').value:
            nic = self.get_parameter('interface').value
            if not nic: raise ValueError('Explicit robot Ethernet interface required')
            from unitree_sdk2py.core.channel import ChannelFactoryInitialize
            from unitree_sdk2py.r1.loco.r1_loco_client import LocoClient
            ChannelFactoryInitialize(0, nic)
            self.client = LocoClient()
            self.client.SetTimeout(.1)
            self.client.Init()
        self.pub = self.create_publisher(TwistStamped, '/bridge/command', 1)
        self.create_subscription(TwistStamped, '/cmd_vel_safe', self.receive, 1)
        self.create_service(SetBool, '/bridge/arm', self.arm)
        self.create_timer(.05, self.tick)

    def valid(self, msg):
        t = msg.twist
        values = (t.linear.x,t.linear.y,t.linear.z,t.angular.x,t.angular.y,t.angular.z)
        stamp = msg.header.stamp.sec + msg.header.stamp.nanosec*1e-9
        return (msg.header.frame_id == 'base_link' and all(map(math.isfinite,values))
                and 0 <= t.linear.x <= .15 and abs(t.angular.z) <= .25
                and all(v == 0 for v in (t.linear.y,t.linear.z,t.angular.x,t.angular.y))
                and fresh(self.get_clock().now().nanoseconds*1e-9,stamp,.2))

    def receive(self, msg):
        if not self.valid(msg):
            self.command = None
            self.armed = False
        else: self.command = (msg,time.monotonic())

    def arm(self, req, res):
        ready = self.command is not None and fresh(time.monotonic(),self.command[1],.2)
        self.armed = req.data and ready and not self.failed
        res.success = not req.data or self.armed
        res.message = 'ARMED' if self.armed else 'DISARMED; fresh input required; SDK faults require restart'
        return res

    def tick(self):
        out = TwistStamped()
        out.header.frame_id = 'base_link'
        out.header.stamp = self.get_clock().now().to_msg()
        if self.count_publishers('/cmd_vel_safe') != 1 or self.command is None or not fresh(time.monotonic(), self.command[1], .2) or not self.valid(self.command[0]):
            self.armed = False
        if self.armed: out.twist = self.command[0].twist
        self.pub.publish(out)
        if self.client and not self.failed:
            try:
                code = self.client.SetVelocity(out.twist.linear.x,0.,out.twist.angular.z,.2)
                if code != 0: raise RuntimeError(f'SetVelocity returned {code}')
            except Exception as exc:
                self.armed = False
                self.failed = True
                self.get_logger().error(f'SDK fault: {exc}; attempting zero velocity')
                try: self.client.SetVelocity(0.,0.,0.,.2)
                except Exception: pass

def main():
    rclpy.init()
    node = Bridge()
    try: rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException): pass
    finally:
        if node.client:
            try: node.client.SetVelocity(0.,0.,0.,.2)
            except Exception: pass
        node.destroy_node()
        rclpy.try_shutdown()
