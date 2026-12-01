from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue

def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('dry_run',default_value='true'),
        DeclareLaunchArgument('interface',default_value=''),
        DeclareLaunchArgument('marker_size',default_value='0.15'),
        Node(package='r1_autonav',executable='perception',parameters=[{'marker_size':ParameterValue(LaunchConfiguration('marker_size'),value_type=float)}]),
        Node(package='r1_autonav',executable='control'),
        Node(package='r1_autonav',executable='bridge',parameters=[{'dry_run':ParameterValue(LaunchConfiguration('dry_run'),value_type=bool),'interface':LaunchConfiguration('interface')}]),
    ])
