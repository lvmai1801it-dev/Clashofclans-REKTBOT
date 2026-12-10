# All Troops — Single-Side Random Spam

## Hành vi

- Chọn một lần mỗi trận trong các cạnh NW, NE, SE và SW. Tâm phân cạnh ưu tiên tâm hình học do deploy zone cung cấp. Điểm nằm trên trục phân cách bị loại; một cạnh cần ít nhất hai điểm khác nhau đã qua kiểm tra vùng hợp lệ.
- Quân được trải theo thứ tự dọc cạnh. Tank, DPS, healer, quân sự kiện, tướng, siege, quân dư và quân sau mép thanh dùng cùng tập điểm. All Troops vẫn không dùng phép.
- Giữ nguyên model và thuật toán `deploy_ring()`. Nếu đầu ra không đến từ ONNX hoặc không có cạnh hợp lệ, All Troops ghi lý do và bỏ triển khai. Các chiến thuật khác vẫn có đường triển khai cũ.
- All Troops gửi tọa độ đã kiểm tra qua đường ADB chính xác để không phát sinh lệch qua cạnh hoặc vùng cấm. Farming bỏ lượt quét chung riêng cho All Troops vì chiến thuật tự dọn quân dư trên cạnh đã chọn.

## Debug

`logs/alltroops_debug/*_zone.png` đánh dấu xanh sáng cho cạnh được chọn, xám cho điểm không dùng và dấu cộng magenta tại tâm đang dùng để phân cạnh. Ảnh ghi tên cạnh, số điểm tổng, số điểm được chọn và nguồn deploy ring. `*_classes.png` và `*_waves.png` vẫn dùng để xem phân lớp và các đợt triển khai.

## Xác minh

Regression offline ép lựa chọn qua cả bốn cạnh, kiểm tra một lần chọn mỗi trận, các tọa độ thực gửi qua đường ADB chính xác, quân thừa/thẻ khuất và bỏ triển khai khi không có cạnh. Cũng kiểm tra luồng quét quân chung của chiến thuật khác và màu overlay. Không mở emulator hoặc chạy trận thật.

Đối chiếu thêm với model ONNX thật trên một ảnh debug trận đã lưu (860×732): vòng có 93 điểm, lần chọn minh họa dùng NW với 23 điểm. Tất cả 23 điểm đi qua kiểm tra mask và biên màn hình.

`validate.bat` đạt với 177 unit test, audit, benchmark quick và smoke, exit 0. Lượt đầu của checkout riêng lỗi đường dẫn runtime và encoding Windows; chạy lại với `APP_LAUNCH_DIR` trỏ runtime của checkout và `PYTHONUTF8=1`. Smoke chạy offline, không có ADB executable trong checkout này. `git diff --check` sạch.
