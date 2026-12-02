# Script tiến khi marker xa hơn ngưỡng

Node `/marker_forward` subscribe `/marker/distance` (Float32, mét) và `/marker/visible` (Bool). Topic distance của detector v2 là khoảng cách 3D từ camera màu tới marker, không phải khoảng cách từ gốc thân. Node không dùng `ros2 topic echo` để parse chuỗi: nó subscribe ROS trực tiếp.

Điều kiện: visible=true, hai topic mới trong0.5s, distance hữu hạn và >0.5m. Khi thỏa, đọc FSM bằng RPC7001 và chỉ gửi nếu FSM811. Không tự chuyển mode hoặc điều khiển cổ/eo.

SDK gửi `SetVelocity(speed_mps,0,0,duration)` một lần. Sau duration, gửi zero một lần rồi nghỉ rest giây và chờ số đo distance mới. Mấtmarker, data cũ hoặc distance<=threshold yêu cầu stop sớm. Đây là vận tốc thân theo hướng robot, không phải lệnh đúng một bước chân. Không tự xoay theo marker và không có obstacle avoidance.

## Đơn vị hiện tại — như script bàn phím

Theo yêu cầu cập nhật, mặc định là **0.5m/s**, duration1giây, tương ứng `SetVelocity(0.5,0,0,1)` như script bàn phím. Đây là vận tốc lớn hơn cấu hình 0.5mm/s trước đó 1000lần. Dịch chuyển danh nghĩa trong1s là0.5m, không phải một bước chân được xác định. Quãng đường dừng thật chưa được đo; distance<=threshold chỉ yêu cầu zero, không bảo đảm robot không vượt quá ngưỡng vật lý.

`--speed` tính bằng m/s. `--speed-mm-s` vẫn có cho nhu cầu tốc độ rất thấp, nhưng không được truyền đồng thời cả hai.

## Chạy

Giữ camera + detector ROS của v2 đang chạy. Không chạy cùng keyboard controller hoặc nguồn lệnh motor khác. Dùng máy kết nối Ethernet R1 và robot đã vào locomotion811. Có bảo vệ và người trực remote/E-stop.

Thử logic, không gửi SDK:

```text
python3 v2/marker_forward.py --speed 0.5 --duration 1 --threshold 0.5
```

Thử phần cứng:

```text
python3 v2/marker_forward.py --interface enp4s0 --speed 0.5 --duration 1 --threshold 0.5 --hardware
```

Mặc định SDK code khác0 khóa node và cố gửi zero. R1 của người vận hành trước đây trả127; nếu tiếp tục theo profile đã chọn trước đó thì thêm `--allow-code-127`. Nó vẫn cảnh báo outcome unconfirmed, không đánh dấu thành công, không bỏ kiểm tra stale/visibility/FSM. Không retry lệnh tiến tự động sau lỗi khác127.

Thay tham số tốc độ/thời gian ngay trong command, ví dụ speed1mm/s và duration2s:

```text
python3 v2/marker_forward.py --speed-mm-s 1 --duration 2 --hardware
```

Duration được firmware xử lý và phải nghiệm thu; khi duration nguyên sẽ serialize integer cho phù hợp mẫu Move của SDK. Ctrl+C cố gửi zero nếu có nhịp đang hoạt động; cleanup/process watchdog không thay E-stop, không bảo đảm dừng khi mất mạng/process kill.

## SDK và ROS

Đã tạo môi trường riêng v2/.venv-sdk, độc lập với phiên bản cũ. Nếu cài lại: `python3 v2/setup_sdk.py`. Wrapper tự nạp ROS và SDK từ R1_SDK_PATH, mặc định /home/daikai/unitree_sdk2_python; CycloneDDS native từ CYCLONEDDS_HOME, mặc định /home/daikai/cyclonedds/install.

Node cũng đăng ký executable `ros2 run r1_marker_camera marker_forward`; mặc định dry_run=true. Với ros2 run phần cứng, terminal cần môi trường SDK thích hợp ngoài ROS; wrapper Python trên xử lý phần này sẵn.

Quan sát:

```text
ros2 topic echo /marker_forward/status
ros2 topic echo /marker_forward/command
```

Command là telemetry lệnh yêu cầu, không phải phản hồi chuyển động. Float32 distance không có source timestamp, freshness dựa thời điểm nhận cộng heartbeat visible; dùng detectorv2 đáng tin cậy, không replay file distance cũ như nguồn live.

Đã kiểm tra SDK/ROS imports, unit tests với client giả: one-shot/timer, stop sớm, stale, FSMkhác811, NaN, lỗi127, cấu hình tốcđộ/thờigian và shutdown. Chưa thử chuyểnđộng thật.
