# Hand gesture → arm action tự động

Đã tích hợp vào **v2/start_gesture.py**. Camera vẫn chạy riêng. **Nhận diện cử chỉ ổn định sẽ tự tạo yêu cầu hành động, không cần nhấn Space.** Mặc định vẫn là dry run; thêm `--hardware` để gửi đến robot thật.

## Chạy

Dừng start_follow.py/marker_forward và nguồn điều khiển khác trước khi sử dụng arm action. Node sẽ chặn yêu cầu nếu thấy publisher /marker_forward/command để tránh chạy cùng follow. Robot đã ở locomotion811, có bảo vệ phù hợp và người trực remote/E-stop, hai tay có không gian hoạt động.

Terminal camera:

```text
python3 v2/start_camera.py
```

Thử giao diện và mapping, không gửi lệnh robot:

```text
python3 v2/start_gesture.py
```

Điều khiển robot thật, tự động thực hiện theo cử chỉ:

```text
python3 v2/start_gesture.py --hardware --interface enp4s0
```

Giữ cử chỉ ổn định ít nhất **0,7 giây**. Khi node action báo READY, hệ thống tự gửi hành động tương ứng. Giữ nguyên cử chỉ chỉ gửi **một lần**. Để lặp lại, đưa tay ra khỏi ảnh ít nhất **0,7 giây** rồi đưa vào lại; hoặc đổi sang cử chỉ khác. Mất camera hoặc nhận diện chập chờn không tự mở lại cùng cử chỉ.

Cooldown mặc định **8 giây** sau mỗi yêu cầu đã xử lý. Trong lúc bận, hệ thống không xếp hàng cử chỉ. Khi READY lại, cần giữ cử chỉ ổn định đủ thời gian. Cooldown là khoảng chờ, không phải xác nhận firmware đã hoàn thành hành động. Timeout phản hồi `ExecuteAction` (mã `3104`) được báo `UNCONFIRMED`: không gửi lại, chờ cooldown rồi nhận cử chỉ mới. Những lỗi khác vẫn khóa gửi tiếp để kiểm tra. Timeout arm RPC mặc định 10 giây giống script tham chiếu, chỉnh bằng `--rpc-timeout`.

Trong cửa sổ chính: **Space tạm ngừng gửi tự động**, **R tiếp tục**. Tạm ngừng không hủy hành động robot đã nhận. Có thể chạy tự động không mở cửa sổ bằng `--no-view`. Chỉnh thời gian nhận diện bằng `--stable-time 1.0` (giây, tối thiểu 0,3).

Muốn dùng lại cách nhấn Space, thêm `--manual` (cần cửa sổ khi điều khiển robot thật). Nếu chỉ cần nhận diện không có module action, dùng `python3 v2/hand_gesture.py` hoặc launch gesture.launch.py.

## Preset1 — Social (mặc định)

| Gesture | ID | Hành động |
|---|---:|---|
| Thumb_Up | 18 | High Five |
| Thumb_Down | 22 | Refuse |
| Victory | 17 | Clap, firmware gọi clamp |
| Open_Palm | 15 | Both Hands Up |
| Closed_Fist | 99 | Release Arm |
| Pointing_Up | 23 | Right Hand Up |
| ILoveYou | 19 | Hug |

## Các preset còn lại

Nhấn1/2/3/4 để đổi preset. Sau khi đổi preset, cử chỉ khác hoặc cử chỉ đã được mở lại bằng NO_HAND sẽ tự kích hoạt khi giữ ổn định. Đổi preset không mở lại cử chỉ vừa thực hiện.

| Gesture | Preset2: Wave / Kiss | Preset3: Pose / Box | Preset4: Ultraman |
|---|---|---|---|
| Thumb_Up | 26 Wave Above Head | 28 Box Left Hand Win | 13 Blow Kiss With Right Hand |
| Thumb_Down | 25 Wave Under Head | 29 Box Right Hand Win | 31 Extend Right Arm Forward |
| Victory | 11 Blow Kiss With Both Hands | 30 Box Both Hand Win | 24 Ultraman Ray |
| Open_Palm | 12 Blow Kiss With Left Hand | 34 Both Hands Up Deviate Right | Chưa gán |
| Closed_Fist | 99 Release Arm | 99 Release Arm | 99 Release Arm |
| Pointing_Up | 27 Shake Hand | 35 Emphasize | Chưa gán |
| ILoveYou | 33 Right Hand On Heart | 36 Forward Push | Chưa gán |

Tất cả22 ID người vận hành yêu cầu đều có trong các preset. Chưa có cử chỉ hợp lệ hoặc gesture chưa gán trong preset thì không gửi gì.

Nắm tay (`Closed_Fist`) luôn gán ID99 Release Arm ở cả 4 preset. Hai action13 và31 được chuyển sang Thumb_Up và Thumb_Down trong preset4 để vẫn có thể chọn. Release Arm tuân theo khoảng chờ hiện tại, không ngắt action đang chạy.

## Sửa mapping

File người dùng: **v2/config/gesture_actions.json**. `actions` là danh mục ID/nhãn, `presets` chứa mapping gesture → ID. Script start_gesture.py dùng file này trực tiếp; sửa rồi restart, không cần rebuild chỉ để đổi mapping. Dùng file khác bằng `--mapping /đường/dẫn/file.json`. Catalog chỉ chứa lựa chọn mong muốn; không khẳng định firmware hỗ trợ mọi ID.

## API robot và kiểm tra

Tham khảo Reference/r1_action.py:
- `G1ArmActionClient` gọi service arm do R1 firmware cung cấp; dùng `GetActionList()` để đọc danh mục thật.
- Chỉ gọi `ExecuteAction(ID)` nếu ID được firmware quảng bá và đọc được FSM811.
- Chưa ở FSM811 hoặc tạm lỗi đọc FSM: báo WAITING_FSM, tự đọc lại mỗi 1 giây (sau khi lần đọc trước hoàn tất), không tự chuyển chế độ. Khi xác nhận 811 thì READY, nhận cử chỉ mới; yêu cầu cũ bị bỏ. Nếu cử chỉ đã kích hoạt trước đó, đưa tay ra ít nhất 0,7 giây rồi đưa lại để mở lại cùng cử chỉ.
- Không gọi SetFsmId, Start, Lie2StandUp, lowcmd hoặc arm_sdk.
- Mã trả khác0 là lỗi/kết quả chưa xác nhận (3104 là hết thời gian chờ, không khẳng định robot đã từ chối); không áp dụng profile bỏ qua127 của velocity control cho arm actions.
- RPC chạy ở worker riêng, không chặn GUI. Request cũ hoặc thay gesture trước lúc gửi bị bỏ, không thực hiện muộn sau khi nhận lại bàn tay. Không retry action tự động.
- Q/Esc/đóng cửa sổ tắt nhóm gesture/action và bỏ yêu cầu chưa gửi nếu kịp. **Không bảo đảm hủy một action firmware đã nhận.** Không tự gửi Release Arm khi đóng.
- **99 Release Arm không phải E-stop**; nó trả/nhả quyền điều khiển action tay. Dùng remote/E-stop nếu cần dừng khẩn cấp.

## ROS2 modules

```mermaid
flowchart LR
  CAM[Camera image] --> G[hand_gesture: MediaPipe + GUI]
  G -->|result: JSON| A[gesture_actions]
  AUTO[Cử chỉ ổn định 0.7 giây] --> G
  G -->|action_request: JSON| A
  A -->|action_status: String| G
  A -->|chỉ hardware, ExecuteAction| R[R1 arm service]
```

Topic mới:
- /hand_gesture/action_request: String chứa request_id, preset, action_id, gesture, confidence, header nguồn ảnh và triggered_at, trigger. Mặc định phát tự động khi cử chỉ ổn định và action node READY; `--manual` dùng Space.
- /hand_gesture/action_status: String chứa READY, BLOCKED, REQUEST, DRY RUN, ACCEPTED hoặc ERROR.

result giữ nguyên để viewer/consumer cũ tiếp tục hoạt động. Native ROS tương đương:

```bash
ros2 launch r1_hand_gesture gesture_actions.launch.py dry_run:=false interface:=enp4s0
```

## Kiểm chứng

Đã build và đạt **35 unittest**, bao gồm tự kích hoạt, không lặp khi giữ tay, mở lại sau NO_HAND, dữ liệu cũ, cooldown, mapping, FSM, danh mục firmware và lỗi RPC. Đã kiểm tra luồng ROS2 với mô hình thật ở dry run: Thumb_Up tự tạo action18, giữ nguyên không lặp, đưa tay ra rồi vào lại tạo yêu cầu mới. **Chưa thực thi arm action trên robot thật trong lần thay đổi này.**
