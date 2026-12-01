# Marker thử nghiệm Phase 1

File `aruco_4x4_50_id0.png`: ArUco DICT_4X4_50, ID 0, có lề trắng.

In trên giấy phẳng, không cắt mất lề trắng. Đo cạnh ngoài của hình vuông đen sau khi in; không tính lề trắng. File PNG không đảm bảo kích thước in vật lý.

Cấu hình mặc định dùng cạnh đen 0,15 m. Nếu cạnh đo được khác, khởi động bằng `./scripts/phase1.sh marker_size:=KICH_THUOC_MET`.

Chưa có TF camera → base_link thì `/target/pose` chưa được xuất dù marker xuất hiện trong ảnh. Giữ dry run trong quá trình kiểm tra.
