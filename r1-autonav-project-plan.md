# R1 Autonomous Navigation Framework (R1 AutoNav)

- Repository: `r1-autonav`
- Phiên bản kế hoạch: 0.1 — 2026-11-30
- Nền tảng: Unitree R1 EDU, ROS 2, RealSense D415, Jetson Orin Nano
- Trạng thái: Đề xuất thiết kế, chưa nghiệm thu trên robot thật.

> One robot. Multiple navigation strategies. One unified control interface.

## 1. Mục tiêu và phạm vi

Xây dựng nền tảng điều hướng tự động module hóa cho humanoid R1. Giai đoạn đầu robot đi theo một ArUco marker, duy trì khoảng cách mục tiêu 0,6 m. Về lâu dài hỗ trợ person following, obstacle avoidance, SLAM, navigate-to-goal, waypoint, patrol, exploration và RL navigation. Có thể mở rộng sang điều hướng bằng giọng nói và autonomous manipulation.

Kinh nghiệm trước đây: PPO trong MuJoCo/MjLab, policy 512 → 256 → 128 → 24 joint actions cho các kỹ năng vận động như đứng một chân và leo cầu thang. Dự án này không yêu cầu huấn luyện lại locomotion cho mỗi nhiệm vụ. Tách perception, navigation và locomotion.

## 2. Quyết định kiến trúc

- MVP (Phase 1): OpenCV ArUco + P Controller + ROS 2 + Unitree SDK2 high-level + firmware gốc.
- Không cần training PPO, không cần custom low-level motor control nếu firmware hỗ trợ giao diện vận tốc cần thiết.
- Chỉ một nguồn lệnh vận tốc được phép điều khiển robot tại một thời điểm.
- Navigation chỉ xuất vận tốc thân robot (vx, vy, wz). Firmware chịu trách nhiệm dáng đi và cân bằng.
- Sau này thay thuật toán navigation mà giữ nguyên giao diện bridge và safety.

```mermaid
flowchart TD
    A[RealSense D415] --> B[Perception: ArUco / Person / Depth]
    I[IMU / Odometry] --> L[Localization / SLAM]
    A --> L
    B --> N[Navigation strategies]
    L --> N
    N --> M[Navigation Mode Manager]
    M -->|cmd_vel| S[Safety Controller]
    S -->|cmd_vel_safe| R[R1 SDK Bridge]
    R -->|DDS RPC| F[Unitree firmware locomotion]
    F --> J[24 joints]
    J --> A
```

## 3. Phần cứng và môi trường phát triển

| Thiết bị | Vai trò |
|---|---|
| Unitree R1 EDU | Firmware locomotion, IMU, joint feedback |
| RealSense D415 | RGB-D, phát hiện marker và vật cản trong vùng quan sát |
| Jetson Orin Nano | ROS 2 perception, navigation, SDK bridge |
| PC RTX 3080 10 GB | Phát triển, mô phỏng, RL training sau này |
| Laptop Ubuntu | Kiểm thử SDK và prototype ban đầu |
| E-stop, dây/gantry bảo vệ | Bảo vệ thử nghiệm có người giám sát |

Kết nối D415 qua USB 3.0 tới Jetson; Jetson kết nối R1 bằng Ethernet. Cấu hình tham khảo: R1 development computer `192.168.123.164`, laptop `192.168.123.11`, Jetson `192.168.123.20` (đề xuất, phải kiểm tra trùng IP), subnet `/24`. Kiểm tra NIC thực tế và DDS domain. Không giả định máy tính development là endpoint duy nhất của motion service.

Chọn bản ROS 2 phù hợp hệ điều hành Jetson, RealSense driver và SDK; xác minh tương thích thay vì mặc định Foxy/Humble. Không nhất thiết cài node mới lên R1 nếu motion service truy cập được từ Jetson.

## 4. ROS 2 workspace

```text
r1-autonav/
├── README.md
├── docs/
├── models/
├── tests/
└── ros2_ws/src/
    ├── r1_bringup/
    ├── r1_description/
    ├── r1_interfaces/
    ├── r1_sdk_bridge/
    ├── r1_perception/
    ├── r1_marker_follower/
    ├── r1_person_follower/
    ├── r1_navigation_manager/
    ├── r1_safety/
    ├── r1_slam/
    ├── r1_nav2/
    ├── r1_rl_navigation/
    └── r1_simulation/
```

MVP chỉ cần bringup, description, perception, marker_follower, safety và sdk_bridge; manager tối giản có thể tích hợp khi thêm nguồn lệnh. Dùng launch files, YAML parameters và rosbag2. Không tạo package rỗng cho mọi phase nếu chưa cần.

### Giao diện dữ liệu đề xuất

| Topic | Type | Vai trò |
|---|---|---|
| `/camera/color/image_raw` | sensor_msgs/Image | RGB |
| `/camera/aligned_depth_to_color/image_raw` | sensor_msgs/Image | Depth đã align (tên tùy driver) |
| `/camera/color/camera_info` | sensor_msgs/CameraInfo | Intrinsics |
| `/target/pose` | geometry_msgs/PoseStamped | Marker pose có frame và timestamp |
| `/target/visible` | std_msgs/Bool | Trạng thái phát hiện |
| `/target/distance` | std_msgs/Float32 | Telemetry khoảng cách |
| `/nav/marker/cmd_vel` | geometry_msgs/TwistStamped | Lệnh từ marker follower |
| `/cmd_vel` | geometry_msgs/TwistStamped | Lệnh đã chọn nguồn |
| `/cmd_vel_safe` | geometry_msgs/TwistStamped | Lệnh qua safety |
| `/joint_states` | sensor_msgs/JointState | Joint feedback nếu có |
| `/imu/data` | sensor_msgs/Imu | IMU nếu có |
| `/odom` | nav_msgs/Odometry | Odometry khi triển khai localization |

Tên trên là đề xuất, không phải topic mặc định của Unitree. Có thể dùng Twist thay TwistStamped nếu adapter yêu cầu; cần watchdog dựa trên thời điểm nhận và tránh lệnh cũ. Kiểm tra QoS và kiểu message thực tế của Nav2 theo phiên bản.

TF dự kiến: `map → odom → base_link → camera_link → camera_color_optical_frame`. MVP chỉ cần transform từ camera tới base_link; map/odom thuộc phase SLAM. Nếu camera gắn trên phần thân chuyển động, cần TF động dựa trên joint state thay vì static TF sai.

## 5. Phase 1 — Visual Marker Following (MVP)

### 5.1 High-level motion control

Kiểm tra SDK2 Python/C++ và firmware R1. `LocoClient` cung cấp giao diện dự kiến `Move(vx, vy, vyaw)`, `SetVelocity(vx, vy, omega, duration)`, `StopMove()`. Kiểm tra chữ ký hàm, trạng thái FSM cần thiết, mã phản hồi và hành vi timeout trên phiên bản thực tế. Không chuyển sang low-level mode chỉ để đi theo marker.

```python
from unitree_sdk2py.core.channel import ChannelFactoryInitialize
from unitree_sdk2py.r1.loco.r1_loco_client import LocoClient

ChannelFactoryInitialize(0, 'eth0')  # thay bằng NIC thực tế
client = LocoClient()
client.SetTimeout(0.2)
client.Init()
# Chỉ gửi lệnh sau khi đã kiểm tra an toàn và enable bởi người vận hành.
# client.SetVelocity(vx, vy, wz, 0.2)
```

Đây là minh họa, chưa chạy thử. Không tự động gọi Start hoặc chuyển FSM khi chưa xác nhận quy trình nhà sản xuất. Timeout RPC không đồng nghĩa với timeout chuyển động.

### 5.2 SDK Bridge: ROS 2 → DDS RPC

Bridge subscribe `/cmd_vel_safe`, kiểm tra freshness/enable/limits, sau đó gọi `client.SetVelocity(vx, vy, wz, duration)`. SDK đóng gói RPC request và gửi tới firmware qua DDS; không publish Twist trực tiếp vào topic motor.

Thông tin giao thức tham khảo từ trao đổi trước, cần đối chiếu SDK đang cài:

- Service name `sport`.
- DDS request: `rt/api/sport/request`; response: `rt/api/sport/response`.
- SetVelocity API ID dự kiến `7105`.
- Payload dự kiến `{"velocity":[0.1,0.0,0.2],"duration":0.2}`.
- DDS request type dự kiến `unitree_api::msg::dds_::Request_`.

Không tự triển khai RPC nếu SDK hoạt động. SDK bridge là adapter duy nhất được phép gửi lệnh vận tốc tự động. Có thể tách SDK worker thành process riêng nếu DDS/Python dependencies xung đột với ROS 2.

```mermaid
flowchart LR
    A[TwistStamped] --> B[SDK Bridge]
    B --> C[LocoClient.SetVelocity]
    C --> D[DDS RPC request]
    D --> E[R1 Motion Service]
    E --> F[Locomotion]
    E -->|Response| B
```

### 5.3 Camera và marker detection

1. Kiểm tra RGB, Depth, CameraInfo và timestamp.
2. Chọn ArUco dictionary, marker ID và kích thước vật lý đã đo.
3. Detect corners; dùng solvePnP với intrinsics để ước lượng pose, đối chiếu depth đã align tại vùng marker nếu hợp lệ.
4. Loại bỏ marker ID sai, depth invalid, pose nhảy bất thường và dữ liệu quá hạn.
5. Transform pose sang `base_link` bằng tf2 tại timestamp ảnh.
6. Publish pose, visibility và telemetry; dùng RViz kiểm tra trục.

Camera optical frame thường x sang phải, y xuống, z về trước; base frame quy ước x tiến, y trái, z lên. Không dùng trực tiếp camera z làm khoảng cách thân robot nếu chưa hiệu chỉnh extrinsics. D415 có FOV hữu hạn và rolling shutter; cần kiểm tra độ ổn định ở 0,6 m khi humanoid bước đi.

### 5.4 P Controller (Visual Servoing)

Với marker trong base_link có tọa độ (x,y,z):

- `d = hypot(x,y)` (khoảng cách mặt phẳng ngang từ gốc base).
- `theta = atan2(y,x)` (góc lệch).
- `e_d = d - d_target`.
- `vx = Kd * e_d`; `vy = 0`; `wz = Ktheta * theta`.

Khoảng cách từ base origin không phải khoảng hở thực tế giữa người và thân robot; cần tính offset hình học và quãng đường dừng. Bắt đầu 1,5 m, chỉ giảm về 0,6 m sau đánh giá an toàn.

```python
import math

def clamp(v, lo, hi):
    return max(lo, min(v, hi))

def compute_velocity(x, y, target=1.5):
    if not (math.isfinite(x) and math.isfinite(y)) or x <= 0:
        return 0., 0., 0.
    d = math.hypot(x, y)
    theta = math.atan2(y, x)
    e = d - target
    vx = 0.4 * e if e > 0.05 else 0.
    wz = 0.8 * theta if abs(theta) > math.radians(5) else 0.
    if abs(theta) > math.radians(30):
        vx = 0.
    return clamp(vx, 0., 0.15), 0., clamp(wz, -0.25, 0.25)
```

Thông số chỉ minh họa cho dry run, không phải giới hạn an toàn đã xác nhận. Không cho lùi ở MVP. Bổ sung lọc pose, slew-rate limiter và hysteresis; lệnh dừng an toàn phải được ưu tiên. Nếu marker đến quá gần, robot dừng chứ không tự lùi; vì vậy mục tiêu khoảng cách 0,6 m chỉ duy trì được khi mục tiêu không chủ động áp sát.

Tần số dự kiến: camera 15–30 Hz, follower/bridge 10–20 Hz tùy latency, duration lệnh ngắn (ví dụ 0,2 s, phải xác minh firmware). Firmware tự quản lý tần số điều khiển motor.

### 5.5 Safety layer

- Mặc định IDLE, cần manual enable; không tự resume sau fault hoặc mất marker.
- Marker mất, stale, invalid, ngoài FOV hoặc SDK lỗi → yêu cầu dừng và chuyển trạng thái an toàn.
- Giới hạn vận tốc/gia tốc, khoảng cách tối thiểu, vùng hoạt động, kiểm tra vật cản trước cả khi xoay.
- Watchdog độc lập ở bridge; kiểm tra thực tế hành vi firmware khi mất mạng, process crash và lệnh hết hạn.
- E-stop/remote của nhà sản xuất, dây bảo vệ và người giám sát; không dựa chỉ vào Python `finally` hoặc camera để bảo vệ người.
- Không cho firmware locomotion và custom low-level controller cùng điều khiển motor.
- D415 không phải cảm biến an toàn được chứng nhận và không bao phủ mọi hướng. MVP chỉ chạy vùng thử nghiệm trống, không vận hành tự do gần người.

### 5.6 Checklist triển khai và nghiệm thu

| Step | Công việc | Tiêu chí nghiệm thu |
|---|---|---|
| 1 | Kiểm tra phiên bản SDK, DDS, FSM | Kết nối, đọc phản hồi không chuyển động |
| 2 | Test high-level motion có bảo vệ | Tiến/xoay/dừng; xác minh mất lệnh và E-stop |
| 3 | RealSense ROS 2 | RGB/depth ổn định, timestamp đúng |
| 4 | ArUco + TF | Đúng ID, đúng chiều trục, so với khoảng cách đo tay |
| 5 | P Controller | Unit test dấu vận tốc, deadband, saturation, invalid input |
| 6 | SDK bridge dry run | ROS message được chuyển đúng tham số, motor chưa enable |
| 7 | Safety | Fault injection: mất marker, stale, disconnect, conflict, obstacle |
| 8 | Marker đứng yên | Tiến và dừng ổn định ở 1,5 m trong khu vực kiểm soát |
| 9 | Marker di động chậm | Theo hướng đúng, không va chạm, mất marker dừng |
| 10 | Jetson deployment | Launch ổn định, log/rosbag, restart ở IDLE |
| 11 | Tối ưu khoảng cách | Đo stopping distance; chỉ thử 0,6 m nếu đủ biên an toàn |

Mục tiêu kỹ thuật đề xuất (chưa nghiệm thu): sai số khoảng cách ổn định ±0,10 m trong thử nghiệm marker đứng yên; ghi lại độ trễ end-to-end, khoảng cách tối thiểu, thời gian mất marker tới stop request, quãng đường dừng thật và tỷ lệ tracking. Ngưỡng pass/fail an toàn phải xác định sau đo đạc, không lấy con số minh họa làm chứng nhận.

## 6. Roadmap sau MVP

| Phase | Nội dung | Đầu ra / tiêu chí hoàn thành |
|---|---|---|
| 1 | Visual Marker Following | MVP high-level, ArUco, P controller, bridge, safety |
| 2 | Person Following | Detector + tracker + depth; giữ đúng target, dừng khi mất ID |
| 3 | Obstacle Avoidance | Depth/costmap, kiểm tra vùng trống, dừng và tránh vật cản trong môi trường test |
| 4 | Visual SLAM | RGB-D + IMU, thử RTAB-Map; map, localization, TF/odometry nhất quán |
| 5 | Goal & Waypoint Navigation | Nav2, planner/controller, navigate-to-pose, waypoint; test goal và recovery phù hợp humanoid |
| 6 | RL Navigation | PPO policy xuất vận tốc; đánh giá so với P controller/Nav2 |
| 7 | Exploration & Patrol | Frontier/waypoint, giám sát tiến trình và recovery |
| 8 | Voice-Guided Navigation | Speech/LLM chuyển yêu cầu thành goal/mode có xác nhận cần thiết |
| 9 | Autonomous Manipulation | Phối hợp navigation, định vị vật và điều khiển tay |
| Optional | Custom Locomotion | Tự chủ policy 24 joint actions, Sim2Sim/Sim2Real riêng |

Thứ tự được thống nhất lại để Phase 1 bao gồm toàn bộ marker following, còn high-level SDK là step đầu tiên. Obstacle detection/dừng cơ bản vẫn là yêu cầu Phase 1; Phase 3 mở rộng thành tránh vật cản chủ động.

### Navigation Mode Manager

Các mode: IDLE, MANUAL, MARKER_FOLLOWING, PERSON_FOLLOWING, GOAL_NAVIGATION, WAYPOINT_NAVIGATION, RL_NAVIGATION, PATROL, EXPLORATION. Mỗi strategy publish topic riêng; manager chọn đúng một nguồn. Chuyển mode qua stop/IDLE, xóa lệnh cũ, kiểm tra enable/fault. Safety độc lập và có quyền veto mọi mode.

### SLAM và Nav2

Cần odometry có chất lượng, TF `map→odom→base_link`, timestamp đồng bộ, camera extrinsics, footprint/costmap và khả năng tracking velocity của R1. Humanoid có rung, nghiêng và giới hạn động học khác robot bánh xe; không mặc định Nav2 hoạt động ngay. Kiểm thử mapping trước, localization sau, rồi planner và controller. Dùng adapter Twist/TwistStamped nếu cần.

## 7. RL Navigation và hai Policy (nâng cao)

Hướng ưu tiên: Navigation Policy xuất `[vx,vy,wz]` → SDK bridge → firmware gốc. Không cần policy 24 motor mới nếu firmware đủ tốt.

Nếu tự chủ locomotion: train velocity-tracking policy trước, freeze weights, sau đó train navigation policy với locomotion policy chạy trong simulator. Hai model riêng, không nối hidden layers hay trộn weights.

```mermaid
flowchart LR
    A[Target / Depth / State] --> B[Navigation Policy 128-64-3]
    B -->|Velocity command| C[Locomotion Policy 512-256-128-24]
    D[IMU / Joint state] --> C
    C --> E[Joint targets / PD]
```

Navigation có thể chạy 10–20 Hz; locomotion ví dụ 50 Hz. Giữ command mới nhất hợp lệ giữa các chu kỳ; watchdog và đồng bộ timestamp. ONNX riêng cho mỗi policy. Firmware thật có thể phản hồi khác policy mô phỏng, cần đo latency/gait dynamics và domain randomization.

Phương án nghiên cứu end-to-end marker following: input trạng thái robot (base angular/linear velocity, gravity, 24 joint positions, 24 joint velocities, 24 previous actions) và marker (relative x/y, distance/heading error, relative velocity x/y, visibility), tổng 88 chiều theo thiết kế minh họa; output 24 actions. Chỉ dùng observation có thể đo/ước lượng trên robot thật. MLP 512→256→128, PPO. Reward gồm distance tracking, heading, upright, velocity tracking; penalty cho collision/fall, energy, action rate. Không khuyến nghị làm trước MVP.

Training simulation: dùng relative marker pose từ MuJoCo thay vì render hàng nghìn camera; randomize noise, FOV, dropout, latency, mass/friction. Curriculum marker đứng yên → di động thẳng → đổi hướng/tốc độ → stop/go → mất dấu → nhiễu. RTX 3080: thử 1024–4096 env tùy VRAM, 24 rollout steps, 10.000 iterations tham khảo; không phải cam kết hội tụ. Đánh giá trên trajectories chưa thấy, so với controller baseline, Sim2Sim, rồi Sim2Real có bảo vệ.

## 8. Tài liệu tham khảo và các điểm cần xác minh

- [Unitree SDK2 Python](https://github.com/unitreerobotics/unitree_sdk2_python)
- [R1 LocoClient](https://github.com/unitreerobotics/unitree_sdk2_python/blob/master/unitree_sdk2py/r1/loco/r1_loco_client.py)
- [R1 API definitions](https://github.com/unitreerobotics/unitree_sdk2_python/blob/master/unitree_sdk2py/r1/loco/r1_loco_api.py)
- [Unitree SDK2 C++](https://github.com/unitreerobotics/unitree_sdk2)
- [Unitree RL MjLab](https://github.com/unitreerobotics/unitree_rl_mjlab)
- [RealSense ROS](https://github.com/IntelRealSense/realsense-ros)
- [ROS 2](https://docs.ros.org/), [Nav2](https://docs.nav2.org/), [RTAB-Map ROS](https://github.com/introlab/rtabmap_ros)

Các đường dẫn và thông tin giao thức kế thừa từ thiết kế đã trao đổi; chưa xác minh lại trực tuyến trong lần lập file này. Cần kiểm tra phiên bản firmware, SDK, API ID/topic, semantics duration, FSM, odometry và khả năng stop trên R1 thực tế. Code trong tài liệu là minh họa, chưa chạy test. Kiến trúc, tên topic, tham số và tiêu chí là đề xuất có thể điều chỉnh.

## 9. Việc cần làm ngay

- [ ] Ghi phiên bản firmware R1, SDK2, OS và ROS 2.
- [ ] Chuẩn bị khu vực thử nghiệm, E-stop và bảo vệ.
- [ ] Kết nối laptop với R1, kiểm tra SDK high-level trước khi tích hợp camera.
- [ ] Kiểm tra nhận lệnh vận tốc và dừng an toàn.
- [ ] Khởi tạo repository `r1-autonav`, lưu tài liệu này vào `docs/`.
- [ ] Bắt đầu Phase 1 Step 3 sau khi Step 1–2 đạt nghiệm thu.

**Đích đến:** robot nhận thức môi trường, chọn chiến lược điều hướng phù hợp, di chuyển an toàn thông qua một giao diện vận tốc thống nhất, rồi mở rộng sang thao tác vật thể mà không phải xây dựng lại toàn bộ hệ thống locomotion.
