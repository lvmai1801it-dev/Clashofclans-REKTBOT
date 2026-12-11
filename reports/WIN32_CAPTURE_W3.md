# WIN32 CAPTURE W3 — STANDALONE MODULE + RESEARCH CORRECTIONS

Base: `15b7022`. Phạm vi: module mới `source/emulator/win32_capture.py`, sửa báo cáo/JSON W2,
test mới. **Không** đổi `adb.screenshot()`, Home Core, Builder Base, Attack Engine, toạ độ, OCR/ONNX.
Không tích hợp backend vào production path nào.

## 1. Task 1 — đối chiếu JSON ↔ Markdown (báo cáo W2)

| Điểm lệch | Trước (W2) | Sau (W3) |
|---|---|---|
| Bracket correctness | Bảng ghi “50/50 bracket-consistent” cho BitBlt/PW-Full/MyBot | **Chỉ frame đầu mỗi backend được bracket** (ADB trước+sau). Per-sample so với reference đầu phiên là 0/50 do cảnh động — không còn tuyên bố 50/50 correctness. Bảng W2 đã sửa thành “bracket PASS (frame đầu)” |
| RSS soak | Markdown ghi +1.7 MB, JSON ghi +3.4 MB | Thống nhất theo JSON: **soak ΔRSS +3.4 MB** (phiên cuối), toàn phiên 40.0→50.6 MB |
| Exit codes | Mục 10 ghi chung chung | Ghi cụ thể ở mục 7 báo cáo này |
| HWND candidates trùng | `windows` 19 mục có nhiều title giống nhau | Dedupe theo top-HWND (`top_hwnd`) khi liệt kê candidate; 19 mục còn lại là 19 top-HWND **khác nhau** (các popup layer Qt 100×30 là cửa sổ riêng, không phải bản trùng). Discovery native trả **một** HWND duy nhất |
| Minimized | W2 ghi NOT_RUN | Đã đo thật ở cuối phiên W2: Minimized = **FAIL cả hai backend** (BitBlt đen, PW-Full None) — bảng matrix trong JSON đã cập nhật |

Số liệu benchmark W2 giữ nguyên trong JSON (`generated 2026-12-11 10:19:15`): BitBlt 11.86 ms,
PW-Full 28.20 ms, MyBot 13.78 ms, ADB 938.77 ms (median; p95/chi tiết trong JSON).

## 2. Task 2 — standalone module `source/emulator/win32_capture.py`

Tier 2 (package `emulator`), chỉ `ctypes` + `numpy` + `core.debug_log`/`core.fixed_points`
(tier 1). Không thêm dependency, không shim, không caller production nào (chưa tích hợp).

API:

```python
find_native_hwnd(top_hwnd) -> int | None     # visible descendant đúng 860x732 (ưu tiên Render)
window_state(hwnd)          -> dict          # visible/minimized/dpi/client_size/origin (read-only)
client_size(hwnd)           -> (w, h) | None
is_native_size(hwnd)        -> bool
capture(hwnd, backend=PRINTWINDOW_FULL) -> (frame | None, info)
gui_resource_counts()       -> {'gdi': int, 'user': int}
```

- `backend` ∈ {`printwindow_full` (mặc định), `bitblt`, `mybot`} — chỉ các đường đã kiểm chứng
  đúng. PW flags 0/1 (đen) **không được cung cấp**; backend lạ → `reason='unsupported_backend'`.
- `capture()` trả `(frame, info)`: frame là `(732, 860, 3)` uint8 **BGR** đúng native, hoặc
  `None` kèm `info['reason']` ∈ `unsupported_backend | invalid_hwnd | wrong_size | black_frame |
  api_failed`. Không resize: HWND không đúng 860×732 bị từ chối (`wrong_size`).
- Không đổi trạng thái cửa sổ, không điều khiển game, không tự ẩn/hiện emulator.
- GDI: DC/bitmap tạo xong xoá trong `finally` riêng từng handle, restore stock object trước khi
  xoá bitmap; `GetGuiResources` có `argtypes/restype` (handle không bị cắt 32-bit).
- **Timeout**: mọi lệnh Win32 đều đồng bộ — module **không** tuyên bố timeout an toàn; caller cần
  deadline phải chạy trên thread riêng.
- Debug: `debuglog` (backend, duration_ms, reason, window state) + `debuglog_img` trên **đúng
  frame vừa chụp** (không chụp thêm). Khi debug tắt (không session/flag), hai hàm này no-op.
- Công cụ research (`tools/win32_capture_research.py`) dùng chung `find_native_hwnd` của module
  thay cho bản sao nội bộ; phần benchmark (PW0/PW1 để đối chứng) giữ nguyên ở tools.

Audit gate lúc đầu fail 3 điểm trên module mới và đã xử lý trong cùng commit: near-duplicate
`_window_text/_class_name` → một helper `_window_string`; `is_native_size`/`top_windows_for_processes`
không caller → dùng / xoá (Ponytail). Sau đó audit xanh, không đổi baseline nào.

## 3. Task 3 — validation bằng fixture + MEmu thật (read-only)

Script kiểm chứng (ngoài repo, kết quả dưới đây) tạo cửa sổ fixture Win32 thật (popup, xoá cuối
phiên), sơn màu đã biết, chụp qua module:

| Kiểm tra | Kết quả |
|---|---|
| Native dimensions 732×860×3 | PASS |
| BGR đúng thứ tự (RGB 200,40,90 → pixel [90,40,200]) | PASS |
| Solid fill đồng nhất theo từng kênh | PASS |
| Black fixture → `black_frame`, frame=None | PASS |
| Wrong size 400×300 → `wrong_size`, không resize | PASS |
| Window destroyed → `invalid_hwnd`; `IsWindow` false | PASS |
| HWND 0/None/999999999 → `invalid_hwnd` (<1 ms mỗi cái) | PASS |
| Backend lạ (`printwindow_0`…) → `unsupported_backend` | PASS |
| Hai fixture song song (đỏ/xanh lá) không lẫn ảnh | PASS |
| `find_native_hwnd` trên fixture tự thân 860×732 | PASS |
| MEmu thật: `printwindow_full` 28.6 ms, `bitblt` 9.2 ms, `mybot` 12.9 ms (đoạn đầu script) — cả 3 đúng 732×860×3 | PASS |
| Long session: 300 capture PW-Full trên MEmu | 300/300 frame, median ~20–32 ms tuỳ lượt; **GDI Δ=0, USER Δ=0** |
| DPI mismatch | Module ghi `dpi` vào info/state; gate cứng là **client size đúng 860×732**, không suy diễn từ DPI. Ở DPI ≠96 chưa đo (NOT_RUN) |
| Exception trong lúc convert (mô phỏng ở W2) | cleanup vẫn sạch (giữ từ W2) |

Tổng: **25/25 checks PASS** (2 lần chạy script đều 25/25 sau sửa lỗi fixture của chính script:
màu COLORREF và phép kiểm std liên kênh — không phải lỗi module).

Unit tests trong repo: `tests/test_win32_capture.py` (5 test: invalid HWND, unsupported backend,
danh sách backend được phép, `find_native_hwnd(None)`, shape của `gui_resource_counts`).

## 4. Task 4 — debug OFF/ON (module thật, MEmu native, 30 capture PW-Full)

| Chế độ | Median tổng (caller) | Median `info.duration_ms` | Ảnh debug |
|---|---:|---:|---|
| OFF, không session | 32.5 ms | 32.1 ms | 0 |
| OFF, có session nhưng tắt flag | 31.2 ms | 30.8 ms | 0 |
| ON (log + images) | **67.4 ms** | 24.7 ms (chỉ phần capture) | 30 (đúng 1/frame, không chụp thêm) |

Chênh lệch ON−OFF ~35–40 ms/frame là chi phí ghi PNG của `debuglog_img`, tách bạch khỏi thời
gian capture (`duration_ms` không gồm ghi ảnh). Số lần capture không đổi giữa hai chế độ.

## 5. Task 5 — preserve

- `emulator.adb.screenshot()` (ADB PNG) không đổi; module mới chưa có caller trong production.
- Không sửa Home Core, Builder Base, Attack Engine, toạ độ (`core.fixed_points`), OCR, ONNX.
- Không tự ẩn/hiện cửa sổ emulator; fixture window là cửa sổ riêng của script kiểm chứng và bị
  huỷ cuối phiên. Không tap/swipe, không thao tác tài khoản thật (MEmu chỉ bị đọc frame).

## 6. Giới hạn tương thích / blocker còn lại

| Hạng mục | Trạng thái |
|---|---|
| Visible + Occluded + Restored (DPI 96, MEmu) | PASS (W2) |
| Minimized | **FAIL** cả hai backend đã kiểm chứng (PW-Full → None, BitBlt → đen). Fallback ADB vẫn hoạt động lúc minimized (ADB frame mean 109 ở lần đo đó) |
| PW flags 0/1 | **FAIL** (đen) — không cung cấp trong module |
| DPI ≠ 96 / màn hình scaling >100% | **NOT_RUN** — discovery theo client-size vật lý sẽ từ chối (đúng ý: không resize), cần đo riêng trước khi tích hợp |
| Fully hidden / Bottom / Hidden-from-taskbar thật | **NOT_RUN** (chưa đặt được trạng thái; không suy đoán) |
| Cửa sổ MEmu thứ hai | **NOT_RUN** |
| Timeout đồng bộ | **Không đảm bảo** — API đồng bộ; caller tự đặt thread/deadline nếu cần |
| Tích hợp production | **NOT_RUN theo yêu cầu** |

## 7. Quality gate (chạy tại HEAD sau khi sửa)

| Lệnh | Kết quả |
|---|---|
| `python -m unittest tests.test_win32_capture tests.test_win32_capture_research tests.test_architecture` | 18 OK |
| `python -m unittest discover -s tests -t .` (trong validate) | 289 OK |
| `tools/audit.py` | exit 0, không vi phạm blocking mới (`--update-baseline` không dùng) |
| `validate.bat` | **exit 0**, `ALL CHECKS PASSED` |
| `validate_runtime.bat` | **exit 0**, `RUNTIME VALIDATION PASSED_WITH_WARNING` (teardown `0xC0000005` đã biết; ADB stub) |
| `git diff --check` | **0** |

## 8. Files

- Mới: `source/emulator/win32_capture.py`, `tests/test_win32_capture.py`, báo cáo này.
- Sửa: `tools/win32_capture_research.py` (dùng discovery của module, dedupe candidate theo
  top-HWND), `reports/WIN32_CAPTURE_RESEARCH_V1.md` (sửa cách báo cáo bracket/RSS),
  `reports/win32_capture_results.json` (state matrix gồm hàng Minimized đo thật; không còn
  candidate trùng), `tests/test_home_core.py` (1 expectation tap SEARCH cho khớp flow HEAD —
  fail có sẵn từ trước W3, đã được chủ dự án duyệt cách sửa).
- Xoá: `scratch_full_bench.log` (file tạm, đã chốt ở W2).
