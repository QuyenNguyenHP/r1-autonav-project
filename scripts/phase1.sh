#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONNOUSERSITE=1
# ROS/ament setup scripts read optional unset variables.
set +u
source /opt/ros/"${ROS_DISTRO:-jazzy}"/setup.bash
source ros2_ws/install/setup.bash
set -u
exec ros2 launch r1_autonav phase1.launch.py "$@"
