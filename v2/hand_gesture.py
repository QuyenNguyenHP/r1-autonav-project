#!/usr/bin/env python3
"""Run the hand gesture ROS2 subscriber using the existing camera topic."""
import argparse
from runtime import ROOT,cli,execute

def main(with_actions=False):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--no-view',action='store_true')
    p.add_argument('--topic',default='/camera/color/image_raw')
    p.add_argument('--score',default=.6,type=float)
    p.add_argument('--num-hands',default=2,type=int)
    p.add_argument('--max-fps',default=30.,type=float)
    if with_actions:
        p.add_argument('--hardware',action='store_true',help='Send real arm actions; auto mode is default, dry run without this flag')
        p.add_argument('--manual',action='store_true',help='Use Space trigger instead of automatic recognition')
        p.add_argument('--stable-time',default=.7,type=float)
        p.add_argument('--interface',default='enp4s0')
        p.add_argument('--mapping',default=str(ROOT/'config/gesture_actions.json'))
        p.add_argument('--cooldown',default=8.,type=float)
        p.add_argument('--rpc-timeout',default=10.,type=float,help='Arm RPC reply timeout in seconds')
    args=p.parse_args()
    if with_actions:
        if args.hardware and args.no_view and args.manual: p.error('Hardware Space actions require the main gesture window; remove --no-view')
        from pathlib import Path
        execute(['-c','from ros2cli.cli import main; raise SystemExit(main())','launch','r1_hand_gesture','gesture_actions.launch.py',
            f'mapping_path:={Path(args.mapping).resolve()}',f'interface:={args.interface}',f'dry_run:={str(not args.hardware).lower()}',
            f'auto_actions:={str(not args.manual).lower()}',f'stable_time:={args.stable_time}',f'cooldown:={args.cooldown}',f'rpc_timeout:={args.rpc_timeout}',f'view:={str(not args.no_view).lower()}',f'image_topic:={args.topic}',
            f'score_threshold:={args.score}',f'num_hands:={args.num_hands}',f'max_fps:={args.max_fps}'])
        return
    execute(['-m','r1_hand_gesture.bootstrap','--ros-args','-p',f'view:={str(not args.no_view).lower()}',
        '-p',f'image_topic:={args.topic}','-p',f'score_threshold:={args.score}',
        '-p',f'num_hands:={args.num_hands}','-p',f'max_fps:={args.max_fps}'])

if __name__=='__main__': cli(main)
