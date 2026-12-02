"""Gesture-triggered arm actions, isolated from MediaPipe and the GUI thread."""
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import json
import math
import time
import threading
from pathlib import Path
import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from ament_index_python.packages import get_package_share_directory
from .action_config import load_config,fresh_gesture,collect_actions

class WaitingForFSM(RuntimeError):
    """Read-only mode check can recover without restarting or replaying a request."""

class ArmTransport:
    def __init__(self,interface,timeout=10.):
        from unitree_sdk2py.core.channel import ChannelFactoryInitialize
        from unitree_sdk2py.g1.arm.g1_arm_action_client import G1ArmActionClient
        from unitree_sdk2py.r1.loco.r1_loco_client import LocoClient
        ChannelFactoryInitialize(0,interface)
        self.arm=G1ArmActionClient();self.arm.SetTimeout(timeout);self.arm.Init()
        self.loco=LocoClient();self.loco.SetTimeout(1.);self.loco.Init()
    def available(self):
        code,payload=self.arm.GetActionList();actions={}
        if code!=0: raise RuntimeError(f'GetActionList code={code}')
        collect_actions(payload,actions)
        return actions
    def fsm(self):
        code,data=self.loco._Call(7001,'{}')
        if code!=0: raise RuntimeError(f'Get FSM code={code}')
        return int(json.loads(data)['data'])
    def execute(self,action): return self.arm.ExecuteAction(action)

class GestureActions(Node):
    def __init__(self,transport=None,parameter_overrides=None):
        super().__init__('gesture_actions',parameter_overrides=parameter_overrides or [])
        default=str(Path(get_package_share_directory('r1_hand_gesture'))/'config/gesture_actions.json')
        for name,value in [('mapping_path',default),('dry_run',True),('interface','enp4s0'),('cooldown',8.),('rpc_timeout',10.)]: self.declare_parameter(name,value)
        self.cooldown=self.get_parameter('cooldown').value
        self.rpc_timeout=self.get_parameter('rpc_timeout').value
        if not math.isfinite(self.rpc_timeout) or self.rpc_timeout<=0: raise ValueError('rpc_timeout must be positive')
        if not math.isfinite(self.cooldown) or self.cooldown<1: raise ValueError('cooldown must be >=1s')
        self.actions,self.presets=load_config(self.get_parameter('mapping_path').value)
        self.transport=transport;self.latest=None;self.latest_time=None
        self.failed=False
        self.fsm_waiting=False;self.fsm_future=None;self.next_fsm_check=0.
        self.seen=deque(maxlen=256);self.future=None;self.ready_at=0.
        self.closing=threading.Event()
        self.pool=ThreadPoolExecutor(max_workers=1)
        self.status_pub=self.create_publisher(String,'/hand_gesture/action_status',1)
        self.create_subscription(String,'/hand_gesture/result',self.on_result,1)
        self.create_subscription(String,'/hand_gesture/action_request',self.on_request,1)
        self.create_timer(.1,self.poll)
        self.last_status='READY: gesture action requests enabled; '+('DRY RUN' if self.get_parameter('dry_run').value else 'HARDWARE')
        self.init_future=None
        if not self.get_parameter('dry_run').value and self.transport is None:
            self.last_status='CONNECTING: arm service (read-only initialization)'
            self.init_future=self.pool.submit(self.initialize_transport)

    def initialize_transport(self):
        interface=self.get_parameter('interface').value
        if not (Path('/sys/class/net')/interface).is_dir(): raise ValueError('Network interface missing')
        self.transport=ArmTransport(interface,self.rpc_timeout)
        if not self.transport.available(): raise ValueError('Firmware action catalog is empty')
        self.check_fsm()
        return 'READY: hardware arm service connected; FSM811; automatic requests enabled'

    def check_fsm(self):
        try: mode=self.transport.fsm()
        except Exception as exc: raise WaitingForFSM(f'Cannot read FSM: {exc}') from exc
        if mode!=811: raise WaitingForFSM(f'Robot FSM={mode}; waiting for FSM811')

    def wait_for_fsm(self,exc):
        self.fsm_waiting=True;self.next_fsm_check=time.monotonic()+1.
        self.emit(f'WAITING_FSM: {exc}; recheck every 1s; pending action discarded')

    def emit(self,text):
        self.last_status=text;self.status_pub.publish(String(data=text));self.get_logger().info(text)
    def on_result(self,msg):
        try:
            data=json.loads(msg.data)
            if not isinstance(data,dict): raise ValueError('Expected gesture JSON')
            self.latest=data;self.latest_time=time.monotonic()
        except (ValueError,TypeError): self.latest=None
    def validate(self,request):
        now=self.get_clock().now().nanoseconds*1e-9
        if self.latest is None or time.monotonic()-self.latest_time>.5 or not fresh_gesture(self.latest,now): raise ValueError('Gesture missing/stale/low confidence')
        if request.get('gesture')!=self.latest['gesture'] or not fresh_gesture(request,now): raise ValueError('Request does not match current fresh gesture')
        pressed=request.get('triggered_at',request.get('pressed_at'))
        if not isinstance(pressed,(int,float)) or not math.isfinite(pressed) or not 0<=now-pressed<=1.: raise ValueError('Action request stale')
        bank=request.get('preset');action=request.get('action_id')
        if type(bank) is not int or not 0<=bank<len(self.presets): raise ValueError('Invalid preset')
        if type(action) is not int or self.presets[bank]['mapping'].get(request['gesture'])!=action: raise ValueError('Action not mapped to current gesture')
        return action
    def on_request(self,msg):
        try:
            if self.closing.is_set(): raise ValueError('Closing; no new actions')
            if self.init_future is not None: raise ValueError('Arm service is initializing')
            if self.failed: raise ValueError('Action fault latched; restart after diagnosis')
            if self.fsm_waiting: raise ValueError('Waiting for FSM811; mode is rechecked automatically')
            request=json.loads(msg.data);uid=request.get('request_id')
            if not isinstance(uid,str) or not uid or len(uid)>128: raise ValueError('Invalid request ID')
            if uid in self.seen: raise ValueError('Duplicate action request')
            self.seen.append(uid)
            if self.future is not None or time.monotonic()<self.ready_at: raise ValueError('Busy/cooldown; request discarded, not queued')
            action=self.validate(request)
            if self.get_publishers_info_by_topic('/marker_forward/command'): raise ValueError('Stop follow node before arm actions')
            self.emit(f'REQUEST {action}: {self.actions[action]}')
            self.future=self.pool.submit(self.perform,request)
        except (ValueError,TypeError,AttributeError,KeyError) as exc: self.emit('BLOCKED: '+str(exc))
    def perform(self,request):
        action=self.validate(request)
        if self.get_parameter('dry_run').value: return f'DRY RUN: {action} {self.actions[action]}'
        if self.transport is None:
            interface=self.get_parameter('interface').value
            if not (Path('/sys/class/net')/interface).is_dir(): raise ValueError('Network interface missing')
            self.transport=ArmTransport(interface,self.rpc_timeout)
        available=self.transport.available()
        if action not in available: raise ValueError(f'Action {action} not advertised by this firmware')
        self.check_fsm()
        self.validate(request) # Drop requests that aged during SDK discovery/RPC.
        if self.get_publishers_info_by_topic('/marker_forward/command'): raise ValueError('Follow node is active')
        if self.closing.is_set(): raise ValueError('Closed before sending; no action sent')
        code=self.transport.execute(action)
        # SDK RPC_ERR_CLIENT_API_TIMEOUT: the robot may have executed the action.
        # Never retry it. Allow a fresh gesture after cooldown, without claiming success.
        if code==3104:
            return f'UNCONFIRMED {action}: RPC timeout code=3104; no retry; cooldown then new gesture allowed'
        if code!=0: raise RuntimeError(f'ExecuteAction({action}) code={code}; outcome unconfirmed, no retry')
        return f'ACCEPTED {action}: {available[action]} (completion not reported by arm service)'
    def poll(self):
        if self.init_future is not None and self.init_future.done():
            try: self.emit(self.init_future.result())
            except WaitingForFSM as exc: self.wait_for_fsm(exc)
            except Exception as exc:
                self.failed=True;self.emit('ERROR: '+str(exc)+'; restart required')
            self.init_future=None
        if self.future is not None and self.future.done():
            try: self.emit(self.future.result())
            except WaitingForFSM as exc: self.wait_for_fsm(exc)
            except Exception as exc:
                self.failed=True
                self.emit('ERROR: '+str(exc)+'; restart required')
            self.future=None;self.ready_at=0. if self.fsm_waiting else time.monotonic()+self.cooldown
        if self.fsm_future is not None and self.fsm_future.done():
            try:
                self.fsm_future.result()
                self.fsm_waiting=False
                self.emit('READY: FSM811 verified; show a fresh gesture; old requests discarded')
            except WaitingForFSM as exc: self.wait_for_fsm(exc)
            self.fsm_future=None
        if (self.fsm_waiting and not self.failed and self.init_future is None and self.future is None
                and self.fsm_future is None and not self.closing.is_set() and time.monotonic()>=self.next_fsm_check):
            self.fsm_future=self.pool.submit(self.check_fsm)
        if not self.failed and not self.fsm_waiting and self.future is None and self.ready_at>0 and time.monotonic()>=self.ready_at:
            self.ready_at=0.
            self.emit('READY: new gesture episode accepted; previous action completion not reported')
        self.status_pub.publish(String(data=self.last_status))
    def destroy_node(self):
        # No automatic ReleaseArm, mode changes, or extra action on shutdown.
        self.closing.set()
        self.pool.shutdown(wait=True,cancel_futures=True)
        return super().destroy_node()

def main():
    rclpy.init();node=None
    try: node=GestureActions();rclpy.spin(node)
    except (KeyboardInterrupt,rclpy.executors.ExternalShutdownException): pass
    finally:
        if node is not None: node.destroy_node()
        rclpy.try_shutdown()

if __name__=='__main__': main()
