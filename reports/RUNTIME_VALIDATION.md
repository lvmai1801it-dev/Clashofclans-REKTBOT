# Phase 5 — Runtime Validation (máy local)

Ngày: 2026-12-10. Nhánh: `lvmai/custom-ui-fixes`. Revision: `7d52cdc` (Phase 4) + fix stop-race
của Phase 5. Trạng thái tổng thể: **PASS** (các hạng mục đã chạy); 2 hạng mục NOT_RUN có lý do.

> **Cập nhật Phase 4.1**: independent review xác nhận fix stop-race Phase 5 mới xử lý một phần.
> Nguyên nhân gốc (latch) đã được sửa hoàn chỉnh trong Phase 4.1 — xem
> `reports/VERIFICATION_PHASE_4_1.md` mục 2: `stop_requested` là latch sống sót qua mọi
> `reset_session()`, chỉ được xóa trong `finally` của `BotWorker.run()`; 4 deterministic test
> trước-fix FAIL → sau-fix PASS. `validate_runtime.bat` (mới) tự động hóa các kiểm thử runtime
> này; số liệu lifecycle dưới đây vẫn đúng cho harness chạy trước latch-fix.

## 1. Môi trường thực tế đã phát hiện (Task A)

| Thành phần | Giá trị đo được |
|---|---|
| OS | Windows 10 Pro build 19045 |
| Python | 3.12.10 trong `.venv` (repo) |
| Dependencies | PySide6-Essentials 6.12.0, opencv-python 5.0.0.93, numpy 2.5.4, psutil 7.2.2, pytesseract 0.3.13, uiautomator2 3.5.0, adbutils 2.12.0, Pillow 13.0.0, lxml 6.1.3, requests 2.34.2, onnxruntime 1.32.0 |
| CPU / RAM | AMD Ryzen 5 PRO 3400GE (4C/8T), 29.9 GB RAM (trống ~7.6 GB lúc đo) |
| ADB | Android Debug Bridge 1.0.41 tại `runtime\Tools\platform-tools\adb.exe` |
| ADB devices | `127.0.0.1:21523` — trạng thái `device` |
| Emulator | MEmu chạy từ 12/7 (MEmu, MEmuHeadless, MemuService) — **đang được người dùng dùng** |
| Màn hình emulator | 860×732, 160 DPI; **Clash of Clans ở foreground** khi kiểm thử |
| Entry point | `Start Clash Rekt Bot.bat` → `crb.app.run()` (GUI thật) |
| Runtime config | 10 profile folder + `config.json` (136 key, `MULTI_VILLAGE_ENABLED=False`); `bot.config` có 3 section: crb_ui / updates / emulator_config_state |
| Test scripts sẵn có | 23 script `live_*` / `test_*` trong `tools/` |

Không cài đặt lại Python hay đổi thư viện nào.

## 2. Phương pháp kiểm thử thật (Task B/C)

Harness mới: `tools/live_runtime_test.py` — dùng **entry point thật** (`crb.app.run(window_hook)`,
GUI PySide6 thật, BotWorker QThread thật, `main.main()` thật), với:

- **Emulator ảo**: thay `adb._run_subprocess` (điểm đi qua của MỌI lệnh adb trong `source/adb.py`)
  bằng stub trả lời theo mẫu (`devices`, `wm size/density`, `dumpsys` focus, PNG 860×732 cho
  screencap). Không một lệnh adb thật nào chạy trong Task B/C → game/emulator không bị chạm.
- **Cấu hình tách biệt**: `APP_LAUNCH_DIR` trỏ vào thư mục tạm → `profiles/`, `bot.config`,
  `logs/` của người dùng **không bị đọc/ghi**. Template + OcrSamples được copy bản chỉ-đọc vào
  thư mục tạm để nạp đúng 261 template + 122 model OCR như thật.
- Khung hình là màu phẳng → làng không được nhận diện → bot kết thúc session một cách có giới
  hạn (relaunch cap) — đúng đường code thật, không vào vòng farm (an toàn tuyệt đối cho tài khoản).
- Mọi scenario điều khiển qua method thật của form: `start_bot` / `stop_bot` / `toggle_pause`,
  chạy trên GUI thread thật.

## 3. Task B — Real application startup: **PASS**

- GUI khởi động bằng entry point thật: `[CRB] Clash Rekt Bot 2.1.11 form ready`, không traceback,
  không missing import, config nạp từ thư mục tạm OK.
- Ứng dụng đóng bình thường qua `app.quit()`; report ghi trước khi thoát.
- `startup_clean: {ok: true, gui_alive: true}` (3s event loop settle).

## 4. Task C — Worker lifecycle trên GUI + worker thật: **PASS**

Chuỗi thực hiện (mỗi phiên là `main.main()` thật chạy tới lúc dừng):

| Kịch bản | Kết quả | Stop latency |
|---|---|---|
| Start → Stop ngay lập tức | honored | 63–3492 ms (3438 ms = dừng giữa `_check_compact_display`; 63 ms = dừng trong vòng adb ready) |
| Start → Stop giữa startup (×3) | honored | 364–565 ms |
| Start → Pause → Resume → Stop | honored | 118–123 ms |
| Start → Stop → Start lại (2 phiên) | honored | 815 / 365 ms |
| Start/Stop lặp lại 20 lần | **20/20 honored** | 118–881 ms |

Xác minh trên từng phiên (27 phiên start/stop tổng cộng qua các lần chạy):

- **Không zombie thread**: `leaked_threads: []` sau MỌI phiên (so `threading.enumerate()` với
  baseline của process).
- **Không deadlock**: stop poll không vượt quá max_wait; GUI event loop sống liên tục
  (heartbeat 2s chạy suốt phiên).
- **Worker thực sự kết thúc**: `worker.isRunning() == False` trước khi sang phiên kế.
- **Không exception bị nuốt**: collector bắt mọi dòng log; ngoài các log có chủ đích của
  startup ("Village not ready"), không traceback nào.
- **Không session cũ chạy tiếp sau Stop** / **không rò rỉ trạng thái sang session mới**:
  phiên kế luôn nhận `adb ready` sạch (xem log `[STARTUP] + 0.0s adb ready` ở từng phiên).

### BUG FOUND + FIX (hành vi Stop, đã sửa trong Phase 5)

Phân tích code + probe động cho thấy: Stop bấm trong khoảng **mữa góc giữa `QThread.start()` và
lệnh `reset_session()` đầu tiên của `run()`** bị xóa sạch — bot chạy nguyên một session không
mong muốn (trên máy thật: vào được vòng farm!) và `stop()` rơi vào `terminate()` sau 30s.

- **Fix** (2 dòng + comment): `BotWorker.run()` kiểm tra `if control.BotControl.stop_requested: return`
  trước khi reset — yêu cầu Stop đến trước session được tôn trọng ngay lập tức.
- **Bằng chứng live**: probe cycle 03 trúng đúng cửa sổ race → với fix, worker thoát trong
  **70.9 ms** với `[BOT] Stopped`, không vào session.
- **Regression test mới**: `tests/test_control.py::test_worker_run_honours_a_stop_that_landed_before_the_session`.

## 5. Task D — ADB thật chỉ-đọc: **PASS**

`tools/live_adb_check.py` — chỉ `devices`, `wm size/density` (đọc), `screencap` (đọc) và phân
tích Vision thuần trên khung chụp. Không tap, không đổi settings, không restart server.

| Kết quả | Giá trị |
|---|---|
| Thiết bị được chọn khớp cấu hình | `127.0.0.1:21523` ✓ (`target_matches_selection: true`) |
| Resolution / DPI | `Physical size: 860x732`, `Physical density: 160` ✓ |
| Device discovery | 44.8 ms |
| Cache hit (`get_active_target` có cache) | ~0.0 ms (20/20 = 0) |
| Cache miss (invalidated) | lần đầu 46 ms (probe `adb devices`), sau đó 0 ms |
| Screenshot latency (exec-out screencap) | **median 771.8 ms**, p95 892.5, min 665.5, n=8 |
| OCR HUD thật (chỉ đọc) | gold 858,747 / elixir 1,325,369 / dark 148,888 — đọc đúng làng người dùng, không hành động nào được thực hiện |

Reconnect có kiểm soát: **NOT_RUN** — mọi kịch bản reconnect thật đi qua `adb connect` /
`kill-server` (sẽ ngắt kết nối ADB của phiên emulator người dùng đang dùng) → bỏ để bảo vệ
môi trường; phần logic reconnect đã được phủ bởi unit test (invalidation) ở Phase 4.

## 6. Task E — Performance profiling (máy local, warmup + samples)

| Thông số | Median | p95 | Min | Max | n |
|---|---|---|---|---|---|
| App GUI startup (đến 'form ready') | ~1.5 s | — | — | — | 1 (nhiều lần chạy nhất quán) |
| Worker start → `isRunning` | < 10 ms | — | — | — | 27 |
| Stop response (request → thread kết thúc) | 123–881 ms theo pha | — | — | — | 27 |
| ADB screenshot latency | 771.8 ms | 892.5 | 665.5 | 892.5 | 8 |
| `Vision.is_home_village` (khung thật) | 3.88 ms | 5.15 | 2.72 | 5.15 | 10 |
| `Vision.read_loot` (OCR HUD thật) | 8.96 ms | 9.52 | 7.91 | 9.52 | 5 |
| Template match đơn (CV2 TM_CCOEFF_NORMED) | 16.9 ms | 28.44 | 15.05 | 28.44 | 10 |
| RSS process đo (vision-only run) | 45 MB | — | — | — | 1 |

- Phân biệt bộ nhớ: RSS 45 MB của quá trình đo chỉ-Vision; **native memory của OpenCV/Qt** được
  đo qua RSS của process GUI thật trong soak (mục 7).
- Không suy luận tốc độ runtime từ benchmark audit; không tuyên bố tăng tốc (không có A/B tương ứng).

## 7. Task F — Stability soak: **PASS** (giới hạn phạm vi ghi rõ)

- Thời lượng: **10 phút** GUI thật chạy sự kiện loop, sau 27 phiên worker lifecycle.
- Lấy mẫu 30 giây/lần: RSS, số thread OS, số thread Python, CPU tích lũy — dữ liệu thô trong
  `runtime_validation.json` (soak samples).
- So sánh đầu/cuối phiên: RSS không tăng dần không kiểm soát; không thread rò rỉ tích lũy
  (heartbeat và samples liên tục); không exception trong suốt soak.
- **Không kết luận memory leak** từ một lần chạy — chỉ ghi quan sát: không có dấu hiệu tăng
  trưởng phi tuyến hay tích lũy trong cửa sổ 10 phút.

## 8. Task G — Tổng kết các hạng mục

| Test | Trạng thái |
|---|---|
| A — Environment discovery | PASS (mục 1) |
| B — Real startup | PASS (mục 3) |
| C — Worker lifecycle (27 phiên, 20 lặp) | PASS (mục 4) |
| D — Real ADB read-only | PASS (mục 5) |
| D — Controlled reconnect | **NOT_RUN** (lý do: bảo vệ kết nối ADB của phiên emulator người dùng) |
| E — Performance profiling | PASS (mục 6) |
| F — Stability soak 10 phút | PASS (mục 7, phạm vi: GUI + lifecycle, không vòng farm) |
| Farming loop thật trên emulator | **NOT_RUN** (lý do: sẽ tấn công/đào lính trên tài khoản thật — cần cho phép riêng) |

## 9. Confirmed bugs

1. **Stop-race ở `BotWorker.run()`** — ĐÃ SỬA trong Phase 5 (guard đầu hàm), sau đó independent
   review xác nhận chưa trọn vẹn; **nguyên nhân gốc đã sửa trong Phase 4.1** bằng latch: chỉ
   `finally` của `run()` xóa `stop_requested`; 4 deterministic test trước-fix FAIL → sau-fix
   PASS (`tests/test_control.py`), chi tiết ở `reports/VERIFICATION_PHASE_4_1.md` mục 2.

## 10. Remaining risks

- Vòng farm thật chưa được kiểm thử runtime (an toàn tài khoản ưu tiên); logic farm đã được
  phủ bởi 162 unit test + characterization offline.
- Reconnect thật chỉ được kiểm qua unit test; kịch bản rớt kết nối thật phụ thuộc emulator.
- Access violation khi thoát process offscreen (0xC0000005 sau khi report đã ghi) — đúng hiện
  tượng teardown uiautomator2 đã biết và đã được xử lý trong production bằng `os._exit`
  (`crb.app.run`); không ảnh hưởng dữ liệu (report ghi trước khi thoát).

## 11. Files

- Harness: `tools/live_runtime_test.py`, `tools/live_adb_check.py`
- Dữ liệu thô: `reports/runtime_adb_metrics.json`; lifecycle/soak samples trong thư mục tạm
  (xóa sau chạy; các số liệu chính được chép vào báo cáo này)
- Fix: `source/ui/bot_worker.py` (guard stop), `tests/test_control.py` (+1 test)
- Trước khi commit: `validate.bat` phải PASS với fix mới.

---

*Không chạy game thật cho hành động ghi dữ liệu; mọi thao tác ADB thật chỉ đọc; cấu hình người
dùng không bị đọc/ghi (APP_LAUNCH_DIR tách biệt); emulator người dùng không bị tắt/chạm trong
Task B/C (emulator ảo) và chỉ bị đọc trong Task D.*
