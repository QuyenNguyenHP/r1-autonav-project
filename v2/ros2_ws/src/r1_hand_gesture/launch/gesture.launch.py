from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    values=[('image_topic','/camera/color/image_raw'),('view','true'),('score_threshold','0.6'),('num_hands','2'),('max_fps','30.0')]
    parameters={'image_topic':LaunchConfiguration('image_topic')}
    for name,kind in [('view',bool),('score_threshold',float),('num_hands',int),('max_fps',float)]:
        parameters[name]=ParameterValue(LaunchConfiguration(name),value_type=kind)
    return LaunchDescription([DeclareLaunchArgument(name,default_value=value) for name,value in values]+[
        Node(package='r1_hand_gesture',executable='gesture_recognizer',output='screen',parameters=[parameters])])
