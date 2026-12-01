# Phase 1 — Robot đi theo marker ArUco

## Mục đích

Phase 1 giúp robot Unitree R1 nhận biết một marker ArUco đã chọn qua camera RealSense D415, xoay về phía marker và tiến lại gần. Robot cố giữ khoảng cách mục tiêu bằng cách tiến hoặc dừng; phiên bản này không tự lùi khi marker tiến sát robot.

Khoảng cách thử nghiệm ban đầu là **1,5 m tính từ gốc base_link**, không phải khoảng hở từ vỏ robot tới người. Mục tiêu 0,6 m trong kế hoạch chỉ được thử sau khi đo quãng đường dừng và hiệu chỉnh các ngưỡng bảo vệ.

## Phase này sẽ làm những việc gì?

1. **Đọc hình ảnh và dữ liệu khoảng cách:** nhận ảnh màu, depth đã căn chỉnh với ảnh màu và thông số camera từ RealSense ROS 2.
2. **Tìm đúng marker:** mặc định dùng bộ ArUco DICT_4X4_50, ID 0. Kích thước cạnh hình vuông đen mặc định là 0,15 m; phải thay bằng kích thước đo thực tế.
3. **Ước lượng vị trí marker:** dùng các góc marker và thông số camera để tính vị trí 3D; đối chiếu với depth để loại kết quả không phù hợp. Dùng TF đã hiệu chuẩn để đổi vị trí sang hệ tọa độ thân robot `base_link`.
4. **Tạo lệnh đi theo:** khi marker ở xa và gần hướng phía trước, yêu cầu robot tiến; khi lệch trái/phải, yêu cầu xoay tương ứng. Lệch quá nhiều thì chỉ xoay. Đến vùng khoảng cách mục tiêu thì ngừng tiến. Không yêu cầu lùi hoặc đi ngang.
5. **Kiểm tra điều kiện trước khi cho đi:** dữ liệu phải mới, marker phải hợp lệ và vùng depth phía trước phải đủ thông tin, không có vật thể quá gần. Giới hạn tốc độ tiến, tốc độ xoay và mức tăng tốc lệnh.
6. **Yêu cầu dừng khi có lỗi:** mất marker, dữ liệu cũ, depth không hợp lệ hoặc có vật cản gần làm bộ điều khiển gửi lệnh bằng không và hủy enable. Khi dữ liệu trở lại, người vận hành phải enable lại. Bridge có watchdog riêng để dừng nếu không còn nhận được lệnh mới.
7. **Chuyển lệnh sang Unitree SDK:** trong chế độ phần cứng, bridge gọi giao diện vận tốc high-level của firmware. Firmware phụ trách dáng đi và giữ thăng bằng. Chương trình không tự chuyển FSM hoặc gọi Start.
8. **Hỗ trợ kiểm tra và ghi dữ liệu:** cung cấp các topic vị trí mục tiêu, khoảng cách vật cản, trạng thái và lệnh vận tốc để quan sát; có hướng dẫn ghi rosbag phục vụ đo độ trễ và đánh giá thử nghiệm. Ghi rosbag là thao tác riêng, không tự bật khi launch.

## Một ví dụ hoạt động

Người vận hành đặt marker phía trước robot ở khoảng cách lớn hơn 1,5 m, kiểm tra dữ liệu camera/TF, sau đó arm bridge và enable bộ điều khiển. Robot được yêu cầu tiến chậm về phía marker. Nếu marker dịch sang trái, robot được yêu cầu xoay trái. Nếu che marker, hệ thống yêu cầu dừng; bỏ vật che không làm robot tự chạy lại.

## Đã triển khai trong repository

- Package ROS 2 `r1_autonav` gồm ba node: `perception`, `control` và `bridge`.
- `control` tích hợp bộ điều khiển đi theo và kiểm tra safety của MVP.
- Launch mặc định **dry run**, không kết nối SDK Unitree và không gửi lệnh tới robot.
- Khởi động ở trạng thái IDLE; arm bridge và enable điều khiển là hai thao tác riêng.
- Giới hạn thử nghiệm: tiến tối đa 0,15 m/s, xoay tối đa 0,25 rad/s; không phải giới hạn an toàn đã được nghiệm thu.
- Đã build trên Ubuntu 24.04 / ROS 2 Jazzy. Năm bài kiểm tra tự động đã đạt, bao gồm điều khiển, watchdog, phát hiện marker tổng hợp và loại depth sai. Đã kiểm tra ba node khởi động và tắt bình thường.

## Chưa hoàn thành trên phần cứng

Chưa nghiệm thu camera D415 thực tế, thông số gắn camera/TF, kết nối SDK với R1, phiên bản firmware, trạng thái vận hành, hành vi hết hạn lệnh, E-stop hoặc quãng đường dừng thật. Các bài kiểm tra phần mềm không chứng minh robot đã đi theo marker an toàn ngoài thực tế.

Depth hiện chỉ kiểm tra một vùng trung tâm ảnh để yêu cầu dừng khi vật thể quá gần hoặc thông tin không đủ. Chưa có mô hình kiểm tra toàn bộ thân robot và vùng quét khi xoay; chưa có khả năng tự tìm đường vòng qua vật cản.

Phase này chưa gồm nhận diện khuôn mặt, đi theo người không có marker, SLAM, lập bản đồ, Nav2, điều hướng waypoint, điều khiển giọng nói hoặc huấn luyện PPO. Những chức năng đó thuộc các giai đoạn sau.

## Cách bắt đầu kiểm tra

Tại thư mục gốc dự án:

```bash
./scripts/phase1.sh
```

Lệnh trên chạy dry run. Khi chưa có camera, TF và dữ liệu hợp lệ, hệ thống giữ IDLE và xuất lệnh bằng không.

Hướng dẫn chi tiết để cài phụ thuộc, cấu hình camera, kiểm tra dữ liệu, arm/enable và thử phần cứng có bảo vệ nằm trong [hướng dẫn triển khai](phase1-deployment.md). Kế hoạch gốc nằm trong [tài liệu dự án](../r1-autonav-project-plan.md).
