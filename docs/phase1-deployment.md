# Phase 1 deployment and acceptance

## Current status

Local workspace builds on Jazzy. Automated checks cover controller signs, deadband, saturation, invalid input, acceleration ramp, stale target shutdown, manual re-enable, and bridge watchdog. Node startup is tested without robot hardware. Camera detection accuracy, extrinsics, SDK connectivity, firmware command expiration and physical stopping distance remain unverified. This is a commissioning prototype, not a completed robot acceptance.

Defaults: ArUco DICT_4X4_50, ID 0, measured outer black square size 0.15 m, target 1.5 m, forward maximum 0.15 m/s, yaw maximum 0.25 rad/s. No reverse or lateral motion. Position smoothing and jump rejection precede control. Safety immediately bypasses acceleration limiting to request zero. Thresholds are experimental.

## 1. Record the deployment environment

Record R1 firmware version, JetPack/Ubuntu version, ROS distribution, camera serial and firmware, SDK commit, DDS domain, actual Ethernet NIC, network addresses and operator emergency-stop procedure. Do not assign the proposed IPs without checking the network. This laptop has Jazzy; do not assume a Jetson uses the same OS or ROS distribution.

Source the appropriate ROS installation in every terminal. Set `PYTHONNOUSERSITE=1`: this machine's user NumPy 2 installation conflicts with the binary ROS cv_bridge, while system NumPy 1.26 and OpenCV 4.6 work together. Do not downgrade global packages to fix this workspace.

Install missing ROS dependencies using rosdep on the deployment machine, then build:

```bash
rosdep install --from-paths ros2_ws/src --ignore-src -r -y
```

RealSense installation varies with Jetson kernel/JetPack. Follow the official [RealSense ROS instructions](https://github.com/realsenseai/realsense-ros) and its linked Jetson SDK instructions. Install Unitree SDK in a compatible environment only for hardware mode; record the exact revision from [Unitree SDK2 Python](https://github.com/unitreerobotics/unitree_sdk2_python).

## 2. Commission high-level SDK independently

Complete plan steps 1–2 with a supervised, protected robot before integrated motion. Confirm the actual firmware supports `LocoClient.SetVelocity(vx, vy, omega, duration)` and returns zero on success. Verify the 0.2-second duration actually expires after client/network loss. Verify the manufacturer's emergency stop, remote priority, firmware state, and stopping behavior. This implementation never calls Start or changes FSM.

The [upstream R1 client](https://github.com/unitreerobotics/unitree_sdk2_python/blob/master/unitree_sdk2py/r1/loco/r1_loco_client.py) exposes SetVelocity with a status code; StopMove discards that code, so the adapter explicitly sends zero through SetVelocity. An RPC timeout does not prove motion has stopped.

## 3. Camera and calibration

Start the RealSense driver separately (when installed):

```bash
ros2 launch realsense2_camera rs_launch.py camera_namespace:=/ camera_name:=camera align_depth.enable:=true enable_color:=true enable_depth:=true
```

Inspect actual topic names; the nodes expect:

- `/camera/color/image_raw`
- `/camera/color/camera_info`
- `/camera/aligned_depth_to_color/image_raw`

If driver naming differs, remap these topics or change the launch file. Confirm aligned depth shape matches RGB and calibration. RGB/depth stamps must agree within 80 ms; RGB older than 250 ms is rejected. Supported depth encodings: 16UC1 in millimeters and 32FC1 in meters. Supported calibration: OpenCV pinhole distortion model; rectify unsupported camera models first.

Publish a **measured** transform chain from `base_link` to the image optical frame. No guessed static transform is supplied. Optical axes are x right, y down, z forward. If the mount moves with robot joints, provide dynamic transforms. Check a marker physically ahead produces positive base x; a marker to the robot's left produces positive base y. No TF means no target and no enable.

Measure the marker square and launch, for example:

```bash
./scripts/phase1.sh marker_size:=0.15
```

The marker orientation in `/target/pose` is unspecified (identity); only its transformed position is used. Compare position and distance to manual measurements before enabling. Marker depth must agree with PnP within 0.2 m. Large position jumps are rejected. Missing/invalid data stops by watchdog rather than publishing a fabricated pose.

The central 60% width × 50% height depth region requests stop below 0.8 m, and requires >95% valid pixels. This conservative camera-frame check is not a calibrated robot footprint or full swept-volume collision check. Camera mounting, blind areas, robot geometry and turn clearance must be validated in an empty protected test area before motion. Active obstacle avoidance belongs to a later phase.

## 4. Dry-run acceptance

Inspect `/target/pose`, `/obstacle/distance`, `/autonav/status`, `/cmd_vel_safe` and `/bridge/command`. There must be one publisher on `/cmd_vel_safe`. Stop other command sources; ROS graph detection does not arbitrate external SDK clients.

With fresh valid input, arm the bridge and enable following in that order:

```bash
ros2 service call /bridge/arm std_srvs/srv/SetBool '{data: true}'
ros2 service call /autonav/enable std_srvs/srv/SetBool '{data: true}'
```

Cover the marker, stop camera input, introduce an obstacle, and stop the controller process. Verify zero output and latch behavior. Fresh data alone must not restart following. Target/depth timeout is 0.3 s; bridge timeout is 0.2 s, plus scheduling/RPC latency. Control and bridge run at 20 Hz. SDK failure latches the bridge until process restart; zero is attempted once after an error.

Disable:

```bash
ros2 service call /autonav/enable std_srvs/srv/SetBool '{data: false}'
ros2 service call /bridge/arm std_srvs/srv/SetBool '{data: false}'
```

Record commissioning data:

```bash
ros2 bag record /target/pose /obstacle/distance /autonav/status /cmd_vel_safe /bridge/command /tf /tf_static
```

## 5. Protected hardware run

After the preceding acceptance steps, launch on the robot-connected computer, explicitly naming its NIC:

```bash
./scripts/phase1.sh dry_run:=false interface:=YOUR_ROBOT_NIC
```

Hardware mode sends zero velocity even while disarmed. It requires exclusive control authority; launching it can interrupt another motion source. Arm/enable remain manual. Do not run a custom low-level controller simultaneously. Use the manufacturer's stop and physical protection; Python cleanup is best effort.

Start with a stationary marker at 1.5 m, then slow movement. Measure tracking error, command latency, loss-to-stop latency, physical stopping distance and minimum clearance. Test network loss and process kill under protection. Record pass/fail evidence in the original plan. Do not reduce to 0.6 m until measured stopping distance and geometry justify new target, obstacle, and minimum-target thresholds together. No auto-start service is supplied: process restarts must return to IDLE.
