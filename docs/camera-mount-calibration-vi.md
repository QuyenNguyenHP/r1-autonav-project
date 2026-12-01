# D415 trên đầu R1: kết quả kiểm tra và bước tiếp theo

Người vận hành xác nhận dùng gá d415_cover_v3 và camera nhìn thẳng.

## Nguồn đã kiểm tra

- MuJoCo: `/home/daikai/Robot Unitree/unitree_mujoco/unitree_robots/r1/R1_C++.xml`.
- URDF tìm thấy: `/home/daikai/Robot Unitree/R1_human_motion_retargeting/models/source/R1.urdf`.
- Gá: `/home/daikai/R1-Head/Camera_Mount/d415_cover_v3.stl`.
- Thông số tạo gá: `/home/daikai/R1-Head/Camera_Mount/build_cover_v3.py`.

URDF có chuỗi pelvis_link → waist_roll_link → waist_yaw_link → head_pitch_link → head_yaw_link. Đầu có hai khớp quay trong URDF; phải xác nhận model này khớp robot thực tế. MuJoCo gộp mesh đầu vào torso_link, không mô hình hóa hai khớp đầu tương ứng.

Gốc pelvis_link được đề xuất làm gốc base_link của AutoNav; đây là quy ước cần đối chiếu với firmware, không phải thông tin đã nghiệm thu.

## CAD cho biết gì?

Script tạo gá dùng hệ head_yaw_link.STL, đơn vị mm: x trước, y trái, z lên. Khoang D415: mặt sau x=91 mm, chiều sâu 20 mm, đáy z=8 mm, cao 23 mm, rộng 99 mm và đặt giữa theo y.

Suy ra tâm hình học vỏ danh nghĩa tại (101, 0, 19.5) mm trong hệ mesh đầu. Đây KHÔNG phải gốc camera_link hoặc tâm quang học camera màu. Không dùng trực tiếp tọa độ này làm TF đã hiệu chuẩn. Cần xác nhận đơn vị, trục và đăng ký mesh gá với link URDF, sau đó xác định gốc camera theo driver/CAD cảm biến hoặc đo hiệu chuẩn.

## Trình tự kiểm tra

1. Chạy camera và Phase 1 ở dry run với marker_size:=0.036.
2. Kiểm tra ROS_DOMAIN_ID và môi trường ROS ở cùng các terminal nếu không thấy node của nhau.
3. Kiểm tra `ros2 topic list -t`, `ros2 topic info /joint_states -v`, `ros2 topic echo /joint_states --once` và TF camera. Không có joint_states thì chưa chạy được chuỗi động đúng khi đầu/eo chuyển động.
4. Xác nhận nguồn joint feedback thật, tên khớp, đơn vị radian và dấu góc. Không tự publish góc bằng 0 để giả làm trạng thái robot thật.
5. Tạo robot_state_publisher cho model tương thích và thêm fixed transform head_yaw_link → camera_link đã đo. Giữ TF nội bộ RealSense do driver cung cấp, tránh tạo trùng.
6. Xác minh lookup base_link → camera_color_optical_frame theo timestamp ảnh.
7. Đặt marker phía trước, trái, phải; so vị trí với thước. Mất marker phải ngừng xuất target mới và controller về IDLE.

Nếu cần thử phần mềm với góc khớp giả định bằng 0, phải tạo chế độ dry run riêng có nhãn rõ; không coi đó là cấu hình cho robot chuyển động.

Chưa cấu hình TF tự động vì chưa có feedback khớp thật và extrinsics đến gốc camera của driver. Không bật hardware motion trong bước hiệu chuẩn.
