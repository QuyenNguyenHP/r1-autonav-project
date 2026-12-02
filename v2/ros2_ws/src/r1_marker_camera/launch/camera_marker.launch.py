from pathlib import Path
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument,IncludeLaunchDescription,RegisterEventHandler,EmitEvent
from launch.conditions import IfCondition
from launch.events import Shutdown
from launch.event_handlers import OnProcessExit
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from ament_index_python.packages import get_package_share_directory


def generate_launch_description():
    args=[DeclareLaunchArgument(name,default_value=value) for name,value in [
        ('color_profile','640x480x30'),('marker_size','0.036'),('marker_id','0'),('dictionary','DICT_4X4_50'),('start_camera','true'),('view','true'),
        ('image_topic','/camera/color/image_raw'),('info_topic','/camera/color/camera_info')]]
    detector=Node(package='r1_marker_camera',executable='marker_detector',output='screen',parameters=[{
        'marker_size':ParameterValue(LaunchConfiguration('marker_size'),value_type=float),
        'marker_id':ParameterValue(LaunchConfiguration('marker_id'),value_type=int),
        'dictionary':LaunchConfiguration('dictionary'),
        'view':ParameterValue(LaunchConfiguration('view'),value_type=bool),
        'image_topic':LaunchConfiguration('image_topic'),'info_topic':LaunchConfiguration('info_topic')}])
    camera=IncludeLaunchDescription(PythonLaunchDescriptionSource(str(Path(get_package_share_directory('r1_marker_camera'))/'launch/camera.launch.py')),
        condition=IfCondition(LaunchConfiguration('start_camera')),launch_arguments={
            'color_profile':LaunchConfiguration('color_profile')}.items())
    return LaunchDescription(args+[
        RegisterEventHandler(OnProcessExit(target_action=detector,on_exit=[EmitEvent(event=Shutdown(reason='Marker detector closed'))])),
        detector,camera])
