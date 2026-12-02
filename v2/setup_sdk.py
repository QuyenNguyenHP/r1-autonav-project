#!/usr/bin/env python3
"""Install SDK transport in a v2-only environment, leaving system ROS unchanged."""
import os
import subprocess
from runtime import ROOT,cli

def main():
    target=ROOT/'.venv-sdk'
    env=os.environ.copy();env['PYTHONNOUSERSITE']='1'
    env.setdefault('CYCLONEDDS_HOME','/home/daikai/cyclonedds/install')
    subprocess.run(['/usr/bin/python3','-m','venv','--system-site-packages',str(target)],env=env,check=True)
    subprocess.run([str(target/'bin/python'),'-m','pip','install','cyclonedds==0.10.2'],env=env,check=True)

if __name__=='__main__': cli(main)
