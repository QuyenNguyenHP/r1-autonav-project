# R1 AutoNav — v2: module ROS 2 nhận diện marker

**Sơ đồ toàn bộ script / node / topic:** [xem sơ đồ và bảng chi tiết](v2/docs/ROS2_MAP.md).


**Khởi chạy bằng ba script riêng:** [camera / follow / hand gesture](v2/START.md).


**02/12/2026:** người vận hành xác nhận v2 hoạt động tốt. [Cấu hình và lệnh chạy đã ghi lại](v2/STATUS.md).


- `v2/`: camera → ROS 2 topics → marker detector → ROS 2 topics → consumer độc lập. Module tiến robot là tùy chọn riêng.

## Cách chạy chuẩn ROS 2

Nạp môi trường trong mỗi terminal:

```bash
cd /home/daikai/r1-autonav-project
source /opt/ros/jazzy/setup.bash
source v2/ros2_ws/install/setup.bash
export PYTHONNOUSERSITE=1
```

Terminal 1, chỉ camera:

```bash
ros2 launch r1_marker_camera camera.launch.py
```

Terminal 2, nhận diện và publish tọa độ trong hệ camera:

```bash
ros2 launch r1_marker_camera marker.launch.py marker_size:=0.036 view:=true
```

Terminal 3, ví dụ chương trình khác lấy dữ liệu qua ROS 2:

```bash
ros2 run r1_marker_camera marker_listener
```

Nếu muốn chạy gộp camera và detector:

```bash
ros2 launch r1_marker_camera camera_marker.launch.py marker_size:=0.036
```

Chọn chạy gộp hoặc chạy tách, không chạy cả hai để tránh trùng camera/node.

Node `/marker_detector` publish `/marker/pose` (PoseStamped), `/marker/visible` (Bool), `/marker/distance` (Float32), `/marker/status` (String), `/marker/image` (Image). Frame pose là camera_color_optical_frame: x phải, y xuống, z trước. Mất marker không phát pose giả; consumer cần kiểm tra visible và tuổi timestamp.

Chi tiết: [README v2](v2/README.md). Python wrappers vẫn có để tiện sử dụng nhưng không bắt buộc; tất cả module chạy trực tiếp bằng ros2 launch/run.

Module điều khiển tiến tùy chọn theo topic marker: [v2/FORWARD.md](v2/FORWARD.md). Mặc định **0.5m/s**, theo yêu cầu mới dùng tốc độ như script bàn phím, duration1s, threshold0.5m; camera/detector vẫn độc lập và không tự khởi động module này.

Module nhận diện cử chỉ tay MediaPipe độc lập: [hướng dẫn](v2/HAND_GESTURE.md). Chạy `ros2 launch r1_hand_gesture gesture.launch.py`; không có lệnh điều khiển robot.

Gesture → action tự động: [mapping và hướng dẫn](v2/GESTURE_ACTIONS.md). `start_gesture.py` mặc định dry run; `--hardware` tự gửi arm action khi cử chỉ ổn định 0,7 giây, cần dừng follow trước.
