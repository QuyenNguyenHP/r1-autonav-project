from setuptools import setup
from glob import glob
setup(name='r1_marker_camera',version='0.1.0',packages=['r1_marker_camera'],
 data_files=[('share/ament_index/resource_index/packages',['resource/r1_marker_camera']),
 ('share/r1_marker_camera',['package.xml']),('share/r1_marker_camera/launch',glob('launch/*.launch.py'))],
 install_requires=['setuptools'],entry_points={'console_scripts':['marker_forward = r1_marker_camera.forward_bootstrap:main','video_viewer = r1_marker_camera.video_viewer:main','marker_listener = r1_marker_camera.listener:main','marker_detector = r1_marker_camera.detector:main']})
