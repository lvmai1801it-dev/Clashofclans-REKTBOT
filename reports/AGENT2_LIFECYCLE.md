# Agent 2 — Core Runtime & Lifecycle

Ngày 2026-12-10. Nhánh `lvmai/custom-ui-fixes`, tiếp nối Agent 1 tại `57d488b`.

## Lỗi xác nhận

- Reset giữ latch Stop nhưng vẫn đặt `running=True`. Stop đến trước reset hoặc trước điểm vào `main()` vẫn có thể cho startup bắt đầu. Startup cũng có một khoảng sau cấu hình emulator và trước việc khởi động ADB chưa kiểm tra lại Stop.
- Resume của recovery gọi lại `main()` và trước đây reset lại trạng thái. Khoảng chờ 5/15 giây dùng sleep nguyên khối. Luồng chờ Continue không được đánh thức ngay khi Stop.
- Worker từng xóa latch mà không đặt lại đầy đủ trạng thái phiên khi thoát tự nhiên hoặc gặp ngoại lệ. Lịch sử lỗi recovery được giữ trên đối tượng worker và có thể đi sang lượt Start sau.
- Form từng gửi cả yêu cầu Stop sang thread chờ. Thread phụ đồng thời dọn dẹp watcher/stdout với worker, và việc đóng Form có thể chặn thread GUI khi chờ luồng debug.

## Contract

| Trạng thái | Hành vi |
| --- | --- |
| Start mới | `BotWorker.start()` nhận Stop cho lượt sắp chạy. `reset_session()` kiểm tra latch và chuyển sang running trong cùng khóa. Nếu Stop đến trước reset, không phát Running và không vào main. |
| Recovery | Vẫn là phiên hiện tại. `main()` kiểm tra Stop ở cửa vào và ranh giới startup. Recovery có ngân sách lỗi riêng cho lần chạy và chờ có thể ngắt. |
| Stop pending | Form đặt latch đồng bộ ngay lúc nhận lệnh rồi chờ QThread ở thread phụ. Stop đánh thức Continue và khoảng chờ recovery. Pause/hold thoát qua `BotStopped`. |
| Session finished | Chỉ đường `finally` của worker chốt cleanup và tiêu thụ latch. Stop đến muộn sau ranh giới này không hủy lượt Start tiếp theo. Form đợi callback chờ dừng trước khi cho Start lại. |

Giữ `wait(30000)` và `terminate()` dự phòng khi worker không chịu dừng; chỉ thực hiện ngoài GUI. Nếu bị buộc kết thúc trước khi Python chạy `finally`, latch vẫn giữ và Form không bắt đầu phiên khác trong cùng tiến trình. Đường đóng Form đợi tín hiệu kết thúc của worker hoặc debug thread.

## File thay đổi

- `source/control.py`: khóa chuyển trạng thái, chờ có thể ngắt và dọn trạng thái phiên.
- `source/ui/bot_worker.py`: ranh giới Start/Stop, recovery và phương án cuối khi dừng.
- `source/main.py`: điểm kiểm tra Stop, dừng và chờ watcher.
- `source/crb/form_window.py`: thao tác Start/Stop và đóng cửa sổ không chặn.
- `tests/test_control.py`, `tests/test_worker_lifecycle.py`: hồi quy offline; mock startup/recovery và Event đồng bộ khi chờ Continue. Không cần sleep ngẫu nhiên.

## Xác minh

Trước sửa, lượt hồi quy có **10 assertion thất bại trên 23 test** (gồm hai nhánh pause/hold), không có lỗi fixture trong lượt đối chứng đã sửa mock. Sau sửa, bao phủ Stop trước run, giữa Start và reset, trước main, trong startup/recovery, pause/hold, chờ Continue, Start lại, Stop đến muộn, exception cleanup và trạng thái phiên.

Harness của Agent 1 xác nhận **28 kịch bản, 20/20 chu kỳ lặp Start/Stop**, không có leak thread, Stop bị mất hay traceback trước teardown. Thời gian Stop của 20 chu kỳ: min **250,0 ms**, median **375,3 ms**, max **797,6 ms**. Tầng ADB thật chỉ đọc đã chạy. Vòng farm thật và soak dài là **NOT_RUN**, ngoài yêu cầu kiểm thử.

| Cổng | Kết quả cuối | Exit |
| --- | --- | --- |
| `validate.bat` | ALL CHECKS PASSED: audit không có vi phạm chặn mới, 196 unit test đạt, benchmark quick và smoke hoàn tất. | 0 |
| `validate_runtime.bat` | `PASSED_WITH_WARNING`. Checker 28 kịch bản/20 chu kỳ đạt; tiến trình harness thoát lỗi native sau khi ghi báo cáo. | 0 (harness con: -1073741819) |
| `git diff --check` | Không có lỗi whitespace. | 0 |

## Cảnh báo còn lại

- **Teardown Windows `0xC0000005`**: probe PySide6 offscreen không bật worker, với cả `window.close()` và `QApplication.quit()`, ghi nhận `cleanup_children()` trả về rồi tới lời gọi gốc `os._exit(0)`. Cả hai tiến trình vẫn thoát `-1073741819`. Bằng chứng loại trừ yêu cầu phải có worker đang chạy hoặc đường Close mới để tái hiện lỗi. Phần thoát native nằm ở `source/crb/app.py`, ngoài file scope. Giữ nguyên cảnh báo của harness; chưa xác nhận clean native exit.
- Forced termination và soak dài không được kích hoạt trong harness đã chạy.
- Benchmark quick có bốn mục `NO_BASELINE` và ba mục `INCONCLUSIVE`. Không kết luận hiệu năng thay đổi.
