import json
import time
import unittest
import rclpy
from rclpy.parameter import Parameter
from std_msgs.msg import String
from r1_hand_gesture.auto_gate import AutoGestureGate
from r1_hand_gesture.node import GestureNode
from test_gesture import Backend
from test_gesture_actions import Capture

class GateTests(unittest.TestCase):
    def test_stable_once_different_gesture_and_release_rearm(self):
        gate=AutoGestureGate(.7,.7)
        self.assertFalse(gate.update(0,'Thumb_Up',True))
        self.assertFalse(gate.update(.5,'Thumb_Up',True))
        self.assertTrue(gate.update(.71,'Thumb_Up',True))
        for t in (1.,8.,20.): self.assertFalse(gate.update(t,'Thumb_Up',True))
        self.assertFalse(gate.update(21.,'Victory',True))
        self.assertTrue(gate.update(21.71,'Victory',True))
        self.assertFalse(gate.update(22.,None,True,clear=True))
        self.assertFalse(gate.update(22.71,None,True,clear=True))
        self.assertFalse(gate.update(23.,'Victory',True))
        self.assertTrue(gate.update(23.71,'Victory',True))
    def test_stale_or_unknown_does_not_rearm_and_busy_has_no_queue(self):
        gate=AutoGestureGate(.3,.7)
        gate.update(0,'Thumb_Up',True);self.assertTrue(gate.update(.31,'Thumb_Up',True))
        gate.update(1.,None,True);gate.update(3.,None,True)
        self.assertFalse(gate.update(4.,'Thumb_Up',True))
        self.assertFalse(gate.update(5.,'Victory',False))
        self.assertFalse(gate.update(10.,'Victory',False))
        self.assertFalse(gate.update(11.,'Victory',True))
        self.assertTrue(gate.update(11.31,'Victory',True))

class AutoNodeTests(unittest.TestCase):
    def test_recognition_requests_without_space_and_pause_blocks(self):
        rclpy.init();n=GestureNode(backend=Backend(),parameter_overrides=[
            Parameter('actions_enabled',value=True),Parameter('auto_actions',value=True)])
        capture=Capture();n.action_request_pub=capture
        try:
            stamp=n.get_clock().now().to_msg()
            header=type('Header',(),{'frame_id':'camera_color_optical_frame','stamp':stamp})()
            n.current=True;n.publish([{}],'Thumb_Up',.9,'TRACKING',header)
            n.on_action_status(String(data='READY: DRY RUN'));n.auto_tick()
            self.assertEqual(capture.messages,[])
            n.auto_gate.since=time.monotonic()-.8
            n.auto_tick()
            self.assertEqual(len(capture.messages),1)
            p=json.loads(capture.messages[-1].data)
            self.assertEqual(p['action_id'],18);self.assertEqual(p['trigger'],'automatic')
            n.on_action_status(String(data='READY: DRY RUN'));n.auto_tick()
            self.assertEqual(len(capture.messages),1)
            self.assertFalse(n.trigger_action()) # Space never executes in automatic mode
            n.auto_paused=True
            n.publish([{}],'Victory',.9,'TRACKING',header);n.auto_tick()
            self.assertEqual(len(capture.messages),1)
        finally: n.destroy_node();rclpy.try_shutdown()

if __name__=='__main__': unittest.main()
