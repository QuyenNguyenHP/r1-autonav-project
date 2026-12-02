#!/usr/bin/env python3
"""Subscribe to camera images and display video; the camera driver runs separately."""
import argparse
from runtime import cli,execute


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--topic',default='/camera/color/image_raw')
    args=parser.parse_args()
    execute(['-m','r1_marker_camera.video_viewer','--ros-args','-p',f'image_topic:={args.topic}'])

if __name__=='__main__': cli(main)
