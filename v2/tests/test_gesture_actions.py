import json
import time
import unittest
from unittest.mock import patch
from concurrent.futures import wait
from rclpy.parameter import Parameter
import rclpy
from std_msgs.msg import String
from r1_hand_gesture.action_node import GestureActions
from r1_hand_gesture.node import GestureNode
from test_gesture import Backend

class Transport:
    def __init__(self): self.calls=[];self.mode=811;self.code=0;self.actions={18:'high_five',99:'release_arm'}
    def available(self): return self.actions
    def fsm(self): return self.mode
    def execute(self,action): self.calls.append(action);return self.code

class Capture:
    def __init__(self): self.messages=[]
    def publish(self,msg): self.messages.append(msg)

class ActionTests(unittest.TestCase):
    def setUp(self):
        rclpy.init();self.transport=Transport()
        self.node=GestureActions(transport=self.transport,parameter_overrides=[Parameter('dry_run',value=False)])
        self.node.get_publishers_info_by_topic=lambda topic:[]
    def tearDown(self): self.node.destroy_node();rclpy.try_shutdown()
    def payload(self):
        now=self.node.get_clock().now().to_msg()
        return {'header':{'frame_id':'camera_color_optical_frame','stamp':{'sec':now.sec,'nanosec':now.nanosec}},
            'status':'TRACKING','gesture':'Thumb_Up','confidence':.9,'hands':[{}]}
    def request(self,uid='one'):
        p=self.payload();self.node.on_result(String(data=json.dumps(p)))
        return dict(p,request_id=uid,preset=0,action_id=18,pressed_at=self.node.get_clock().now().nanoseconds*1e-9)
    def finish(self):
        end=time.monotonic()+2
        while self.node.future is not None and not self.node.future.done() and time.monotonic()<end: time.sleep(.005)
        self.node.poll()
    def test_only_request_executes_once_and_cooldown_drops_not_queues(self):
        request=self.request()
        self.assertEqual(self.transport.calls,[]) # gestures alone never execute
        message=String(data=json.dumps(request));self.node.on_request(message);self.finish()
        self.assertEqual(self.transport.calls,[18])
        self.node.on_request(message)
        self.node.on_request(String(data=json.dumps(self.request('second'))))
        self.assertEqual(self.transport.calls,[18]);self.assertIsNone(self.node.future)
    def test_stale_mismatch_unmapped_fsm_and_advertised_ids_block(self):
        request=self.request();request['pressed_at']-=2
        self.node.on_request(String(data=json.dumps(request)));self.assertIsNone(self.node.future)
        request=self.request('badmap');request['action_id']=11
        self.node.on_request(String(data=json.dumps(request)));self.assertIsNone(self.node.future)
        self.transport.mode=4
        self.node.on_request(String(data=json.dumps(self.request('mode'))));self.finish()
        self.assertEqual(self.transport.calls,[])
        self.node.ready_at=0.;self.node.failed=False;self.node.fsm_waiting=False;self.transport.mode=811;self.transport.actions={}
        self.node.on_request(String(data=json.dumps(self.request('unavailable'))));self.finish()
        self.assertEqual(self.transport.calls,[])
    def test_follow_active_and_dry_run_do_not_execute(self):
        self.node.get_publishers_info_by_topic=lambda topic:[object()]
        self.node.on_request(String(data=json.dumps(self.request())));self.assertIsNone(self.node.future)
        self.node.get_publishers_info_by_topic=lambda topic:[]
        self.node.set_parameters([Parameter('dry_run',value=True)])
        self.node.on_request(String(data=json.dumps(self.request('preview'))));self.finish()
        self.assertEqual(self.transport.calls,[]);self.assertIn('DRY RUN',self.node.last_status)
    def test_rpc_error_is_not_success_and_is_not_retried(self):
        self.transport.code=127
        self.node.on_request(String(data=json.dumps(self.request())));self.finish()
        self.assertEqual(self.transport.calls,[18])
        self.assertIn('ERROR',self.node.last_status)
        self.node.poll();self.assertEqual(self.transport.calls,[18])
        self.assertTrue(self.node.failed)
    def test_execute_timeout_does_not_retry_or_latch_and_new_request_after_cooldown(self):
        self.transport.code=3104
        self.node.on_request(String(data=json.dumps(self.request('timeout'))));self.finish()
        self.assertEqual(self.transport.calls,[18])
        self.assertIn('UNCONFIRMED',self.node.last_status)
        self.assertFalse(self.node.failed)
        self.node.on_request(String(data=json.dumps(self.request('busy'))))
        self.assertEqual(self.transport.calls,[18])
        self.node.ready_at=time.monotonic()-.1;self.node.poll()
        self.assertTrue(self.node.last_status.startswith('READY'))
        self.node.poll();self.assertEqual(self.transport.calls,[18])
        self.transport.code=0
        self.node.on_request(String(data=json.dumps(self.request('new_episode'))));self.finish()
        self.assertEqual(self.transport.calls,[18,18])
        self.assertIn('ACCEPTED',self.node.last_status)

    def test_fsm_rechecks_and_recovers_without_replaying_old_request(self):
        self.transport.mode=4
        self.node.on_request(String(data=json.dumps(self.request('wrong_mode'))));self.finish()
        self.assertFalse(self.node.failed);self.assertTrue(self.node.fsm_waiting)
        self.assertIn('WAITING_FSM',self.node.last_status)
        self.assertEqual(self.transport.calls,[])
        def refresh():
            self.node.next_fsm_check=0.;self.node.poll()
            pending=self.node.fsm_future
            done,_=wait([pending],timeout=2);self.assertIn(pending,done);self.node.poll()
        refresh()
        self.assertTrue(self.node.fsm_waiting)
        self.assertIn('FSM=4',self.node.last_status)
        self.transport.fsm=lambda: (_ for _ in ()).throw(RuntimeError('Get FSM code=3104'))
        refresh()
        self.assertTrue(self.node.fsm_waiting);self.assertFalse(self.node.failed)
        self.transport.fsm=lambda:811
        refresh()
        self.assertFalse(self.node.fsm_waiting);self.assertTrue(self.node.last_status.startswith('READY'))
        self.assertEqual(self.transport.calls,[]) # Never replay discarded gesture.
        self.node.on_request(String(data=json.dumps(self.request('fresh_episode'))));self.finish()
        self.assertEqual(self.transport.calls,[18])

    def test_old_gesture_blocks_even_with_a_new_space_timestamp(self):
        request=self.request();request['header']['stamp']['sec']-=1
        self.node.on_result(String(data=json.dumps(request)))
        self.node.on_request(String(data=json.dumps(request)))
        self.assertEqual(self.transport.calls,[]);self.assertIsNone(self.node.future)
    def test_all_user_actions_are_reachable(self):
        requested={11,12,13,15,17,18,19,22,23,24,25,26,27,28,29,30,31,33,34,35,36,99}
        assigned={a for bank in self.node.presets for a in bank['mapping'].values()}
        self.assertEqual(assigned,requested)

class SpaceKeyTests(unittest.TestCase):
    def test_space_requires_fresh_stable_gesture_and_debounces_held_key(self):
        rclpy.init();node=GestureNode(backend=Backend(),parameter_overrides=[Parameter('actions_enabled',value=True)])
        capture=Capture();node.action_request_pub=capture
        try:
            self.assertFalse(node.trigger_action())
            stamp=node.get_clock().now().to_msg()
            header=type('Header',(),{'frame_id':'camera_color_optical_frame','stamp':stamp})()
            node.current=True
            node.publish([{}],'Thumb_Up',.9,'TRACKING',header)
            node.action_stable_since=time.monotonic()-.5;node.last_space=-100.
            self.assertTrue(node.trigger_action())
            request=json.loads(capture.messages[-1].data)
            self.assertEqual(request['action_id'],18)
            self.assertFalse(node.trigger_action());self.assertEqual(len(capture.messages),1)
            node.current=False;node.last_space=-100.
            self.assertFalse(node.trigger_action())
        finally: node.destroy_node();rclpy.try_shutdown()

if __name__=='__main__': unittest.main()
