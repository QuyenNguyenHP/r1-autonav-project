from pathlib import Path
import os
from glob import glob
from setuptools import setup
mapping=Path(__file__).resolve().parents[3]/'config/gesture_actions.json'
model=Path(__file__).resolve().parents[3]/'models/gesture_recognizer.task'
setup(name='r1_hand_gesture',version='0.1.0',packages=['r1_hand_gesture'],
 data_files=[('share/ament_index/resource_index/packages',['resource/r1_hand_gesture']),
 ('share/r1_hand_gesture',['package.xml']),('share/r1_hand_gesture/launch',glob('launch/*.launch.py')),
 ('share/r1_hand_gesture/config',[os.path.relpath(mapping,Path(__file__).resolve().parent)]),
 ('share/r1_hand_gesture/models',[os.path.relpath(model, Path(__file__).resolve().parent)] if model.is_file() else [])],
 install_requires=['setuptools'],entry_points={'console_scripts':['gesture_actions = r1_hand_gesture.action_bootstrap:main','gesture_viewer = r1_hand_gesture.viewer:main','gesture_recognizer = r1_hand_gesture.bootstrap:main']})
