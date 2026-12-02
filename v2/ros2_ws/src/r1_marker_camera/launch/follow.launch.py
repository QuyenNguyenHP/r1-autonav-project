"""Marker detection + forward subscriber, consuming a separately running camera."""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument,RegisterEventHandler,EmitEvent
from launch.events import Shutdown
from launch.event_handlers import OnProcessExit
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    defaults=[('marker_size','0.036'),('marker_id','0'),('view','true'),('interface','enp4s0'),
              ('speed','0.5'),('duration','1.0'),('threshold','0.5'),('rest','0.5'),
              ('dry_run','true'),('allow_code_127','false')]
    value=lambda name,kind:ParameterValue(LaunchConfiguration(name),value_type=kind)
    detector=Node(package='r1_marker_camera',executable='marker_detector',output='screen',parameters=[{
        'marker_size':value('marker_size',float),'marker_id':value('marker_id',int),'view':value('view',bool)}])
    forward=Node(package='r1_marker_camera',executable='marker_forward',output='screen',parameters=[{
        'interface':LaunchConfiguration('interface'),'speed_mps':value('speed',float),
        'duration':value('duration',float),'threshold':value('threshold',float),'rest':value('rest',float),
        'dry_run':value('dry_run',bool),'allow_code_127':value('allow_code_127',bool)}])
    actions=[DeclareLaunchArgument(name,default_value=default) for name,default in defaults]
    for node in (detector,forward):
        actions.append(RegisterEventHandler(OnProcessExit(target_action=node,
            on_exit=[EmitEvent(event=Shutdown(reason='Follow node exited'))])))
    return LaunchDescription(actions+[detector,forward])
