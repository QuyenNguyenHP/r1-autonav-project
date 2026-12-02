#!/usr/bin/env python3
"""Subscribe ROS camera and gesture JSON topics to display video overlays."""
import argparse
from runtime import cli,execute

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--image-topic',default='/camera/color/image_raw')
    p.add_argument('--gesture-topic',default='/hand_gesture/result')
    args=p.parse_args()
    execute(['-m','r1_hand_gesture.viewer','--ros-args','-p',f'image_topic:={args.image_topic}',
             '-p',f'gesture_topic:={args.gesture_topic}'])

if __name__=='__main__': cli(main)
