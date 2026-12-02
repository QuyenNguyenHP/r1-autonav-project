# Ba script khởi chạy độc lập

Chạy từ `/home/daikai/r1-autonav-project`. Các script tự nạp ROS, không cần source hoặc activate venv thủ công. Dừng các launcher cũ trước để tránh trùng camera/marker detector.

## Terminal1 — Camera

```text
python3 v2/start_camera.py
```

Chạy /camera, phát RGB + CameraInfo, yêu cầu640x480x30. Không chạy nhận diện, gesture hoặc SDK. Đổi profile bằng --color-profile.

## Terminal2 — Follow marker

Thử logic, không gửi SDK:

```text
python3 v2/start_follow.py
```

Thử phần cứng với profile127 đã chọn:

```text
python3 v2/start_follow.py --hardware --allow-code-127
```

Script chạy /marker_detector và /marker_forward, không khởi động camera. Cửa sổ marker mặc định mở. Node tiến dùng dữ liệu marker, kiểm tra FSM811 và gửi yêu cầu tiến0.5m/s trong1s khi distance>0.5m, sau đó yêu cầu zero, nghỉ0.5s và chờ số đo mới. Mất marker/stale/ngưỡng<=0.5m yêu cầu dừng sớm. Không tự xoay hoặc tránh vật cản. Khoảng cách tính từ camera, không phải khoảng hở thân robot. Không bảo đảm dừng vật lý chính xác ởngưỡng.

Marker mặc định cạnh đen36mm. Nếu đã in bản A4 cạnh đen15cm, phải dùng:

```text
python3 v2/start_follow.py --marker-size 0.15 --hardware --allow-code-127
```

Tham số: --interface, --marker-size, --marker-id, --speed (m/s), --duration (s), --threshold (m), --rest (s), --no-view.

Cờ --hardware có thể khiến robot tiến ngay khi dữ liệu đủ điều kiện. Giữ robot locomotion811 và người trực remote/E-stop, không chạy keyboard controller cùng lúc. Mã127 vẫn là outcome chưa xác nhận; không tự đổi thành thành công. Không khởi động marker detector riêng nếu đã chạy scriptfollow.

Ctrl+C tắt nhóm follow; đóng cửa sổ marker cũng yêu cầu tắt cả nhóm. Forward gửi zero best effort nếu đang có nhịp hoạt động. Không dùng cleanup thay E-stop.

## Terminal3 — Hand gesture

```text
python3 v2/start_gesture.py
```

Chạy /hand_gesture và /gesture_actions. Mặc định preview/dry run: cử chỉ ổn định tự tạo yêu cầu nhưng chưa gửi robot. Thêm --hardware để tự gửi arm action khi nhận diện ổn định 0,7 giây; dừng follow trước. Xem GESTURE_ACTIONS.md. Không khởi động camera hoặc follow. Đổi bằng --score, --num-hands, --max-fps, --topic, --no-view. Dừng gesture không tự dừng follow; muốn dừng robot thì dừng nhóm follow hoặc dùng remote/E-stop.

## Khởi chạy tương đương bằng ROS2

Sau source môi trường:

```bash
ros2 launch r1_marker_camera camera.launch.py
ros2 launch r1_marker_camera follow.launch.py marker_size:=0.15 dry_run:=false allow_code_127:=true
ros2 launch r1_hand_gesture gesture_actions.launch.py
```

Các lệnh camera/follow/gesture là các lựa chọn module; không chạy follow cùng chế độ arm action phần cứng. Chọn marker_size theo bản in thật; ví dụ0.15 chỉ dùng cho cạnh đen15cm.

Đã build và20unittest đạt. Đã thử start_follow bằng ảnh/CameraInfo tổng hợp qua ROS ở domain riêng: có đúng detector+forward, không tạo camera hoặc gesture trùng; nhận telemetry tiến trong dry run và shutdown sạch. Không gửi lệnh robot thật trong lần thay đổi này.

## Viewer gesture riêng (tùy chọn)

Nếu muốn tách nhận diện và hiển thị: terminal gesture dùng `python3 v2/start_gesture.py --no-view`, rồi chạy viewer ở terminal khác bằng `python3 v2/view_gesture.py`. Viewer chỉ subscribe ảnh/kết quả, không chạy inference lần nữa. Không cần bật follow để xem gesture.
