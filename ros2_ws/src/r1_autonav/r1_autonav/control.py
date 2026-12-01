import math
import time
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import PoseStamped, TwistStamped
from std_msgs.msg import Float32, String
from std_srvs.srv import SetBool
from .core import velocity, fresh, ramp

class Control(Node):
    def __init__(self):
        super().__init__('control')
        self.declare_parameter('target_distance', 1.5)
        self.enabled = False
        self.pose = None
        self.depth = None
        self.last = (0., 0.)
        self.pub = self.create_publisher(TwistStamped, '/cmd_vel_safe', 1)
        self.status = self.create_publisher(String, '/autonav/status', 1)
        self.create_subscription(PoseStamped, '/target/pose', self.on_pose, 1)
        self.create_subscription(Float32, '/obstacle/distance', self.on_depth, 1)
        self.create_service(SetBool, '/autonav/enable', self.enable)
        self.create_timer(.05, self.tick)

    def on_pose(self, msg):
        if msg.header.frame_id == 'base_link':
            self.pose = (msg, time.monotonic())

    def on_depth(self, msg):
        self.depth = (msg.data, time.monotonic())

    def fault(self):
        now = time.monotonic()
        if self.pose is None or not fresh(now, self.pose[1], .3):
            return 'target missing or stale'
        msg = self.pose[0]
        stamp = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        if not fresh(self.get_clock().now().nanoseconds*1e-9, stamp, .3):
            return 'target timestamp stale'
        p = msg.pose.position
        if not all(map(math.isfinite, (p.x,p.y,p.z))) or p.x <= 0 or math.hypot(p.x,p.y) < .8:
            return 'target invalid or too close'
        if self.depth is None or not fresh(now, self.depth[1], .3):
            return 'depth missing or stale'
        if not math.isfinite(self.depth[0]) or self.depth[0] < .8:
            return 'obstacle or invalid depth'
        return ''

    def enable(self, req, res):
        reason = self.fault()
        self.enabled = req.data and not reason
        self.last = (0., 0.)
        res.success = not req.data or self.enabled
        res.message = reason if req.data and reason else ('ENABLED' if self.enabled else 'IDLE')
        return res

    def tick(self):
        reason = self.fault()
        if reason:
            self.enabled = False
        desired = (0., 0.)
        if self.enabled:
            p = self.pose[0].pose.position
            desired = velocity(p.x,p.y,self.get_parameter('target_distance').value)
            desired = tuple(ramp(a,b,r,.05) for a,b,r in zip(self.last,desired,(.2,.4)))
        self.last = desired
        msg = TwistStamped()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = 'base_link'
        msg.twist.linear.x, msg.twist.angular.z = desired
        self.pub.publish(msg)
        self.status.publish(String(data=('ENABLED' if self.enabled else 'IDLE: '+reason)))

def main():
    rclpy.init()
    node = Control()
    try: rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException): pass
    finally: node.destroy_node(); rclpy.try_shutdown()
