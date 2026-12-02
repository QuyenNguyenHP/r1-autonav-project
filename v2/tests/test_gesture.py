import json
import time
import unittest
from types import SimpleNamespace as S
import numpy as np
import rclpy
from r1_hand_gesture.node import GestureNode
from r1_hand_gesture.results import serialize_result


def result(label='Thumb_Up',score=.9):
    return S(hand_landmarks=[[S(x=.1+i*.01,y=.2+i*.01,z=0.) for i in range(21)]],
        gestures=[[S(category_name=label,score=score)]],handedness=[[S(category_name='Right',score=.95)]])

class Backend:
    def __init__(self): self.result=result();self.calls=[];self.closed=False
    def recognize(self,rgb,stamp): self.calls.append((rgb,stamp));return self.result
    def close(self): self.closed=True

class Capture:
    def __init__(self): self.messages=[]
    def publish(self,msg): self.messages.append(msg)

class GestureTests(unittest.TestCase):
    def setUp(self):
        rclpy.init();self.backend=Backend();self.node=GestureNode(backend=self.backend)
        self.capture={key:Capture() for key in self.node.publishers_by_name}
        self.node.publishers_by_name=self.capture
    def tearDown(self): self.node.destroy_node();rclpy.try_shutdown()
    def frame(self):
        image=np.zeros((240,320,3),np.uint8);image[:,:,2]=255
        msg=self.node.cv.cv2_to_imgmsg(image,'bgr8')
        msg.header.frame_id='camera_color_optical_frame';msg.header.stamp=self.node.get_clock().now().to_msg()
        return msg
    def payload(self): return json.loads(self.capture['result'].messages[-1].data)
    def test_rgb_conversion_topics_header_and_landmarks(self):
        self.node.on_image(self.frame());self.node.process()
        self.assertEqual(self.backend.calls[-1][0][0,0].tolist(),[255,0,0])
        p=self.payload();self.assertEqual(p['gesture'],'Thumb_Up')
        self.assertEqual(len(p['hands'][0]['landmarks']),21)
        self.assertEqual(p['header']['frame_id'],'camera_color_optical_frame')
        self.assertTrue(self.capture['visible'].messages[-1].data)
        subscriptions={s.topic_name for s in self.node.subscriptions}
        self.assertEqual(subscriptions,{'/camera/color/image_raw'})
    def test_none_no_hand_and_stale_clear_previous_gesture(self):
        self.node.on_image(self.frame());self.node.process()
        self.backend.result=result('Unknown',.9)
        self.node.on_image(self.frame());self.node.process()
        self.assertEqual(self.payload()['gesture'],'None')
        self.assertTrue(self.capture['visible'].messages[-1].data)
        self.backend.result=S(hand_landmarks=[],gestures=[],handedness=[])
        self.node.on_image(self.frame());self.node.process()
        self.assertEqual(self.payload()['gesture'],'No_Hand')
        self.node.last_result_time=time.monotonic()-1.;self.node.tick()
        self.assertEqual(self.payload()['status'],'STALE_CAMERA')
        self.assertFalse(self.capture['visible'].messages[-1].data)
    def test_stale_input_does_not_infer_and_timestamp_increases(self):
        old=self.frame();old.header.stamp.sec-=1
        self.node.on_image(old);self.node.process();self.assertEqual(len(self.backend.calls),0)
        self.node.on_image(self.frame());self.node.process()
        first=self.backend.calls[-1][1]
        self.node.on_image(self.frame());self.node.process()
        self.assertGreater(self.backend.calls[-1][1],first)
    def test_low_confidence_and_two_hands(self):
        low=result('Victory',.2)
        hands,label,score=serialize_result(low,.6)
        self.assertEqual(label,'None');self.assertEqual(score,0.)
        high=result('ILoveYou',.95)
        low.hand_landmarks+=high.hand_landmarks;low.gestures+=high.gestures;low.handedness+=high.handedness
        hands,label,score=serialize_result(low,.6)
        self.assertEqual(len(hands),2);self.assertEqual(label,'ILoveYou')

if __name__=='__main__': unittest.main()
