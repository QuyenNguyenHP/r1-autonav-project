#!/usr/bin/env python3
"""Start camera-relative marker detection only; no robot control."""
import argparse
import math
import subprocess
from runtime import ROOT,cli,execute,environment

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--color-profile',default='640x480x30',help='RealSense colour WIDTHxHEIGHTxFPS')
    p.add_argument('--marker-size',type=float,default=.036,help='Measured outer black square side in metres')
    p.add_argument('--marker-id',type=int,default=0)
    p.add_argument('--dictionary',default='DICT_4X4_50')
    p.add_argument('--no-camera',action='store_true',help='Use a camera driver already running')
    p.add_argument('--no-view',action='store_true',help='Publish topics without an OpenCV window')
    p.add_argument('--image-topic',default='/camera/color/image_raw')
    p.add_argument('--info-topic',default='/camera/color/camera_info')
    args=p.parse_args()
    if not math.isfinite(args.marker_size) or args.marker_size<=0: p.error('marker-size phải dương, đơn vị mét')
    if not (ROOT/'ros2_ws/install/r1_marker_camera/share/r1_marker_camera/package.dsv').exists():
        print('Build v2 lần đầu...',flush=True)
        subprocess.run(['/usr/bin/python3',str(ROOT/'build.py')],check=True,env=environment(workspace=False))
    print('V2: CAMERA-RELATIVE POSE ONLY; không kết nối SDK hoặc gửi lệnh robot.',flush=True)
    execute(['-c','from ros2cli.cli import main; raise SystemExit(main())','launch','r1_marker_camera','camera_marker.launch.py',
        f'color_profile:={args.color_profile}',f'marker_size:={args.marker_size}',f'marker_id:={args.marker_id}',f'dictionary:={args.dictionary}',
        f'start_camera:={str(not args.no_camera).lower()}',f'view:={str(not args.no_view).lower()}',
        f'image_topic:={args.image_topic}',f'info_topic:={args.info_topic}'])

if __name__=='__main__': cli(main)
