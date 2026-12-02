from pathlib import Path
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument,RegisterEventHandler,EmitEvent
from launch.events import Shutdown
from launch.event_handlers import OnProcessExit
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from ament_index_python.packages import get_package_share_directory


def generate_launch_description():
    mapping=str(Path(get_package_share_directory('r1_hand_gesture'))/'config/gesture_actions.json')
    defaults=[('mapping_path',mapping),('interface','enp4s0'),('dry_run','true'),('cooldown','8.0'),('rpc_timeout','10.0'),
        ('auto_actions','true'),('stable_time','0.7'),('view','true'),('image_topic','/camera/color/image_raw'),('score_threshold','0.6'),('num_hands','2'),('max_fps','30.0')]
    value=lambda name,kind:ParameterValue(LaunchConfiguration(name),value_type=kind)
    recognizer=Node(package='r1_hand_gesture',executable='gesture_recognizer',output='screen',parameters=[{
        'mapping_path':LaunchConfiguration('mapping_path'),'actions_enabled':True,
        'auto_actions':value('auto_actions',bool),'stable_time':value('stable_time',float),
        'image_topic':LaunchConfiguration('image_topic'),'view':value('view',bool),
        'score_threshold':value('score_threshold',float),'num_hands':value('num_hands',int),'max_fps':value('max_fps',float)}])
    actions=Node(package='r1_hand_gesture',executable='gesture_actions',output='screen',parameters=[{
        'mapping_path':LaunchConfiguration('mapping_path'),'interface':LaunchConfiguration('interface'),
        'dry_run':value('dry_run',bool),'cooldown':value('cooldown',float),'rpc_timeout':value('rpc_timeout',float)}])
    result=[DeclareLaunchArgument(name,default_value=default) for name,default in defaults]
    for node in (recognizer,actions):
        result.append(RegisterEventHandler(OnProcessExit(target_action=node,on_exit=[EmitEvent(event=Shutdown(reason='Gesture/action node closed'))])))
    return LaunchDescription(result+[recognizer,actions])
