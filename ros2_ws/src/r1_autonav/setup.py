from setuptools import setup
from glob import glob
setup(name='r1_autonav', version='0.1.0', packages=['r1_autonav'], data_files=[('share/ament_index/resource_index/packages',['resource/r1_autonav']),('share/r1_autonav',['package.xml']),('share/r1_autonav/launch',glob('launch/*')),('share/r1_autonav/config',glob('config/*'))], install_requires=['setuptools'], entry_points={'console_scripts':['perception = r1_autonav.perception:main','control = r1_autonav.control:main','bridge = r1_autonav.bridge:main']})
