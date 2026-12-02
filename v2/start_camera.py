#!/usr/bin/env python3
"""Start only the RealSense ROS camera publisher."""
import argparse
from runtime import cli,execute

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--color-profile',default='640x480x30')
    args=p.parse_args()
    execute(['-c','from ros2cli.cli import main; raise SystemExit(main())',
        'launch','r1_marker_camera','camera.launch.py',f'color_profile:={args.color_profile}'])

if __name__=='__main__': cli(main)
