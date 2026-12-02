# Trạng thái v2 — 02/12/2026

**Người vận hành xác nhận: “v2 hoạt động tốt”.** Đây là mốc tham chiếu để tiếp tục phát triển. Công việc tiếp tục trong v2. Thư mục v1 đã được xóa theo yêu cầu người vận hành ngày 02/12/2026.

## Kiến trúc hiện tại

- Driver RealSense phát ảnh màu và CameraInfo qua ROS 2.
- `/marker_detector` subscribe dữ liệu camera, nhận diện ArUco và publish pose, distance, visible, status, ảnh chú thích.
- Pose ở `camera_color_optical_frame`: x phải, y xuống, z trước. `/marker/distance` là khoảng cách 3D từ camera đến marker, không phải từ gốc thân hoặc vỏ robot.
- `/marker_forward` là node riêng, subscribe `/marker/distance` và `/marker/visible`, dùng Unitree SDK gửi lệnh tiến. Camera/detector không tự khởi động node điều khiển.

## Cấu hình làm mốc

| Tham số | Giá trị |
|---|---|
| Camera profile yêu cầu | 640×480, 30 FPS |
| Marker | DICT_4X4_50, ID 0 |
| Cạnh ngoài hình vuông đen | 0.036 m (36 mm) |
| NIC robot | enp4s0 |
| FSM được phép gửi lệnh tiến | 811 — LOCOMOTION |
| Tốc độ tiến | 0.5 m/s, giống mặc định script bàn phím |
| Thời gian mỗi yêu cầu tiến | 1 giây |
| Ngưỡng kích hoạt | distance > 0.5 m |
| Khoảng nghỉ sau yêu cầu dừng | 0.5 giây, chờ số đo mới trước nhịp tiếp |
| Tuổi dữ liệu tối đa của node tiến | 0.5 giây |

Tốc độ **0.5 m/s**, không phải 0.5 mm/s. Node yêu cầu dừng sớm khi distance <= threshold, mất marker hoặc dữ liệu quá hạn. Một lệnh vận tốc không đồng nghĩa đúng một bước chân. Script không tự chuyển FSM; FSM khác 811 hoặc lỗi SDK không được chấp nhận sẽ khóa node và cần xử lý rồi khởi động lại.

## Lệnh khởi chạy làm mốc

Nạp môi trường trong terminal dùng ROS CLI:

```bash
cd /home/daikai/r1-autonav-project
source /opt/ros/jazzy/setup.bash
source v2/ros2_ws/install/setup.bash
export PYTHONNOUSERSITE=1
```

Camera và nhận diện:

```bash
ros2 launch r1_marker_camera camera_marker.launch.py \
  color_profile:=640x480x30 \
  marker_size:=0.036 \
  view:=true
```

Tương đương bằng Python, tự nạp môi trường:

```bash
python3 v2/run.py --marker-size 0.036
```

Module tiến chạy ở terminal riêng, khi đã có dữ liệu marker:

```bash
python3 v2/marker_forward.py \
  --interface enp4s0 \
  --speed 0.5 \
  --duration 1 \
  --threshold 0.5 \
  --hardware \
  --allow-code-127
```

Không chạy cùng nguồn lệnh motor khác. Bỏ --hardware để thử logic mà không gửi lệnh SDK. Ctrl+C cố gửi lệnh dừng nếu có nhịp đang chạy; vẫn giữ remote/E-stop khi thử phần cứng.

## Phạm vi xác nhận

Người vận hành báo v2 hoạt động tốt. Chưa ghi riêng số đo FPS thực tế, sai số khoảng cách, quãng đường dừng, độ trễ hoặc tỷ lệ tracking của lượt thử. Không suy diễn mốc này thành chứng nhận an toàn hay nghiệm thu các chỉ số chưa đo.

`--allow-code-127` là profile tương thích đã chọn. Mã 127 vẫn được báo là kết quả RPC chưa xác nhận, không đổi thành SDK thành công. Threshold 0.5m là điều kiện tạo/yêu cầu dừng lệnh, không bảo đảm robot vật lý dừng chính xác tại 0.5m.

Mốc kiểm tra phần mềm gần nhất: build thành công, 16 unittest đạt. Không thay đổi code điều khiển trong lần ghi chú này.
