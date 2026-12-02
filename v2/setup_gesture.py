#!/usr/bin/env python3
"""Install isolated MediaPipe and download the official pretrained model."""
import hashlib
import os
import subprocess
import urllib.request
from runtime import ROOT,cli

MODEL_URL='https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/1/gesture_recognizer.task'
MODEL_SHA256='97952348cf6a6a4915c2ea1496b4b37ebabc50cbbf80571435643c455f2b0482'

def main():
    env=os.environ.copy();env['PYTHONNOUSERSITE']='1'
    target=ROOT/'.venv-gesture'
    subprocess.run(['/usr/bin/python3','-m','venv','--system-site-packages',str(target)],check=True,env=env)
    subprocess.run([str(target/'bin/python'),'-m','pip','install','--no-deps','-r',str(ROOT/'requirements-gesture.txt')],check=True,env=env)
    # Remove a pip OpenCV if an older setup installed it; use the ROS-compatible system build.
    subprocess.run([str(target/'bin/python'),'-m','pip','uninstall','-y','opencv-contrib-python'],check=True,env=env)
    model=ROOT/'models/gesture_recognizer.task';model.parent.mkdir(exist_ok=True)
    if not model.is_file() or hashlib.sha256(model.read_bytes()).hexdigest()!=MODEL_SHA256:
        with urllib.request.urlopen(MODEL_URL,timeout=60) as stream: data=stream.read()
        if hashlib.sha256(data).hexdigest()!=MODEL_SHA256: raise RuntimeError('Model checksum mismatch')
        temporary=model.with_suffix('.part');temporary.write_bytes(data);temporary.replace(model)
    print('Gesture dependencies/model ready. Rebuild: python3 v2/build.py')

if __name__=='__main__': cli(main)
