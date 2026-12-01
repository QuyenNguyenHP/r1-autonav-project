# R1 AutoNav — Phase 1

[Bản giải thích Phase 1 bằng tiếng Việt](docs/phase1-tong-quan-vi.md)

Phase-one prototype for ROS 2: ArUco position estimation → P controller and safety → Unitree SDK adapter. Built and tested locally on Ubuntu 24.04 / ROS 2 Jazzy. **Robot motion and camera hardware have not been commissioned.** The original requirements remain in [the project plan](r1-autonav-project-plan.md).

Start the installed dry-run pipeline:

```bash
./scripts/phase1.sh
```

It starts in IDLE, publishes zero commands, and does not import or contact the Unitree SDK. See [deployment and acceptance](docs/phase1-deployment.md) before connecting hardware.

Build and test:

```bash
export PYTHONNOUSERSITE=1
source /opt/ros/jazzy/setup.bash
cd ros2_ws
colcon build --symlink-install
source install/setup.bash
cd ..
python3 -m unittest discover -s tests -v
```

One `ament_python` package contains three nodes to keep the first deployment small: `perception`, `control` (follower plus safety), and `bridge`. Split these into separate packages when additional strategies require it. No unused future-phase packages are created.
