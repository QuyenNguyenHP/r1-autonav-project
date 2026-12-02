"""Detector only: consumes ROS camera topics, publishes ROS marker topics."""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    arguments=[DeclareLaunchArgument(name,default_value=value) for name,value in [
        ('marker_size','0.036'),('marker_id','0'),('dictionary','DICT_4X4_50'),('view','false'),
        ('image_topic','/camera/color/image_raw'),('info_topic','/camera/color/camera_info')]]
    node=Node(package='r1_marker_camera',executable='marker_detector',output='screen',parameters=[{
        'marker_size':ParameterValue(LaunchConfiguration('marker_size'),value_type=float),
        'marker_id':ParameterValue(LaunchConfiguration('marker_id'),value_type=int),
        'dictionary':LaunchConfiguration('dictionary'),
        'view':ParameterValue(LaunchConfiguration('view'),value_type=bool),
        'image_topic':LaunchConfiguration('image_topic'),'info_topic':LaunchConfiguration('info_topic')}])
    return LaunchDescription(arguments+[node])
