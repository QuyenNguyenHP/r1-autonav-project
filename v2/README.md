# v2 — Node vị trí marker so với camera

**Sơ đồ toàn bộ script / node / topic:** [xem sơ đồ và bảng chi tiết](docs/ROS2_MAP.md).


**Khởi chạy bằng ba script riêng:** [camera / follow / hand gesture](START.md).


**02/12/2026:** người vận hành xác nhận v2 hoạt động tốt. [Cấu hình và lệnh chạy đã ghi lại](STATUS.md).


**Cách chạy chính hiện tại:** [lệnh ROS 2 trực tiếp tại README gốc](../README.md). Camera, detector và consumer là các tiến trình độc lập, chỉ giao tiếp qua ROS 2 topics. Các lệnh Python dưới đây là lựa chọn tiện ích.

Bước đầu tiên của thiết kế mới: camera gắn trên đầu R1 → ảnh màu ROS 2 → nhận diện ArUco → publish pose trong hệ camera. Chưa điều khiển robot. Không cần Ethernet robot, SDK, locomotion, joint states, TF thân hoặc mô hình gá camera.

## Chạy

Dừng các chương trình điều khiển khác và driver camera cũ trước để không giành thiết bị/trùng topic. Từ `/home/daikai/r1-autonav-project`:

```text
python3 v2/run.py
```

Lần đầu tự build bằng colcon. Những lần sau dùng workspace v2 đã build. Mọi script vận hành đều là Python, không cần source shell hoặc kích hoạt venv. Runtime chọn Python hệ thống, tắt user-site để tránh xung đột NumPy với cv_bridge.

Lệnh mặc định chạy `/camera` và `/marker_detector`, mở cửa sổ có khung marker, ID, trục marker và x/y/z. Q/Esc hoặc đóng cửa sổ sẽ tắt nhóm launch. Driver chỉ cần ảnh màu; không bật depth cho bước này.

Nếu driver camera đã chạy sẵn, chỉ khởi động detector:

```text
python3 v2/run.py --no-camera
```

Không có màn hình desktop:

```text
python3 v2/run.py --no-view
```

Cấu hình mặc định: `DICT_4X4_50`, ID `0`, cạnh đen `0.036` mét. Kích thước là cạnh ngoài hình vuông đen, không tính viền trắng. Ví dụ marker đen 15 cm:

```text
python3 v2/run.py --marker-size 0.15
```

Có thể đổi ID/dictionary bằng `--marker-id` và `--dictionary`. Topic driver khác thì đặt `--image-topic` và `--info-topic` cùng bộ camera tương ứng.

## Đầu vào

| Topic | Type | Nội dung |
|---|---|---|
| `/camera/color/image_raw` | sensor_msgs/msg/Image | Ảnh màu |
| `/camera/color/camera_info` | sensor_msgs/msg/CameraInfo | Intrinsics và distortion của ảnh màu |

## Đầu ra

| Topic | Type | Nội dung |
|---|---|---|
| `/marker/pose` | geometry_msgs/msg/PoseStamped | Vị trí và hướng marker trong hệ camera, timestamp gốc của ảnh |
| `/marker/visible` | std_msgs/msg/Bool | Marker hiện có pose hợp lệ hay không |
| `/marker/distance` | std_msgs/msg/Float32 | Khoảng cách 3D từ camera đến marker, sqrt(x²+y²+z²), mét |
| `/marker/status` | std_msgs/msg/String | TRACKING hoặc lý do chưa có pose |
| `/marker/image` | sensor_msgs/msg/Image | Ảnh đã vẽ khung/ID/trục/tọa độ |

Khi marker được nhận diện, pose và distance phát theo các ảnh hợp lệ được xử lý. Khi không thấy marker, không publish tọa độ giả hoặc đóng timestamp mới lên tọa độ cũ. visible=false và status vẫn được phát; nếu camera ngừng gửi, watchdog chuyển visible=false sau tối đa khoảng 0.5s cộng chu kỳ timer. Consumer tương lai phải kiểm tra visible và timestamp, không chỉ đọc pose cuối cùng.

## Hệ tọa độ

`header.frame_id` được giữ theo ảnh màu, trên D415 đang dùng là **`camera_color_optical_frame`**:

- x: sang phải camera.
- y: xuống dưới camera.
- z: ra phía trước camera.

Đây là gốc optical của camera màu, không phải `base_link` robot và không phải camera_link có trục x tiến/y trái/z lên. Chưa có phép đổi sang hệ thân. Vì vậy marker dịch sang phải ảnh làm x tăng; marker ra xa làm z tăng.

Ví dụ:

```text
header:
  frame_id: camera_color_optical_frame
pose:
  position:
    x: 0.10
    y: -0.05
    z: 0.80
```

Marker nằm bên phải camera 10 cm, phía trên 5 cm và phía trước 80 cm. `/marker/distance` là khoảng cách 3D, không đồng nhất với riêng z.

## Cách ước lượng và giới hạn

OpenCV ArUco tìm bốn góc; solvePnP IPPE_SQUARE sử dụng intrinsics và cạnh marker để tính pose metric. Không dùng depth nên loại bỏ yêu cầu ghép RGB/depth của v1. Độ chính xác vẫn phụ thuộc kích thước marker thật, calibration, số pixel và độ rõ ảnh; chưa được nghiệm thu bằng thước trên camera thật trong lần triển khai v2 này.

Node từ chối sai ID, trùng ID đã chọn, ảnh cũ/đảo thứ tự, CameraInfo sai frame/kích thước, calibration không hợp lệ hoặc mô hình distortion không hỗ trợ. Chỉ hỗ trợ OpenCV pinhole plumb_bob/rational_polynomial; không dùng trực tiếp fisheye equidistant. Pose gồm quaternion thực từ PnP, không phải orientation identity giả như pipeline v1.

## Quan sát và kiểm tra

```text
python3 v2/ros2.py node list
python3 v2/ros2.py topic echo /marker/pose
python3 v2/ros2.py topic echo /marker/visible
python3 v2/ros2.py topic echo /marker/status
python3 v2/ros2.py topic hz /marker/pose
```

Ctrl+C chỉ dừng lệnh xem; chương trình v2 chính vẫn chạy ở terminal của nó.

Build/test nếu sửa code:

```text
python3 v2/build.py
python3 v2/test.py
```

Đã đạt 6 unittest về pose, dấu trục, quaternion, mất marker, ảnh cũ và calibration; đã kiểm tra ROS launch với publisher ảnh/CameraInfo tổng hợp và subscriber pose ở process riêng, shutdown sạch. Đã render cửa sổ Qt offscreen với marker tổng hợp. Các bài test dùng domain ROS riêng, không phát lệnh motor. Chưa thử camera thật cho v2; v1 trước đó đã nhận được ảnh D415 trên máy.

## Module publish/subscribe cho chương trình khác

```text
/camera
   ├── /camera/color/image_raw   (sensor_msgs/msg/Image)
   └── /camera/color/camera_info (sensor_msgs/msg/CameraInfo)
                   ↓ subscribe với sensor-data QoS
/marker_detector
   ├── /marker/pose             (geometry_msgs/msg/PoseStamped)
   ├── /marker/visible          (std_msgs/msg/Bool)
   ├── /marker/distance         (std_msgs/msg/Float32)
   ├── /marker/status           (std_msgs/msg/String)
   └── /marker/image            (sensor_msgs/msg/Image)
                   ↓ subscribe
/marker_listener hoặc chương trình của bạn
```

Các chương trình có thể khởi động ở thứ tự khác nhau. Camera không import detector, detector không mở camera bằng VideoCapture, consumer không truy cập file/biến dùng chung hoặc SDK. Có thể nhiều consumer subscribe cùng topic. Các tiến trình cần có môi trường ROS_DOMAIN_ID tương thích; khi chạy khác máy cần cấu hình mạng DDS để discovery được nhau.

`marker.launch.py` không khởi động driver; `view` mặc định false để phù hợp module không màn hình. Thêm view:=true để xem ảnh. `camera.launch.py` không khởi động detector. Launch gộp cũ vẫn có để sử dụng tiện lợi.

Consumer mẫu: `ros2 run r1_marker_camera marker_listener`. Mã tại [listener.py](ros2_ws/src/r1_marker_camera/r1_marker_camera/listener.py). Nó chỉ subscribe pose và visible, kiểm tra tuổi dữ liệu cả theo timestamp ROS lẫn thời điểm nhận cục bộ trước khi sử dụng. Không có lệnh điều khiển robot.

Đã build và 9 unittest đạt sau bổ sung consumer, gồm từ chối pose cũ hoặc visibility heartbeat cũ. Chưa nghiệm thu consumer với camera thật trong lần cập nhật này.

## FPS camera

Module camera yêu cầu profile mặc định `640x480x30` (30FPS). Trước khi cấu hình rõ profile, driver trên máy chọn `640x480x15`, nên CameraInfo/ảnh nhận khoảng15Hz; detector không đặt giới hạn15Hz.

Khởi động lại launch đang chạy để áp dụng bản cập nhật:

```bash
ros2 launch r1_marker_camera camera_marker.launch.py color_profile:=640x480x30 marker_size:=0.036 view:=true
```

Hoặc camera độc lập: `ros2 launch r1_marker_camera camera.launch.py color_profile:=640x480x30`. Có thể đổi color_profile theo profile camera hỗ trợ. Profile yêu cầu không bảo đảm tốc độ consumer: kiểm tra log driver, param `rgb_camera.color_profile`, tần số ảnh và pose thực tế. Node marker xử lý từng ảnh được nhận, không bảo đảm pose30Hz nếu mất marker hoặc máy xử lý không kịp.

## Script chỉ subscribe ảnh để xem video

Camera driver cần đang chạy. Với terminal đã source môi trường ROS:

```bash
ros2 run r1_marker_camera video_viewer
```

Hoặc chạy trực tiếp từ thư mục gốc, tự nạp môi trường:

```text
python3 v2/view_video.py
```

Đổi topic: `python3 v2/view_video.py --topic /marker/image`. Script không khởi động driver hoặc detector, chỉ subscribe sensor_msgs/Image với sensor-data QoS và hiển thị bằng cv_bridge/OpenCV. Q/Esc, đóng cửa sổ hoặc Ctrl+C để thoát. Refresh GUI30Hz không tăng FPS nguồn camera.

Module tiến robot mới là tiến trình riêng: [FORWARD.md](FORWARD.md). Launcher camera/marker không tự khởi động hoặc gửi lệnh SDK.

## Marker A4 để in

PDF vector: [ArUco ID0, cạnh đen150mm, khổA4](output/pdf/aruco_4x4_50_id0_A4_150mm.pdf). In Actual size/100%, không Fit to page, giữ lề trắng, đo lại cạnh đen sau in. Khi chuyển từ marker36mm sang bản này phải chạy `python3 v2/run.py --marker-size 0.15` hoặc launch với `marker_size:=0.15`. Không tự đổi default36mm trong code vì còn phụ thuộc marker đang dùng thực tế.

Đã renderPDF150DPI, kiểm tra bố cục và decode lại đúng DICT_4X4_50 ID0; cạnh đen trên render tương ứng xấp xỉ150mm. Kích thước bản in thật cần kiểm tra bằng thước do tùy chọn driver máy in.

Module nhận diện cử chỉ tay MediaPipe độc lập: [hướng dẫn](HAND_GESTURE.md). Chạy `ros2 launch r1_hand_gesture gesture.launch.py`; không có lệnh điều khiển robot.

Gesture → action tự động: [mapping và hướng dẫn](GESTURE_ACTIONS.md). `start_gesture.py` mặc định dry run; `--hardware` tự gửi arm action khi cử chỉ ổn định 0,7 giây, cần dừng follow trước.
