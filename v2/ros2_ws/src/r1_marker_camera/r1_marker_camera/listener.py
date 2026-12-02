"""Example independent consumer: reads pose/visibility, never camera hardware."""
import math
import time
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import PoseStamped
from std_msgs.msg import Bool


class MarkerListener(Node):
    def __init__(self):
        super().__init__('marker_listener')
        self.declare_parameter('max_age',.5)
        self.pose=None;self.pose_received=None
        self.visible=False;self.visibility_received=None
        self.create_subscription(PoseStamped,'/marker/pose',self.on_pose,1)
        self.create_subscription(Bool,'/marker/visible',self.on_visible,1)
        self.create_timer(1.,self.report)

    def on_pose(self,msg):
        self.pose=msg;self.pose_received=time.monotonic()

    def on_visible(self,msg):
        self.visible=msg.data;self.visibility_received=time.monotonic()

    def current_pose(self):
        limit=self.get_parameter('max_age').value
        now=time.monotonic()
        if self.pose is None or not self.visible or self.visibility_received is None: return None
        if now-self.pose_received>limit or now-self.visibility_received>limit: return None
        stamp=self.pose.header.stamp.sec+self.pose.header.stamp.nanosec*1e-9
        if not 0<=self.get_clock().now().nanoseconds*1e-9-stamp<=limit: return None
        p=self.pose.pose.position
        if not self.pose.header.frame_id or not all(map(math.isfinite,(p.x,p.y,p.z))): return None
        return self.pose

    def report(self):
        pose=self.current_pose()
        if pose is None:
            self.get_logger().info('No current valid marker pose')
        else:
            p=pose.pose.position
            self.get_logger().info(f'{pose.header.frame_id}: x={p.x:.3f}, y={p.y:.3f}, z={p.z:.3f} m')


def main():
    rclpy.init();node=MarkerListener()
    try: rclpy.spin(node)
    except (KeyboardInterrupt,rclpy.executors.ExternalShutdownException): pass
    finally: node.destroy_node();rclpy.try_shutdown()

if __name__=='__main__': main()
