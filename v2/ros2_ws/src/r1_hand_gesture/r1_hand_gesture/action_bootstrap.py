"""Isolated SDK interpreter for the optional arm-action subscriber."""
import os
from pathlib import Path
import sys

def main():
    python=next((parent/'.venv-sdk/bin/python' for parent in Path(__file__).resolve().parents
        if (parent/'.venv-sdk/bin/python').is_file()),None)
    if python is None: raise SystemExit('Run: python3 v2/setup_sdk.py')
    env=os.environ.copy();env['PYTHONNOUSERSITE']='1'
    sdk=Path(env.get('R1_SDK_PATH','/home/daikai/unitree_sdk2_python'))
    env['PYTHONPATH']=str(sdk)+os.pathsep+env.get('PYTHONPATH','')
    env.setdefault('CYCLONEDDS_HOME','/home/daikai/cyclonedds/install')
    os.execve(str(python),[str(python),'-m','r1_hand_gesture.action_node',*sys.argv[1:]],env)

if __name__=='__main__': main()
