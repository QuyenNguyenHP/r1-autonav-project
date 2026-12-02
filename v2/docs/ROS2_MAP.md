# Sơ đồ script, node và topic của v2

Sơ đồ dựa trên mã nguồn hiện tại của **v2**, không phải ảnh chụp graph đang chạy. Không phải mọi node đều được khởi động cùng lúc. Thư mục `v1` đã được xóa theo yêu cầu người vận hành; `Reference/` là script tham khảo SDK, không thuộc launch vận hành v2.

**[Mở sơ đồ SVG để phóng to](ros2_flow.svg)**. Nguồn sơ đồ: [ros2_flow.dot](ros2_flow.dot).

- Hộp xanh: script khởi chạy và node xử lý.
- Hộp vàng: topic ROS 2 chứa dữ liệu, không phải chương trình.
- Hộp xanh lá: consumer/viewer tùy chọn.
- Mũi tên đi từ publisher tới topic, rồi từ topic tới subscriber.
- Mũi tên đỏ: lệnh SDK/DDS tới robot, chỉ khi bật hardware.

## 1. Luồng chính

```mermaid
flowchart TB
  S1["start_camera.py"] -. "khởi động" .-> C["Node /camera"]
  C --> I["/camera/color/image_raw - Image"]
  C --> K["/camera/color/camera_info - CameraInfo"]
  S2["start_follow.py"] -. "khởi động" .-> M["Node /marker_detector"]
  S2 -. "khởi động" .-> F["Node /marker_forward"]
  I --> M
  K --> M
  M --> D["/marker/distance - Float32"]
  M --> V["/marker/visible - Bool"]
  M --> P["/marker/pose - PoseStamped"]
  M --> MI["/marker/image - Image"]
  M --> MS["/marker/status - String"]
  D --> F
  V --> F
  F --> FT["/marker_forward/status + /marker_forward/command"]
  F -->|"SDK/DDS, chỉ khi --hardware"| R["R1 locomotion"]
  S3["start_gesture.py"] -. "khởi động" .-> G["Node /hand_gesture"]
  I --> G
  G --> GR["/hand_gesture/result - JSON String"]
  S3 -. "khởi động" .-> A["Node /gesture_actions"]
  G -->|"Auto gesture: action_request"| A
  GR -->|"kiểm tra gesture"| A
  A -->|"action_status"| G
  A -->|"Auto + hardware, arm SDK"| R
  G --> GX["gesture, confidence, visible, status, image"]
  S4["view_gesture.py"] -. "khởi động" .-> GV["Node /gesture_viewer"]
  I --> GV
  GR --> GV
  GV --> W["Cửa sổ video + nhãn + skeleton"]
  I --> VV["view_video.py → /video_viewer"]
  P --> L["/marker_listener → in terminal"]
  V --> L
```

Script khởi chạy gọi ROS launch hoặc executable; **chính node** mới publish/subscribe topic. Topic không chạy model, không giữ một chương trình đang chạy và không tự điều khiển robot.

## 2. Từng script khởi động gì?

Tất cả đường dẫn dưới đây tính từ thư mục `v2/`.

| Script | Node được khởi động | Mục đích / ghi chú |
|---|---|---|
| `start_camera.py` | `/camera` | Driver D415; không detector, gesture hoặc motor |
| `start_follow.py` | `/marker_detector` + `/marker_forward` | Dùng camera đã chạy; mặc định dry run; `--hardware` mới gửi SDK |
| `start_gesture.py` | `/hand_gesture` + `/gesture_actions` | GUI chọn preset; Cử chỉ ổn định tự yêu cầu arm action, mặc định dry run |
| `hand_gesture.py` | `/hand_gesture` | Chỉ nhận diện gesture, không khởi động action node |
| `view_gesture.py` | `/gesture_viewer` | Chỉ nhận ảnh + JSON gesture để hiển thị; không inference |
| `view_video.py` | `/video_viewer` | Chỉ nhận Image để hiển thị; có thể đổi topic bằng --topic |
| `run.py` | `/camera` + `/marker_detector` | Launch gộp camera/marker; --no-camera thì chỉ detector; không forward |
| `marker_forward.py` | `/marker_forward` | Chỉ node tiến, cần detector/camera đang chạy; mặc định dry run |
| `ros2.py` | Tùy lệnh ROS CLI | Wrapper nạp môi trường cho node list, echo, hz, run, launch... |
| `build.py` | Không có node vận hành | Build workspace bằng colcon |
| `test.py` | Node thử nghiệm trong domain riêng | Chạy kiểm tra; không phải launcher vận hành robot |
| `setup_sdk.py` | Không có node | Chuẩn bị môi trường Unitree SDK riêng |
| `setup_gesture.py` | Không có node | Chuẩn bị MediaPipe và mô hình dựng sẵn |
| `runtime.py` | Không có node | Thư viện nạp môi trường cho các script Python |

`marker_listener` là executable mẫu, không có wrapper riêng: chạy `ros2 run r1_marker_camera marker_listener`.

### Launch tương ứng

| Launch | Nhóm node |
|---|---|
| `r1_marker_camera camera.launch.py` | camera |
| `r1_marker_camera marker.launch.py` | marker_detector |
| `r1_marker_camera camera_marker.launch.py` | camera + marker_detector |
| `r1_marker_camera follow.launch.py` | marker_detector + marker_forward |
| `r1_hand_gesture gesture.launch.py` | hand_gesture |
| `r1_hand_gesture gesture_actions.launch.py` | hand_gesture + gesture_actions |

Không chạy `run.py` đồng thời với `start_camera.py` + `start_follow.py`: sẽ trùng camera/detector. Chọn một cách tổ chức.

## 3. Topic camera

| Topic | Message type | Publisher | Subscriber v2 mặc định | Dữ liệu dùng làm gì? |
|---|---|---|---|---|
| `/camera/color/image_raw` | sensor_msgs/msg/Image | `/camera` | `/marker_detector`, `/hand_gesture`, `/video_viewer`, `/gesture_viewer` | Ảnh màu; nhận diện hoặc hiển thị |
| `/camera/color/camera_info` | sensor_msgs/msg/CameraInfo | `/camera` | `/marker_detector` | K, D và kích thước/frame ảnh để solvePnP |

Node gesture không cần CameraInfo để phân loại cử chỉ; viewer không cần calibration. Ảnh camera dùng sensor-data/best-effort QoS.

Driver/ROS có thể phát thêm `/camera/color/metadata`, `/camera/extrinsics/depth_to_color`, `/tf_static`, `/rosout`, `/parameter_events` tùy cấu hình. Các thuật toán v2 hiện tại không subscribe các topic phụ này. Mỗi node ROS có thể tự có log, parameter events và parameter services; đó là hạ tầng ROS, không phải output nhận diện.

## 4. Topic marker

Publisher của cả năm topic là **`/marker_detector`**.

| Topic | Message type | Dữ liệu | Subscriber v2 hiện có |
|---|---|---|---|
| `/marker/pose` | geometry_msgs/msg/PoseStamped | Position + quaternion, header gốc ảnh | `/marker_listener` |
| `/marker/distance` | std_msgs/msg/Float32 | sqrt(x²+y²+z²), mét từ camera | `/marker_forward` |
| `/marker/visible` | std_msgs/msg/Bool | Marker có pose hợp lệ hiện tại | `/marker_forward`, `/marker_listener` |
| `/marker/status` | std_msgs/msg/String | TRACKING hoặc lý do chờ | CLI echo / consumer tùy chọn |
| `/marker/image` | sensor_msgs/msg/Image | Ảnh có ID, khung, trục, tọa độ | Viewer Image tùy chọn |

Pose ở **camera_color_optical_frame**: x phải, y xuống, z trước. Không phải hệ thân. Forward hiện **không dùng pose x/y/z để xoay**; chỉ đọc distance và visible để quyết định tiến thẳng.

## 5. Topic follow và đường điều khiển robot

Publisher: **`/marker_forward`**.

| Topic | Message type | Nội dung | Consumer mặc định |
|---|---|---|---|
| `/marker_forward/status` | std_msgs/msg/String | WAITING, MOVING, REST, STOP, FAULT | CLI / logger tùy chọn |
| `/marker_forward/command` | geometry_msgs/msg/TwistStamped | Telemetry vận tốc được yêu cầu, frame base_link | CLI / logger tùy chọn |

**Robot không subscribe `/marker_forward/command` trong code này.** Node gọi `LocoClient.SetVelocity(vx,0,0,duration)` qua Unitree SDK/DDS khi --hardware. Topic command chỉ ghi nhận yêu cầu, không phải phản hồi xác nhận robot đã đi. Dry run vẫn có thể publish telemetry nhưng không gọi SDK vận tốc.

Forward kiểm tra dữ liệu còn mới, marker visible, distance > threshold và FSM811 trước nhịp tiến. Khi hết duration hoặc mất điều kiện, yêu cầu zero. Cấu hình hiện tại: speed0.5m/s, duration1s, threshold0.5m, rest0.5s; có thể đổi bằng tham số. Mã127 chỉ được tiếp tục khi có cờ tương thích rõ ràng và vẫn chưa xác nhận thực thi.

Cập nhật: start_gesture.py đã có node gesture_actions tự gửi arm action khi cử chỉ ổn định và bật --hardware. Xem [GESTURE_ACTIONS.md](../GESTURE_ACTIONS.md). Node này chặn khi follow đang bật; không chạy hai nguồn lệnh đồng thời.

## 6. Topic hand gesture

Publisher của cả sáu topic: **`/hand_gesture`**.

| Topic | Message type | Nội dung | Subscriber v2 hiện có |
|---|---|---|---|
| `/hand_gesture/result` | std_msgs/msg/String | JSON atomic: header, status, các tay, nhãn, confidence, landmarks | `/gesture_viewer`, `/gesture_actions` |
| `/hand_gesture/gesture` | std_msgs/msg/String | Nhãn cử chỉ có điểm cao nhất | CLI / consumer tùy chọn |
| `/hand_gesture/confidence` | std_msgs/msg/Float32 | Điểm cử chỉ đã chọn | CLI / consumer tùy chọn |
| `/hand_gesture/visible` | std_msgs/msg/Bool | Có bàn tay trong kết quả hiện tại | CLI / consumer tùy chọn |
| `/hand_gesture/status` | std_msgs/msg/String | TRACKING, NO_HAND, STALE_CAMERA hoặc lỗi | CLI / consumer tùy chọn |
| `/hand_gesture/image` | sensor_msgs/msg/Image | Ảnh đã vẽ khớp/nhãn cử chỉ | Viewer Image tùy chọn |

`None` là có tay nhưng chưa phân loại được cử chỉ hợp lệ; `No_Hand` là không có tay; `Stale` là dữ liệu hết hạn. `visible=true` không bảo đảm có một trong bảy nhãn hợp lệ.

## 7. Các viewer lấy gì?

| Viewer | Subscribe mặc định | Hiển thị | Publish output nghiệp vụ? |
|---|---|---|---|
| `/video_viewer` | `/camera/color/image_raw` | Video gốc | Không |
| `/gesture_viewer` | `/camera/color/image_raw` + `/hand_gesture/result` | Video + nhãn + confidence + skeleton, ghép theo timestamp/frame | Không |
| `/marker_listener` | `/marker/pose` + `/marker/visible` | Tọa độ mới, hợp lệ trong terminal | Không |

`video_viewer` có thể đổi topic sang `/marker/image` hoặc `/hand_gesture/image`; khi đó nhận ảnh chú thích sẵn. `gesture_viewer` hiện nhận JSON đầy đủ **result**, không phải topic nhãn đơn **gesture**; viewer không chạy MediaPipe lần nữa.

## 8. Cách vận hành ít nhầm nhất

Terminal1:

```text
python3 v2/start_camera.py
```

Terminal2, chỉ khi muốn thử robot thực tế, có bảo vệ và người trực remote/E-stop:

```text
python3 v2/start_follow.py --hardware --allow-code-127 --marker-size 0.15
```

Ví dụ trên dành cho marker cạnh đen15cm. Nếu marker36mm, dùng0.036. Bỏ --hardware để thử logic.

Terminal3:

```text
python3 v2/start_gesture.py --no-view
```

Terminal4, viewer độc lập tùy chọn:

```text
python3 v2/view_gesture.py
```

Không cần bật follow để xem gesture. Dừng viewer hoặc gesture không tự dừng forward đang chạy riêng. Muốn dừng robot cần dừng nhóm follow hoặc dùng remote/E-stop theo quy trình thử.

## Cập nhật tự động / arm action

Node `/hand_gesture` có thể phát thêm `/hand_gesture/action_request` (JSON String) khi nhận diện cử chỉ ổn định 0,7 giây và node action READY. Giữ nguyên tay chỉ gửi một lần; NO_HAND 0,7 giây mở lại cùng cử chỉ. Node `/gesture_actions` subscribe request + result, kiểm tra gesture mới/mapping/FSM/danh sách firmware/cooldown, publish `/hand_gesture/action_status` và chỉ gọi SDK arm ExecuteAction khi bật hardware. Mặc định dry run. Xem hướng dẫn preset trước khi vận hành.
