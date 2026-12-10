# REKTBOT · Debug phiên và overlay V1.0

## Bật và tìm kết quả

Các cờ bổ sung mặc định tắt. Tab **Debug** lưu `DEBUG_ENABLED`, `DEBUG_LOG`, `DEBUG_TRACE`, `DEBUG_IMAGES`, `DEBUG_FEATURES` và `DEBUG_MAX_IMAGES` theo cơ chế cấu hình đang dùng. Bộ lọc nhận tên nhóm hoặc `nhóm/hàm` cách nhau bằng dấu phẩy hoặc khoảng trắng, ví dụ `home,ocr/read_loot,templates/match_template,attack/alltroops`. Với log và trace, bật cờ tổng cùng cờ tương ứng. `DEBUG_IMAGES` và `CRB_DEBUG_IMAGES=1` vẫn bật ảnh độc lập để tương thích.

Worker giữ nguyên log chính. Một phiên debug dùng đường dẫn dưới đây. Hậu tố riêng phân biệt các lần Start cùng phút, thư mục chỉ xuất hiện khi có bản ghi hoặc ảnh. Recovery trong cùng worker tiếp tục phiên hiện tại.

```text
runtime/logs/log-YYYY-MM-DD_HH-MM.txt
runtime/logs/log-YYYY-MM-DD_HH-MM_<session-id>/
  debug.log
  home/navigation/001_confirmed_raw.png
  home/navigation/001_confirmed_overlay.png
  ocr/read_loot/002_home_raw.png
  ocr/read_loot/002_home_overlay.png
```

`debug.log` dùng JSON Lines. Mỗi lần ghi ảnh có timestamp, feature, function, tag, frame ID và đường dẫn tương đối của ảnh. RAW giữ nguyên pixel gốc. OVERLAY chỉ xuất hiện khi có mark hoặc renderer. Tọa độ là pixel của frame, không scale. Kiểu hộp dùng `(x1, y1, x2, y2)` với cạnh phải/dưới không bao gồm.

## API và màu

- `core.debug_log.debuglog()` ghi sự kiện có trường chẩn đoán được cho phép. Tên hàm và traceback chỉ phục vụ chẩn đoán. Trace không ghi args, config, locals hoặc nội dung ngoại lệ.
- `debuglog_img(feature, function, frame, tag, marks=..., caption=...)` chuyển dữ liệu cho `core.debug_dump.dump()`. Mỗi mark có dạng `(kind, data, label)`. API nhận frame đã tồn tại, không gọi ADB hoặc chạy lại nhận diện.
- `tap` dùng vòng tròn đỏ, dấu cộng, tọa độ và tên thao tác. `tap_region` là hộp đỏ. `swipe` dùng mũi tên tím và hai tọa độ. `roi` / `search` màu vàng. `match` là hộp xanh lá. `ocr` là hộp xanh dương kèm giá trị đọc. `confidence`, `state`, `warning`, `error`, `polygon` và `mask` dùng chính kết quả của caller. Cảnh báo màu cam, lỗi màu đỏ.
- `debug_trace(feature)` giữ metadata và kết quả của hàm. Trace chỉ gắn vào các ranh giới được chọn. `BotStopped` tiếp tục truyền lên worker.

## Các điểm đã nối

| Điểm | Dữ liệu dùng lại |
| --- | --- |
| `main.main`, `BotWorker.run` | Log startup và vòng đời phiên. Đóng phiên trong `finally`. |
| `home_core._home`, `_search`, `_attack` | Trace các ranh giới HOME/SEARCH/ATTACK. HOME lưu frame đã xác nhận với expected/actual. |
| `Vision.read_loot` | Frame HUD đã có, ROI vàng/elixir/dark và kết quả OCR thực tế. |
| `Vision.match_template` | Một số mẫu điều hướng gồm Battle, Return Home, End Battle và Builder Base. Dùng ROI, hộp khớp, score và threshold từ phép so khớp đã thực hiện. |
| `builder_base._find_boat` | Frame tìm thuyền, điểm mục tiêu, pan và score; ghi lý do khi không thấy thuyền. |
| `attack.alltroops.run_attack` | Dùng các renderer zone/classes/waves đã có với frame và dữ liệu của trận. |
| Caller cũ của `debug_dump.dump` | Tương thích khi chạy độc lập. Trong phiên worker, ảnh đi qua cùng thư mục và ngân sách trung tâm; Walls/Upgrades nằm trong nhóm `village`. |

Tồn tại các công cụ chụp ảnh thủ công, chế độ debug chuyên biệt, replay và ảnh báo lỗi cũ ngoài các hook trên. Chúng không thuộc ngân sách overlay nếu không gọi API chung. Kiểm kê symbol toàn repo do `tools/audit.py` sinh vào `reports/audit_index.json`; không bật trace hàng loạt. Không đổi tọa độ, cách phân tích OCR/template/ONNX hay thuật toán trận.

## Giới hạn và quyền riêng tư

- Mặc định 200 PNG và giới hạn hard cap 64 MiB cho ảnh mỗi phiên. RAW và OVERLAY đều tính vào số lượng và dung lượng. Cặp ảnh được kiểm tra ngân sách trước khi ghi và không ghi đè. Lỗi I/O hoặc encoder không dừng bot.
- Log thường có trần 10.000 sự kiện và giảm lặp theo feature/function/event. Liên kết ảnh vẫn được ghi khi đã chạm trần sự kiện. Worker áp dụng cùng mốc giữ log 7 ngày cho các thư mục debug có tên phiên do hệ thống tạo.
- Toàn bộ frame RAW là ảnh cục bộ, có thể chứa thông tin hiển thị trong game. Chỉ chia sẻ sau khi kiểm tra nội dung. Không có chức năng tải ảnh debug lên dịch vụ bên ngoài.

## Xác minh

- Regression fixture 860×732 kiểm tra pixel tap/swipe/ROI, biên ROI, RAW giống input, không đột biến input, link/ID, Unicode, giới hạn ảnh và byte, phiên mới, disk error, tên file độc quyền, retention và trace. Spy trên OCR xác nhận số lần nhận diện giữ nguyên và chỉ có một `grab()` từ code gốc.
- Form Qt offscreen với cấu hình tạm xác nhận mặc định tắt và ghi/đọc lại checkbox, bộ lọc, giới hạn ảnh.
- Benchmark cùng một frame nhiễu tổng hợp 860×732, 3 warmup, 12 mẫu mỗi chế độ, OpenCV 8 thread: OFF median **0,0022 ms** (0,0021–0,0026 ms); ON median **78,34 ms** (68,09–86,83 ms), gồm vẽ, encode hai PNG, ghi file và ghi log. Đây là phép đo fixture, không suy ra độ trễ của một trận.
- `validate.bat`: exit **0**, 280 unittest, smoke, audit không thêm vi phạm chặn; cycles **0**, upward **0**. Không sửa baseline.
- `validate_runtime.bat`: exit **0**, **20/20** chu kỳ Start/Stop qua GUI/worker thật với ADB stub. ADB chỉ đọc xác nhận **860×732 / 160 DPI**. Cổng ghi `PASSED_WITH_WARNING` do lỗi native teardown Windows `0xC0000005` đã biết. Không chạy trận thật.
- `git diff --check`: exit **0**.
