# 01. Launcher, giao diện và ADB

[Về tổng thể](../LUONG_HOAT_DONG.md)

## Từ launcher đến phiên bot

1. Launcher Windows/Unix chuẩn bị môi trường từ `requirements.txt` và gọi `runtime/run_bot.py`. Khi khởi chạy, `_finish_update_first()` cho updater xử lý giao dịch đang dở. Sau đó launcher cài hook chẩn đoán Python, thread và Qt.
2. `crb.app.run()` tạo QApplication, mở `FormMainWindow` và chạy vòng lặp Qt. Mã tạo lại Form nếu đổi ngôn ngữ yêu cầu restart giao diện. Cờ cũ `--classic` được chấp nhận để lệnh launcher đã lưu vẫn hoạt động.
3. Form tạo `LogSink` rồi `BotWorker`. `start_bot()` kiểm tra trạng thái test kết nối và worker trước khi gọi `worker.start()`. Nút Pause/Resume đổi cờ của `BotControl` qua worker. Stop yêu cầu worker dừng và Form đợi tín hiệu kết thúc. Các vòng chờ dùng `pause_if_needed()` hoặc `adb.check_stop()` ở những điểm có hỗ trợ hủy.
4. Worker ghi log theo phiên, chuyển trạng thái về Form và gọi `main.main(stats)` trong QThread. `--autostart` đặt lịch gọi Start sau khi Form mở. `--auto-restart N` cho phép launcher thử khởi động lại worker khi nó dừng ngoài ý muốn, có giới hạn số lần.

## Từ Start đến làng

- `main()` đặt lại trạng thái chạy, lấy emulator và địa chỉ ADB, gọi `ensure_emulator_config_ready()` rồi khởi động ADB.
- Nếu endpoint có chế độ màn hình được quản lý, `adb.prepare_display()` đợi đúng thiết bị, áp dụng và kiểm tra kích thước/DPI. Bảng ADB khai báo 860×732 ở 160 DPI và 1600×900 ở 300 DPI. Luồng gameplay hiện dùng tọa độ và template 860×732, nên khả năng đặt 1600×900 ở ADB chưa chứng minh gameplay hỗ trợ kích thước đó.
- Nhánh có display mode gọi `_check_compact_display()`. Nó mở game nếu cần, đợi màn tải, có thể xử lý popup bất hoạt một lần và thử đọc hai mẫu HUD liên tiếp giống nhau. Điều kiện trả về là đã từng thấy làng. Vì vậy log tài nguyên chưa ổn định vẫn có thể xuất hiện trong phiên tiếp tục chạy.
- Nhánh không có display mode gọi `adb.ensure_ready()`. Sau bước chuẩn bị, `main` tạo Vision dùng chung cho gameplay, dashboard/debug và các tác vụ, rồi cài watcher popup.
- Bot gửi thao tác chạm và vuốt qua ADB, còn `ui2_zoom.py` xử lý zoom. Nút **Test connection** kiểm tra kết nối hoặc chế độ màn hình từ Form, còn Start mới đi vào luồng game.

## Khi cần xem dấu vết

Log phiên bot, log chẩn đoán launcher và log lỗi native ở thư mục `logs/` của runtime đang dùng. Với nhiều instance, xác định đúng thư mục runtime và đúng endpoint trước khi đối chiếu timestamp.

Mã chính: [run_bot](../../runtime/run_bot.py), [app](../../source/crb/app.py), [Form](../../source/crb/form_window.py), [BotWorker](../../source/ui/bot_worker.py), [main](../../source/main.py), [startup](../../source/startup.py), [adb](../../source/adb.py).
