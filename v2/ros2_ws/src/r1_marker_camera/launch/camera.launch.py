"""Camera publisher only. Detection and consumers run independently."""
from pathlib import Path
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument,IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from ament_index_python.packages import get_package_share_directory
from launch.substitutions import LaunchConfiguration


def generate_launch_description():
    driver=Path(get_package_share_directory('realsense2_camera'))/'launch/rs_launch.py'
    return LaunchDescription([DeclareLaunchArgument('color_profile',default_value='640x480x30'),IncludeLaunchDescription(PythonLaunchDescriptionSource(str(driver)),
        launch_arguments={'camera_namespace':'/','camera_name':'camera','enable_color':'true','enable_depth':'false','rgb_camera.color_profile':LaunchConfiguration('color_profile')}.items())])
