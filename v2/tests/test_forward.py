import unittest
from unittest.mock import patch
import rclpy
from rclpy.parameter import Parameter
from std_msgs.msg import Float32,Bool
from r1_marker_camera.forward import MarkerForward

class SDK:
    def __init__(self,mode=811,code=0): self.calls=[];self.mode=mode;self.code=code
    def _Call(self,api,data): return 0,'{"data":'+str(self.mode)+'}'
    def SetVelocity(self,*args): self.calls.append(args);return self.code

class ForwardTests(unittest.TestCase):
    def setUp(self):
        rclpy.init();self.sdk=SDK();self.n=MarkerForward(client=self.sdk)
    def tearDown(self): self.n.destroy_node();rclpy.try_shutdown()
    def feed(self,distance=1.,visible=True):
        self.n.on_distance(Float32(data=distance));self.n.on_visible(Bool(data=visible))
    def test_one_command_one_second_stop_new_measurement_then_repeat(self):
        with patch('r1_marker_camera.forward.time.monotonic',return_value=10.) as clock:
            self.feed();self.n.tick()
            self.assertEqual(self.sdk.calls,[(.5,0.,0.,1)])
            clock.return_value=10.4;self.feed();self.n.tick()
            self.assertEqual(len(self.sdk.calls),1)
            clock.return_value=11.;self.feed();self.n.tick()
            self.assertEqual(self.sdk.calls[-1],(0.,0.,0.,1));self.assertFalse(self.n.moving)
            clock.return_value=11.5;self.n.tick();self.assertEqual(len(self.sdk.calls),2)
            self.feed();self.n.tick();self.assertEqual(self.sdk.calls[-1],(.5,0.,0.,1))
    def test_loss_stale_or_threshold_stops_early(self):
        with patch('r1_marker_camera.forward.time.monotonic',return_value=10.) as clock:
            self.feed();self.n.tick()
            clock.return_value=10.1;self.feed(.5);self.n.tick()
            self.assertEqual(self.sdk.calls[-1],(0.,0.,0.,1));self.assertFalse(self.n.moving)
            clock.return_value=11.;self.feed();self.n.tick()
            clock.return_value=11.1;self.n.on_visible(Bool(data=False));self.n.tick()
            self.assertFalse(self.n.moving)
            clock.return_value=12.;self.feed();self.n.tick()
            clock.return_value=12.6;self.n.tick();self.assertFalse(self.n.moving)
    def test_invalid_distance_and_wrong_fsm_do_not_move(self):
        for distance in (float('nan'),float('inf'),-.1,.4,.5):
            self.feed(distance);self.n.tick()
        self.assertEqual(self.sdk.calls,[])
        self.sdk.mode=4;self.feed();self.n.tick()
        self.assertIsNotNone(self.n.fault);self.assertEqual(self.sdk.calls,[])
    def test_unknown_sdk_code_faults_and_attempts_zero(self):
        self.sdk.code=127;self.feed();self.n.tick()
        self.assertIsNotNone(self.n.fault);self.assertEqual(len(self.sdk.calls),2)
        self.assertEqual(self.sdk.calls[-1],(0.,0.,0.,1))
        self.n.tick();self.assertEqual(len(self.sdk.calls),2)
    def test_custom_duration_speed_and_shutdown(self):
        # Fresh node reads parameters at construction.
        self.n.destroy_node()
        self.n=MarkerForward(client=self.sdk,parameter_overrides=[
            Parameter('speed_mps',value=.001),Parameter('duration',value=2.)])
        self.feed();self.n.tick()
        self.assertEqual(self.sdk.calls[-1],(.001,0.,0.,2))
        self.n.shutdown_motion();self.assertEqual(self.sdk.calls[-1],(0.,0.,0.,2))

if __name__=='__main__': unittest.main()
