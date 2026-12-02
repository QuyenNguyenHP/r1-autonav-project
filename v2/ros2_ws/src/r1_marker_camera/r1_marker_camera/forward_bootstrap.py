"""ROS executable adapter for the optional isolated Unitree SDK environment."""
import os
from pathlib import Path
import sys


def main():
    python=next((parent/'.venv-sdk/bin/python' for parent in Path(__file__).resolve().parents
                 if (parent/'.venv-sdk/bin/python').is_file()),Path('/usr/bin/python3'))
    env=os.environ.copy();env['PYTHONNOUSERSITE']='1'
    sdk=Path(env.get('R1_SDK_PATH','/home/daikai/unitree_sdk2_python'))
    if (sdk/'unitree_sdk2py').is_dir():
        env['PYTHONPATH']=str(sdk)+os.pathsep+env.get('PYTHONPATH','')
    env.setdefault('CYCLONEDDS_HOME','/home/daikai/cyclonedds/install')
    os.execve(str(python),[str(python),'-m','r1_marker_camera.forward',*sys.argv[1:]],env)

if __name__=='__main__': main()
