# W4 · Win32 Capture standalone

Base `0b88d9be2d13e78ed46dd124b32de4a0dfb28130`, nhánh `lvmai/custom-ui-fixes`. Phạm vi là capture read-only và cửa sổ fixture do công cụ tự tạo. Không sửa đường chụp ADB, Home Core, Builder Base, chiến thuật, Python hay dependency.

## An toàn native

- **Discovery:** gọi `EnumChildWindows` đúng một lần cho HWND gốc. API đã bao gồm mọi cấp con. Dedupe trước khi đọc kích thước. Trong những client visible đúng **860×732**, ưu tiên title/class `RenderWindowWindow`, rồi title chứa Render, rồi độ sâu và HWND. Cả cây giả lập với handle lặp và cây HWND thật nhiều cấp đều qua kiểm tra. [EnumChildWindows](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-enumchildwindows)
- **GDI:** mọi hàm native dùng trong module được khai báo `argtypes/restype`. HWND, HDC, HBITMAP, HGDIOBJ, HANDLE và LPARAM đều theo chiều rộng con trỏ. Trên Python 64-bit, test giữ nguyên handle lớn hơn 32 bit, xử lý NULL/HGDI_ERROR và kiểm tra header 40 byte. Bitmap bị bỏ chọn khỏi memory DC trước khi gọi `GetDIBits`; chỉ chấp nhận đọc đủ scanline. Thứ tự cleanup là xóa memory DC, xóa bitmap, trả window DC. Hỏng draw, SelectObject hoặc cleanup không được báo là capture thành công. [SelectObject](https://learn.microsoft.com/en-us/windows/win32/api/wingdi/nf-wingdi-selectobject) · [GetDIBits](https://learn.microsoft.com/en-us/windows/win32/api/wingdi/nf-wingdi-getdibits)
- **DPI:** bỏ đổi policy cấp process. Đọc awareness thực tế của thread; nếu cần, thử chuyển tạm sang Per-Monitor V2, xác minh kết quả và phục hồi context cũ. NULL từ lời gọi chuyển context không phải thành công. Client đúng kích thước vật lý có thể dùng ở DPI khác 96; context hoặc DPI không đọc được trả `dpi_unverified`. Không resize frame. [GetThreadDpiAwarenessContext](https://learn.microsoft.com/en-us/windows/desktop/api/winuser/nf-winuser-getthreaddpiawarenesscontext) · [SetThreadDpiAwarenessContext](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setthreaddpiawarenesscontext)
- **Timeout:** `PrintWindow` đồng bộ và có thể mắc kẹt trong native call. Thread timeout chỉ giới hạn thời gian caller đợi, không hủy lệnh. Module không tạo thread, không hứa deadline. Nếu cần deadline cứng, cô lập chẩn đoán trong một tiến trình riêng có vòng đời hữu hạn. W4 không thêm cơ chế đó. [PrintWindow](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-printwindow)

## Fixture chạy lại được trong repo

```powershell
.venv\Scripts\python.exe tools/win32_capture_fixture.py --samples 30 --report "$env:TEMP/crb-w4.json"
```

Bản script ngoài repo của W3 không có trong checkout/thư mục tạm kiểm tra được. Tool W4 tái tạo kiểm tra fixture bằng PySide6 hiện có, chỉ thay đổi trạng thái HWND do tool tạo. JSON chứa ma trận, trạng thái HWND, từng mẫu độ trễ và resource counts.

| Trạng thái fixture | PrintWindow Full | BitBlt | MyBot |
| --- | --- | --- | --- |
| Visible | PASS | PASS | PASS |
| Bị cửa sổ fixture khác che | PASS | PASS | PASS |
| Đưa xuống HWND_BOTTOM | PASS | PASS | PASS |
| Hiển thị kiểu Tool, kiểm tra WS_EX_TOOLWINDOW | PASS | PASS | PASS |
| Fully hidden | PASS: từ chối `hidden_window` | PASS: từ chối | PASS: từ chối |
| Minimized | PASS: từ chối `minimized` | PASS: từ chối | PASS: từ chối |
| Restored, đã repaint | PASS | PASS | PASS |
| Destroyed | PASS: từ chối `invalid_hwnd` | PASS: từ chối | PASS: từ chối |
| Hai cửa sổ, hai màu khác nhau | PASS cả hai | PASS cả hai | PASS cả hai |
| Client 400×300 | PASS: từ chối `wrong_size` | PASS: từ chối | PASS: từ chối |
| Fixture đen | PASS: từ chối `black_frame` | PASS: từ chối | PASS: từ chối |

Tổng lượt cuối: **36/36** kiểm tra backend/trạng thái và discovery **PASS**. PASS của fully hidden/minimized nghĩa là từ chối an toàn trước khi gọi backend; khả năng render thô ở hai trạng thái này **NOT_RUN**. Tool Window xác nhận style Win32, không kiểm tra giao diện taskbar Explorer trực quan. Ở lượt đầu trước khi fixture đồng bộ repaint/compositor, PrintWindow có **FAIL** do trả ảnh đen một lần ở Tool Window và một lần ngay sau Restore. W4 giữ hành vi loại ảnh đen và không thêm chờ/retry vào module capture.

| DPI | Kết quả |
| --- | --- |
| 100% (96 DPI) | **PASS** trên fixture thật; Qt awareness 2 trước và sau. |
| 125% (120 DPI) | **NOT_RUN** trên màn hình thật, host chỉ có fixture 96 DPI trong lượt này. |
| 150% (144 DPI) | **NOT_RUN** trên màn hình thật. Regression mock bao phủ DPI 144 với client đúng/sai kích thước và awareness không xác minh được. |

Không đổi scale hệ thống. Không đổi trạng thái hay dùng Win32 chụp emulator. Kết quả Qt fixture không chứng minh khả năng capture của renderer GPU hoặc emulator ở nền.

## Benchmark thực đo

Windows, fixture visible 860×732/96 DPI, warmup một lượt mỗi backend rồi lấy **30 mẫu/backend**. Kiểm màu BGR và shape trên từng mẫu. Các giá trị tính bằng ms; p95 theo nearest rank.

| Backend | Đúng | Min | Median | p95 | Max |
| --- | ---: | ---: | ---: | ---: | ---: |
| PrintWindow Full | 30/30 | 16,37 | 30,865 | 37,07 | 39,12 |
| BitBlt | 30/30 | 9,91 | 12,045 | 18,99 | 25,45 |
| MyBot order | 30/30 | 14,18 | 16,21 | 21,72 | 22,06 |

Resource counts sau warmup và sau 90 lần chụp: **GDI 21→21, USER 27→27**. Đây là phép đo fixture ngắn; soak dài **NOT_RUN**.

## Quality Gate

- Regression offline `tests.test_win32_capture`, `tests.test_win32_capture_research`, `tests.test_architecture`: **PASS**, 27 test.
- `validate.bat`: **PASS**, mã thoát 0. Audit không có vòng import hoặc import ngược tầng, 298 unit test và smoke test đều đạt. Benchmark toàn repo vẫn ghi nhận `INCONCLUSIVE` ở các phép đo có dao động cao.
- `validate_runtime.bat`: **PASS_WITH_WARNING**, mã thoát 0 ở lượt chạy lại với hộp thoại lỗi Win32 bị tắt trong tiến trình kiểm thử. GUI thật và ADB stub đạt 20/20 chu kỳ Start/Stop, checker đạt 28 dòng kịch bản. Harness gặp lỗi native khi thoát Qt, `0xC0000005` (`-1073741819`), trùng cảnh báo đã được bộ kiểm tra nhận diện. Lượt đầu treo sau bước teardown và kết thúc với mã batch 1 sau khi tiến trình fixture được dừng. ADB thật kiểm tra chỉ đọc **PASS**, xác nhận 860×732/160 DPI.
- `git diff --check`: **PASS**. Baseline audit giữ nguyên.

File thay đổi: `source/emulator/win32_capture.py`, `tests/test_win32_capture.py`, `tools/win32_capture_fixture.py` và báo cáo này.
