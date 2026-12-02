import json
import time
import unittest
import numpy as np
import rclpy
from rclpy.parameter import Parameter
from std_msgs.msg import String
from r1_hand_gesture.viewer import GestureViewer

class ViewerTests(unittest.TestCase):
    def setUp(self):
        rclpy.init();self.n=GestureViewer(parameter_overrides=[Parameter('view',value=False)])
    def tearDown(self): self.n.destroy_node();rclpy.try_shutdown()
    def image(self,colour):
        image=np.full((240,320,3),colour,np.uint8)
        msg=self.n.cv.cv2_to_imgmsg(image,'bgr8');msg.header.frame_id='camera_color_optical_frame'
        msg.header.stamp=self.n.get_clock().now().to_msg();self.n.on_image(msg)
        return msg
    def result(self,msg):
        return {'header':{'frame_id':msg.header.frame_id,'stamp':{'sec':msg.header.stamp.sec,'nanosec':msg.header.stamp.nanosec}},
            'gesture':'Victory','confidence':.9,'status':'TRACKING','hands':[
                {'gesture':'Victory','score':.9,'handedness':'Right',
                 'landmarks':[{'x':.2+i*.01,'y':.3+i*.01,'z':0.} for i in range(21)]}]}
    def test_two_subscriptions_and_matching_frame_overlay(self):
        old=self.image(70);self.image(140)
        self.n.on_result(String(data=json.dumps(self.result(old))))
        frame,label=self.n.compose()
        self.assertIn('Victory',label)
        self.assertTrue(np.all(frame[-1,-1]==70)) # correct cached source image, not newer image
        self.assertEqual({x.topic_name for x in self.n.subscriptions},{'/camera/color/image_raw','/hand_gesture/result'})
    def test_stale_unknown_and_invalid_json_do_not_reuse_old_gesture(self):
        msg=self.image(100);self.n.on_result(String(data=json.dumps(self.result(msg))))
        self.n.result_time=time.monotonic()-1.
        _,label=self.n.compose();self.assertEqual(label,'GESTURE RESULT STALE')
        self.n.on_result(String(data='bad JSON'))
        _,label=self.n.compose();self.assertEqual(label,'INVALID GESTURE RESULT')
        payload=self.result(msg);payload['hands']=[];payload['gesture']='No_Hand';payload['status']='NO_HAND';payload['confidence']=0.
        self.n.on_result(String(data=json.dumps(payload)))
        _,label=self.n.compose();self.assertIn('No_Hand',label)
    def test_unmatched_result_does_not_draw_on_wrong_frame(self):
        msg=self.image(80);payload=self.result(msg)
        payload['header']['stamp']['nanosec']+=1
        self.n.on_result(String(data=json.dumps(payload)))
        _,label=self.n.compose();self.assertEqual(label,'WAITING FOR MATCHING CAMERA FRAME')

if __name__=='__main__': unittest.main()
