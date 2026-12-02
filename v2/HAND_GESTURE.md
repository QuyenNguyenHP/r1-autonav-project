# Node nhận diện cử chỉ tay — MediaPipe Gesture Recognizer

**Cập nhật start_gesture.py:** đã có preset action và tự kích hoạt khi cử chỉ ổn định (không cần Space); xem [GESTURE_ACTIONS.md](GESTURE_ACTIONS.md). Launch gesture.launch.py và hand_gesture.py bên dưới vẫn chỉ nhận diện, không gửi action.

Package ROS2 mới **r1_hand_gesture**, node **/hand_gesture**. Subscribe duy nhất sensor_msgs/Image từ /camera/color/image_raw với sensor-data QoS, không truy cập trực tiếp camera, không SDK robot và không điều khiển chuyển động.

Dùng mô hình dựng sẵn của Google, không huấn luyện lại. Cử chỉ hỗ trợ: Thumb_Up, Thumb_Down, Victory, Open_Palm, Closed_Fist, Pointing_Up, ILoveYou. Nhận tối đa2tay, 21landmarks/tay. Mặc định CPU, confidence threshold0.6, xử lý tối đa15FPS và giữ ảnh mới nhất thay vì xếp hàng dài; không hứa throughput thực tế15/30FPS.

## Chạy bằng ROS2

Giữ module camera hiện tại đang chạy. Không cần dừng marker detector; hai node cùng subscribe ảnh. Nạp lại môi trường để thấy package mới:

```bash
cd /home/daikai/r1-autonav-project
source /opt/ros/jazzy/setup.bash
source v2/ros2_ws/install/setup.bash
export PYTHONNOUSERSITE=1
ros2 launch r1_hand_gesture gesture.launch.py
```

Cửa sổ hiển thị cử chỉ, confidence và skeleton tay. Q/Esc/đóng cửa sổ để thoát node gesture, không đóng camera hoặc marker node riêng.

Không cửa sổ:

```bash
ros2 launch r1_hand_gesture gesture.launch.py view:=false
```

Hoặc node trực tiếp:

```bash
ros2 run r1_hand_gesture gesture_recognizer --ros-args -p view:=true
```

Hoặc Python tự nạp môi trường:

```text
python3 v2/hand_gesture.py
```

Đổi tham số ví dụ:

```bash
ros2 launch r1_hand_gesture gesture.launch.py score_threshold:=0.7 num_hands:=1 max_fps:=30.0
```

## Topics để chương trình khác subscribe

| Topic | Type | Nội dung |
|---|---|---|
| /hand_gesture/gesture | std_msgs/msg/String | Cử chỉ có điểm cao nhất trong các tay hợp lệ |
| /hand_gesture/confidence | std_msgs/msg/Float32 | Điểm của cử chỉ đã chọn, 0 khi không có kết quả hợp lệ |
| /hand_gesture/visible | std_msgs/msg/Bool | Có bàn tay trong kết quả hiện tại; true không bảo đảm cử chỉ đã phân loại |
| /hand_gesture/result | std_msgs/msg/String | JSON atomic: header gốc ảnh, status, hands, gesture, confidence |
| /hand_gesture/image | sensor_msgs/msg/Image | Ảnh có nhãn và landmarks, header gốc ảnh |
| /hand_gesture/status | std_msgs/msg/String | TRACKING, NO_HAND, STALE_CAMERA hoặc lỗi |

```bash
ros2 topic echo /hand_gesture/gesture
ros2 topic echo /hand_gesture/result
```

`None`: có bàn tay nhưng chưa có nhãn trong7cử chỉ đạt confidence. `No_Hand`: không thấy tay. `Stale`: camera hoặc kết quả quá cũ. `Error`: xử lý thất bại. Kết quảJSON chứa `hands` theo từng tay với handedness và21landmarks chuẩn hóa theo ảnh; landmarks không phải tọa độ tay so với thân robot. Handedness theo model; không flip ảnh trước inference trong node này.

Node không biến cử chỉ thành lệnh motor. Consumer tương lai cần đọc JSONstatus/header và xử lý stale/unknown, không dùng riêng nhãn cuối cùng như lệnh còn hiệu lực. Khi ảnh dừng, node xóa kết quả cũ và báo visible=false sau ngưỡng mặc định0.5s cộng chu kỳ watchdog.

## Cài đặt / môi trường

Đã cài và tải model trên máy hiện tại. Nếu cần tái tạo:

```text
python3 v2/setup_gesture.py
python3 v2/build.py
```

MediaPipe1.2.3 cài riêng tại v2/.venv-gesture, NumPy<2 và OpenCV hệ thống tương thích ROS cv_bridge. Setup dùng dependencies pin và --no-deps để không kéo bản pipOpenCV/NumPy mới gây xung đột Qt/ROS. Cài đặt chỉ sửa venv này, không nâng package toàn hệ thống hoặc môi trường SDK. Native ros2run/launch dùng bootstrap tự chọn interpreter riêng, không cần activate venv. Có thể đặt R1_GESTURE_PYTHON nếu thay vị trí môi trường.

Model `v2/models/gesture_recognizer.task`, asset float16/version1, checksum trong gesture_recognizer.sha256, được copy vào package share khi build. Kiểm tra SHA256 khi tải lại.

Nguồn chính thức:
- [Google Gesture Recognizer / Python](https://developers.google.com/edge/mediapipe/solutions/vision/gesture_recognizer?tab=Python).
- [Model dựng sẵn](https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/1/gesture_recognizer.task).

## Kiểm chứng hiện tại

- Build thành công, tổng20unittest đạt; kiểm tra RGBconversion, multiplehands, threshold, unknown/nohand và stale.
- Đã chạy nativeROSlaunch với processpublisher ảnh độc lập, mô hình thật nhận ảnh mẫu Thumb_Up của Google khoảng0.74; frameblank choNo_Hand và dừng ảnh choStale.
- Đã thử mô hình thật và render cửa sổ trên Qt offscreen với OpenCV hệ thống, không SDK motor.
- Chưa nghiệm thu nhận diện bàn tay trực tiếp trên luồng D415 hoặc benchmarkFPS; ánh sáng, độ xa, hướng bàn tay có thể ảnh hưởng.

## Viewer độc lập: subscribe camera và gesture

Giữ camera và gesture recognizer đang chạy. Có thể chạy recognizer với `python3 v2/start_gesture.py --no-view` để tránh hai cửa sổ. Viewer mới không chạy mô hình hoặc mở thiết bị camera, không cần môi trường MediaPipe riêng và không có SDK motor.

```text
python3 v2/view_gesture.py
```

Tương đương trong terminal đã source ROS:

```bash
ros2 run r1_hand_gesture gesture_viewer
```

Subscribe `/camera/color/image_raw` (Image) và `/hand_gesture/result` (String chứa JSON đầy đủ, không phải topic nhãn đơn `/hand_gesture/gesture`). Hiển thị video, nhãn, confidence, trái/phải và21landmarks. Viewer ghép theo frame_id và timestamp gốc: chỉ vẽ skeleton trên ảnh nguồn tương ứng trong buffer, tránh vẽ tay từ frame khác. Khi không có frame khớp, chờ; dữ liệu quá cũ hoặc camera mất sẽ không hiển thị kết quả cũ là hiện tại.

Đổi topic nếu cần:

```text
python3 v2/view_gesture.py --image-topic /camera/color/image_raw --gesture-topic /hand_gesture/result
```

Q/Esc/đóng cửa sổ chỉ tắt viewer, không tắt camera, recognizer hoặc follow đang chạy riêng. Các node khác hoạt động độc lập.

Sau bổ sung viewer:23unittest đạt. Đã thử nhận cả hai ROS topics với dữ liệu từ mô hình thật trên ảnh mẫu Thumb_Up, ghép timestamp và render cửa sổ Qt offscreen. Chưa nghiệm thu viewer trên luồng D415 thật trong lần thay đổi này.

Camera mặc định 640×480 ở 30 FPS; node gesture mặc định xử lý tối đa 30 FPS. Tốc độ thực tế phụ thuộc máy và thời gian suy luận. Có thể giảm bằng `--max-fps 15` khi chạy start_gesture.py.
