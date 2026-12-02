"""Native ros2 run entry point, re-executed in the isolated MediaPipe environment."""
import os
from pathlib import Path
import sys


def main():
    override=os.environ.get('R1_GESTURE_PYTHON')
    candidates=[Path(override)] if override else [parent/'.venv-gesture/bin/python' for parent in Path(__file__).resolve().parents]
    python=next((p for p in candidates if p.is_file()),None)
    if python is None:
        raise SystemExit('MediaPipe environment missing. Run: python3 v2/setup_gesture.py')
    env=os.environ.copy();env['PYTHONNOUSERSITE']='1'
    os.execve(str(python),[str(python),'-m','r1_hand_gesture.node',*sys.argv[1:]],env)

if __name__=='__main__': main()
