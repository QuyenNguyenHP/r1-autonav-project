#!/usr/bin/env python3
"""Start marker detection + forward control, without starting camera or gestures."""
import argparse
from runtime import cli,execute

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--interface',default='enp4s0')
    p.add_argument('--marker-size',default=.036,type=float)
    p.add_argument('--marker-id',default=0,type=int)
    p.add_argument('--speed',default=.5,type=float,help='m/s, keyboard-script default')
    p.add_argument('--duration',default=1.,type=float)
    p.add_argument('--threshold',default=.5,type=float)
    p.add_argument('--rest',default=.5,type=float)
    p.add_argument('--hardware',action='store_true')
    p.add_argument('--allow-code-127',action='store_true')
    p.add_argument('--no-view',action='store_true')
    args=p.parse_args()
    print('FOLLOW: '+('HARDWARE - automatic forward commands when marker qualifies' if args.hardware else 'DRY RUN - no robot commands'),flush=True)
    execute(['-c','from ros2cli.cli import main; raise SystemExit(main())','launch','r1_marker_camera','follow.launch.py',
        f'interface:={args.interface}',f'marker_size:={args.marker_size}',f'marker_id:={args.marker_id}',
        f'view:={str(not args.no_view).lower()}',f'speed:={args.speed}',f'duration:={args.duration}',
        f'threshold:={args.threshold}',f'rest:={args.rest}',f'dry_run:={str(not args.hardware).lower()}',
        f'allow_code_127:={str(args.allow_code_127).lower()}'])

if __name__=='__main__': cli(main)
