#!/usr/bin/env python3
import os
from runtime import ROOT,cli,environment

def main():
    os.chdir(ROOT/'ros2_ws')
    os.execve('/usr/bin/python3',['/usr/bin/python3','-c',
        'from colcon_core.command import main; raise SystemExit(main())','build','--symlink-install'],environment(workspace=False))

if __name__=='__main__': cli(main)
