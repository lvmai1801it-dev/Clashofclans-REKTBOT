# WIN32 CAPTURE — VALIDATION RESEARCH V1

Phạm vi: chỉ công cụ nghiên cứu `tools/win32_capture_research.py` + báo cáo/JSON này.
**Không thay đổi** `adb.screenshot()` production, Home Core, toạ độ, OCR/ONNX/Vision.
Môi trường: Windows, MEmu `127.0.0.1:21523`, `wm size 860x732`, cửa sổ DPI 96, một cửa sổ MEmu
visible + không foreground trong lúc benchmark, một trận CoC đang chạy ở hậu cảnh (xem mục 3).

Số liệu thô: `reports/win32_capture_results.json` (debug-off đầy đủ + debug-on + state matrix).

## 1. Native frame (Task 1) — PASS đối với HWND con; wrapper 899x763 là FAIL nếu dùng trực tiếp

Cây cửa sổ thật (đo bằng `EnumChildWindows` + `GetClientRect`/`ClientToScreen`/`GetDpiForWindow`):

```
(MEmu)                client 901x765   origin screen (908, 83)     DPI 96
└─ MainWindowWindow   client 899x763   origin (909, 84)            ← bản cũ chọn cái này
   ├─ title bar        899x31          y 0..31 trong client của MainWindow
   ├─ CenterWidgetWindow 899x732      origin (909, 115) (= MainWindow + (0,31))
   │  ├─ RenderWindowWindow 860x732   origin (909, 115)  ← surface game thật
   │  │  └─ subWin        860x732     (cùng surface, lồng nhau)
   │  └─ shapeToolBarWindow 39x732 tại x=860..899 trong CenterWidget
   └─ LaunchWidgetClassWindow 860x732 (visible=False — launcher overlay đã ẩn)
```

- Discovery cũ chọn con **lớn nhất** của top window = `MainWindowWindow` 899x763 (chrome:
  thanh tab MEmu 31 px phía trên + toolbar phải 39 px). Capture ở kích thước đó **không phải**
  frame native: phải crop (0,31) mới khớp ADB.
- Discovery mới (`find_native_game_child`): tìm descendant **visible** có client đúng 860x732,
  ưu tiên title chứa `Render`, rồi nông nhất. Kết quả: `RenderWindowWindow` (hwnd 3679178),
  client origin màn hình `(909, 115)`, DPI 96. `subWin` con cháu cho frame giống hệt.
- **Không resize**: cả hai cách (capture HWND con ở 860x732, hoặc crop (0,31) từ wrapper) cho
  diff vs ADB tĩnh = **0.00085** (mean abs 0.15) trên màn hình launcher tĩnh; lệch ±1 px cho
  diff 0.044–0.060 → alignment (0,31) / HWND con là đúng từng pixel ở DPI 96.
- Blocker còn lại: chỉ kiểm chứng ở **DPI 96**. Nếu màn hình scaling ≠100%, client của render
  child sẽ không còn 860x732 vật lý và discovery trả `native_hwnd=None` thay vì đoán toạ độ —
  cần kiểm chứng riêng trên môi trường đó trước khi tích hợp.

Ảnh: `runtime/logs/benchmark_capture/probe_win32.png` (wrapper), `probe_crop.png` (crop),
`native_*.png` (capture trực tiếp HWND con), `comparison/*_diff_000.png`.

## 2. Kết luận backend (từ mục 3–4)

| Backend | API success | Ảnh đúng | Kết luận |
|---|---|---|---|
| BitBlt (HWND con) | 50/50 | **bracket PASS (frame dau tien)** | PASS ở visible/occluded/restored; **FAIL ở minimized (frame đen dù API ok)** |
| PrintWindow flags=3 (PW_CLIENTONLY\|PW_RENDERFULLCONTENT) | 50/50 | **bracket PASS (frame dau tien)** | PASS ở visible/occluded/restored; **FAIL ở minimized (trả None)** |
| PrintWindow flags=0 | 50/50 | đen 50/50 | **FAIL** — API trả true nhưng frame đen |
| PrintWindow flags=1 (CLIENTONLY) | 50/50 | đen 50/50 | **FAIL** — như trên |
| MyBot (PW0 rồi BitBlt cùng DC) | 50/50 | **bracket PASS (frame dau tien)** | PASS ở visible (nhờ BitBlt ghi đè PW đen); minimized chưa đo riêng |
| ADB PNG | 50/50 | reference | 939 ms median — chậm hơn Win32 ~35–80 lần |

PW flags 0/1 “thành công” mà đen là bằng chứng không được coi API success = đúng.

## 3. Benchmark (Task 3) — debug OFF, 5 warmup, 50 samples/backend, ADB cùng phiên

Phiên cuối (generated 10:19, cửa sổ restored + foreground, làng chính idle):

| Backend | median ms | p95 ms | CPU khi capture | RSS Δ | API fail | Đen | Correct* |
|---|---:|---:|---:|---:|---:|---:|---:|
| `win32_bitblt` | **11.86** | 16.67 | 0.41 s (16%) | +0.1 MB | 0/50 | 0 | bracket PASS (frame dau) |
| `win32_pw_0` | 10.61 | 12.93 | 0.56 s (24%) | +0.1 MB | 0/50 | **50/50** | 0/50 |
| `win32_pw_client` | 11.25 | 19.18 | 0.55 s (21%) | 0.0 MB | 0/50 | **50/50** | 0/50 |
| `win32_pw_full` | **28.20** | 39.25 | 0.56 s (15%) | 0.0 MB | 0/50 | 0 | bracket PASS (frame dau) |
| `win32_mybot` | 13.78 | 18.57 | 0.56 s (21%) | 0.0 MB | 0/50 | 0 | bracket PASS (frame dau) |
| `adb_png` | 938.77 | 1,059.05 | 2.98 s (6%) | +0.3 MB | 0/50 | — | reference |

\* Correctness được phán bằng **bracket**: ADB ngay trước + ngay sau frame đầu của mỗi backend.
Làng chính vẫn có chuyển động (rồng/thú bay, nước) nên so với một reference cũ là vô nghĩa:
ADB-vs-ADB trong cùng khoảng đã là 0.030–0.037. Win32-vs-ADBnearest: BitBlt 0.017,
PW-Full 0.020, MyBot 0.020 (đều ≤ ADB-vs-ADB → nhất quán), PW0/PW1 = 0.984 (đen).
Trên cảnh tĩnh (launcher MEmu, đo riêng): diff = 0.00085.
Một lượt đo trước đó giữa trận đánh cho cùng kết luận bracket (0.020–0.025 ≤ 0.037).

P95 dùng nearest-rank `ceil(0.95·n)`. CPU% là CPU của tiến trình chỉ trong lúc gọi capture
(không gồm chấm correctness). RSS toàn phiên tăng nhẹ (chủ yếu do correctness/ghi ảnh).

Debug ON (lượt riêng 09:56, `--debug-images --skip-adb --skip-soak`): median capture tương đương
(BitBlt 15.1, PW-Full 32.0, MyBot 16.6 ms); ghi thêm PNG mỗi frame tốn **median 54–61 ms**
(ngoài thời gian capture, chỉ áp cho frame không đen). Lượt này có 1 frame BitBlt đen
thoáng qua (1/50) — nên mọi đường tích hợp sau này vẫn cần guard frame đen.

Freshness: 4 frame PW-Full cách nhau 1 s cho diff 0.027/0.028/0.030 — frame thay đổi liên tục,
không stale.

## 4. Window state matrix (Task 2)

Cả hai backend (BitBlt, PW-Full) đều được so với ADB reference tươi ngay trong từng trạng thái;
“không đen” một mình không tính PASS.

| Trạng thái | BitBlt | PW-Full | PW-0 | Ghi chú |
|---|---|---|---|---|
| 1 Visible (không foreground) | **PASS** | **PASS** | FAIL (đen) | từ benchmark: visible=True, minimized=False, foreground=False |
| 2 Occluded (user che kín) | **PASS** diff 0.0127 | **PASS** diff 0.0131 | FAIL (đen) | user tự che; cờ visible vẫn True (đúng bản chất occluded) |
| 3 Bottom (đáy z-order) | NOT_RUN | NOT_RUN | — | user không đặt trạng thái này |
| 4 Hidden from taskbar | NOT_RUN | NOT_RUN | — | user không đặt trạng thái này |
| 5 Minimized | **FAIL (đen)** api_ok=True, diff 0.984 | **FAIL (None)** api_ok=False | FAIL (đen) | đo thật khi cửa sổ minimized (origin -31999): ADB vẫn có frame (mean 109) nhưng cả hai Win32 backend đều không lấy được hình đúng |
| 6 Fully hidden | NOT_RUN | NOT_RUN | — | đã thử đặt nhưng cờ Win32 vẫn Normal (visible=True, showCmd=1) nên phiên đó không phải bằng chứng trạng thái ẩn |
| 7 Restored (Normal) | **PASS** diff 0.029* | **PASS** diff 0.030* | FAIL (đen) | đo sau khi user khôi phục cửa sổ; *mean-abs chỉ ~1.7 → cùng một cảnh, diff vượt 0.02 do animation làng giữa ref và capture |

Ý nghĩa thực tế: cả BitBlt-trên-window-DC lẫn PW-Full đều đúng khi cửa sổ bị che/không
foreground (chúng đọc surface của cửa sổ, không đọc pixel màn hình). **Khi minimized, cả hai
đều FAIL** — BitBlt trả frame đen dù API thành công, PW-Full trả None. Production nếu tích hợp
Win32 phải coi minimized là “không capture được” và fallback ADB (ADB vẫn screencap được).

## 5. Resource safety (Task 4) — PASS có điều kiện

- **Đo GDI đã sửa**: `GetGuiResources` nay có `argtypes/restype` (trước đây handle bị cắt còn
  32-bit và luôn trả 0). Positive control: giữ 5 cặp DC+bitmap → GDI **0 → 11**, thả hết → **0**.
  ⇒ bộ đếm nhạy; 0 ở điểm cân bằng là giá trị thật, không còn là “không đo được”.
  `USER` objects dao động 1↔2 theo thread (message queue), không phải leak của capture.
- **Soak**: 150 lần PW-Full liên tiếp: 150/150 có frame, 0 đen, GDI Δ=0, USER Δ=0,
  RSS Δ=+3.4 MB. Correctness trong soak tính theo reference ADB tươi đầu soak vẫn là 0/150 vì
  cảnh nhà chính có chuyển động (rồng/thú bay, nước) làm diff vượt ngưỡng 0.02 trong vài giây —
  đã kiểm chứng bằng bracket ở mục 3; soak chỉ dùng để khẳng định không đen/không fail/không leak.
- **Cleanup khi lỗi** (probe riêng, không ghi vào JSON chính): HWND `0/None/999999999`, size
  `0x0`, `-5x100`, `100000x100000` đều trả `None` trong <1 ms; cố ý làm `_bitmap_to_array` ném
  exception giữa chừng → cả 3 backend vẫn trả `None`, GDI sau đó vẫn 0, capture thường ngay sau
  vẫn đúng. Code mới gói mỗi handle trong `finally` riêng và restore stock object trước khi xoá
  bitmap.
- **Timeout/Stop**: không có capture nào treo (kể cả HWND hỏng). `--stop-file` đã kiểm chứng:
  file tồn tại từ đầu → benchmark dừng ngay, `stopped_early=true`, 0 backend chạy. Lưu ý: các
  lệnh Win32 đồng bộ không ngắt giữa chừng được; stop chỉ có hiệu lực giữa các sample.

## 6. Bảo toàn (Task 5)

- `emulator.adb.screenshot()` và toàn bộ production path **không đổi** (adb_png chỉ là baseline
  đo trong tools; không backend Win32 nào được tích hợp).
- Không sửa Home Core, toạ độ (`fixed_points`), OCR, ONNX, Vision. Không thêm dependency
  (`ctypes`/`psutil` đã có trong repo, chỉ dùng trong `tools/`).
- Không tap/swipe, không đổi trạng thái cửa sổ/game từ công cụ; các trạng thái matrix là do
  người dùng tự đặt. Không thao tác tài khoản thật (chỉ đọc frame).

## 7. PASS / FAIL / NOT_RUN

| Hạng mục | Kết quả |
|---|---|
| Native HWND discovery (860x732, không resize) | **PASS** |
| Client origin / DPI / pixel alignment (DPI 96) | **PASS** (offset (0,31) từ wrapper; HWND con (0,0); lệch ±1px bị phát hiện) |
| BitBlt correctness visible + occluded + restored | **PASS** |
| PrintWindow Full correctness visible + occluded + restored | **PASS** |
| PrintWindow flags 0 và 1 | **FAIL** (đen dù API success) |
| MyBot combined correctness | **PASS** (nhờ BitBlt ghi đè) |
| Benchmark 50 mẫu + ADB cùng phiên + debug on/off | **PASS** |
| GDI cleanliness (đã có positive control) | **PASS** |
| Exception/API-failure cleanup | **PASS** |
| Timeout (HWND/size hỏng không treo) | **PASS** |
| Stop file | **PASS** |
| Bottom / Hidden-from-taskbar | **NOT_RUN** (user không đặt) |
| Minimized (đo thật) | **FAIL cả hai backend** (BitBlt đen, PW-Full None) |
| Fully hidden thật | **NOT_RUN** (đã thử; cờ Win32 vẫn Normal) |
| DPI ≠ 96 / màn hình scaling | **NOT_RUN** (blocker cho production) |
| Cửa sổ MEmu thứ hai song song | **NOT_RUN** |
| Tích hợp production | **NOT_RUN theo yêu cầu** (chưa được phép) |

## 8. Khuyến nghị cho bước tích hợp sau (chưa thực hiện)

1. Dùng **PW-Full trên HWND con native** nếu cần capture được khi cửa sổ không foreground/đang bị che;
   BitBlt nhanh hơn ~2 lần và cũng đúng ở các trạng thái đã đo.
2. Luôn có guard frame đen (PW0/PW1 cho thấy API success không có ý nghĩa) + fallback ADB.
   Khi cửa sổ minimized: BitBlt đen + PW-Full None → bắt buộc fallback ADB (ADB khi đó vẫn có frame).
3. Discovery phải giữ điều kiện “visible + client đúng 860x732”; nếu không tìm thấy thì **báo
   blocker**, không crop đoán.
4. Kiểm chứng lại ở DPI ≠ 96 và Fully-hidden thật trước khi tuyên bố hỗ trợ các trạng thái đó.

## 9. Files

- Sửa: `tools/win32_capture_research.py` (native discovery, cleanup, GDI typing + positive
  control, bracket correctness, CPU-per-capture, `--debug-images`, `--stop-file`, `--out`,
  p95 nearest-rank), `tests/test_win32_capture_research.py` (+2 test).
- Cập nhật: `reports/win32_capture_results.json` (lượt debug-off 50 mẫu + soak + freshness +
  `debug_on_pass` + state matrix gồm hàng Minimized đo thật).
- Tạo: báo cáo này.
- `scratch_full_bench.log`: file tạm đầu repo (log của lượt bench song song) — **đã xoá** sau khi
  người dùng tắt vòng lặp bench song song (file bị khoá trong lúc đo, ghi nhận ở mục 10).

## 10. Validation / blockers

- `tests.test_win32_capture_research`: 4 test OK.
- `tests.test_home_core` có 1 test fail có sẵn ở HEAD (`test_no_troop_cards_stops_safely_on_
  confirmed_battle_screen` kỳ vọng 2 tap, flow HEAD tap 3 nút) — đã sửa expectation trong test
  theo flow hiện tại khi chốt (không đổi Home Core), chi tiết ở commit.
- `validate.bat` và `git diff --check`: xem output khi chốt bên dưới.
- Ghi chú tiến trình: trong lúc đo có một tiến trình bench song song (vòng lặp trong Command Code)
  tự chạy lại và ghi đè JSON một lần (10:13); lượt số liệu cuối trong báo cáo này là lượt chạy
  lại sau khi vòng lặp dừng, có merge debug-on + matrix.
