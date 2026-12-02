#!/usr/bin/env python3
"""ROS2 subscriber -> timed forward request. Default speed 0.5m/s, duration1s, matching keyboard control."""
import argparse
import os
from pathlib import Path
from runtime import ROOT,cli,execute,environment

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--interface',default='enp4s0')
    speeds=p.add_mutually_exclusive_group()
    speeds.add_argument('--speed',type=float,default=.5,help='Forward speed in m/s, default 0.5 (keyboard script)')
    speeds.add_argument('--speed-mm-s',type=float,help='Alternative explicit unit: mm/s')
    p.add_argument('--duration',type=float,default=1.)
    p.add_argument('--threshold',type=float,default=.5)
    p.add_argument('--rest',type=float,default=.5)
    p.add_argument('--hardware',action='store_true',help='Actually send SDK velocity commands; default is dry run')
    p.add_argument('--allow-code-127',action='store_true',help='Operator-verified compatibility only; 127 does not confirm movement or stop')
    args=p.parse_args()
    speed=args.speed if args.speed_mm_s is None else args.speed_mm_s/1000.
    arguments=['-m','r1_marker_camera.forward','--ros-args','-p',f'interface:={args.interface}',
        '-p',f'speed_mps:={speed}', '-p',f'duration:={args.duration}',
        '-p',f'threshold:={args.threshold}','-p',f'rest:={args.rest}',
        '-p',f'dry_run:={str(not args.hardware).lower()}',
        '-p',f'allow_code_127:={str(args.allow_code_127).lower()}']
    if not args.hardware: return execute(arguments)
    sdk=Path(os.environ.get('R1_SDK_PATH','/home/daikai/unitree_sdk2_python'))
    if not (sdk/'unitree_sdk2py').is_dir(): raise RuntimeError('Thiếu SDK; đặt R1_SDK_PATH')
    python=ROOT/'.venv-sdk/bin/python'
    if not python.exists(): raise RuntimeError('Chạy trước: python3 v2/setup_sdk.py')
    env=environment();env['PYTHONPATH']=str(sdk)+os.pathsep+env.get('PYTHONPATH','')
    env.setdefault('CYCLONEDDS_HOME','/home/daikai/cyclonedds/install')
    os.execve(str(python),[str(python),*arguments],env)

if __name__=='__main__': cli(main)
