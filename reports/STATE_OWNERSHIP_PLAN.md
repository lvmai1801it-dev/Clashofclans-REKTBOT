# Bản đồ quyền sở hữu trạng thái — Phase 4 (dựng trước khi sửa)

Ngày: 2026-12-09. Revision: `7df7fb7` (Phase 3 V2). Cây source: 98 module, 29.333 dòng, không
thay đổi khi lập bản đồ này. Nguồn dữ liệu: đọc code + grep mọi call site (`BotControl.*`,
`adb.DEBUG_VISION`, `adb._CACHED_TARGET`, `main.*`, `deploy_zone.ENABLED`).

## 1. Thread thực tế của từng writer

| Thread | Vai trò | Nơi chạy |
|---|---|---|
| GUI (Qt main thread) | `crb/form_window.py` | Start/Stop/Pause, checkbox, ghi `main.active_config` khi lưu settings |
| BotWorker (QThread) | `ui/bot_worker.py` → `main.main()` | Vòng chính: mọi ADB/OCR/farming |
| Watchdog (thread thường) | `vision._error_popup_thread` | Đọc popup giữa các khung, ghi `BotControl.hold_until` (device conflict) |
| Remote (Telegram/web) | `smart.remote`, `smart.webdash` → `smart.service` | `back_off()` ghi `hold_until`; `do()` gọi qua `controller` |
| Test | `tests/test_switch_cases.py` | Ghi `main.active_profiles`/`last_profile_switch` cho test |

## 2. Phân tích 13 trạng thái (kết luận hành động)

| # | Trạng thái | OWNER | Ghi hiện tại (module, thread) | Vòng đời / reset | Rủi ro | Phân loại | Hành động |
|---|---|---|---|---|---|---|---|
| 1 | `adb.DEBUG_VISION` | adb (định nghĩa dòng 77) | main (bot thread) — gán vision lúc startup | Cả session; không reset | Thấp: chỉ dùng khi `DEBUG_TAPS`; gán 1 lần | Shared **hợp lệ** (module test/debug, đọc nhiều nơi qua overlay) | Giữ; ghi lại rationale |
| 2 | `adb._CACHED_TARGET` | adb | adb (set_host/port/emulator, prepare_display, ensure_ready, reconnect) + **main.py:667** ghi trực tiếp `adb._CACHED_TARGET = serial` | Invalidate khi đổi host/port/emulator hoặc mất kết nối | Trung bình: main ghi một trường nội bộ của adb mà không qua API; nếu adb đổi cấu trúc cache, main sẽ lỗi âm thầm | **External mutation không cần thiết** | Batch 2: thêm `adb.set_cached_target(serial)` (tên rõ nghĩa, tái dùng biến toàn cục có sẵn) |
| 3 | `attack.deploy_zone.ENABLED` | attack.deploy_zone | crb/form_window (GUI thread) ghi `ENABLED['on']` từ checkbox; deploy_zone đọc | Cả process; không reset | Thấp: dict 1 khóa, chỉ có GUI ghi | Shared **hợp lệ** (config runtime một chiều GUI → engine) | Giữ |
| 4 | `control.BotControl.hold_until` | control | **3 thread ghi trực tiếp**: main (bot + watchdog popup), smart.service (remote) | Đặt khi "Another device is connecting" hoặc `/backoff`; main đợi qua `pause_if_needed`; reset về 0 khi hết hạn hoặc session mới | Trung bình: thời điểm hai writer cùng ghi là thực tế (remote `/backoff` trong lúc popup device) | **External mutation** với API tồn tại chưa được dùng | Batch 1: `set_hold(seconds)` / `clear_hold()`; mọi nơi gọi qua API này |
| 5 | `control.BotControl.paused` | control | bot_worker (run/pause/resume/stop), main chỉ đọc (vòng `pause_if_needed`) | Session; reset khi Start | Thấp: đúng owner nghiệp vụ (worker điều khiển pause), đọc 1 chiều | Shared **hợp lệ** | Giữ — pause/resume thuộc worker vì phải cập nhật Stats |
| 6 | `control.BotControl.running` | control | bot_worker (run=True, stop=False) + **main.py 7 chỗ** (end condition / lỗi startup / handoff) + main() khởi tạo True | Session; False kết thúc vòng chính; finally của worker dọn | Thấp về race (GIL-atomic), nhưng **7 chỗ gán trực tiếp** làm khó đọc ý nghĩa ("tự kết thúc" vs "Stop") | **External mutation có lợi khi qua API** | Batch 1: `reset_session()` (Start), `end_session()` (tự kết thúc — không set stop_requested, giữ hành vi graceful), `request_stop()` (Stop người dùng — set stop_requested) |
| 7 | `control.BotControl.stop_requested` | control | bot_worker (run=False, stop=True, finally=False); adb.py:135 **đọc** để raise BotStopped | Đặt khi Stop; xóa khi session kết thúc / Start mới | Thấp; quan trọng nhất là hợp đồng: True → ADB call kế tiếp raise | Public API của engine | Batch 1: qua `request_stop()`; dòng `finally` của worker giữ gán trực tiếp (dọn dẹp lifecycle của worker, 1 dòng, có comment sẵn) |
| 8 | `control.BotControl.worker` | control | crb/form_window gán `self.worker` lúc dựng cửa sổ; smart.events/service đọc `log_path`, `stats` | Cả life của GUI; thay mỗi lần Start mới | Thấp: thay worker khi worker cũ đã kết thúc | Public API (GUI → engine) | Batch 1: `attach_worker(worker)` |
| 9 | `main.active_config` | main | crb/form_window (GUI): `active_config.update(cfg)` + `apply_config(...)`; main: gán `global_config` | Session; thay khi apply settings từ GUI | Thấp: GUI ghi khi bot dừng (settings khóa khi chạy) | Shared **hợp lệ** | Giữ |
| 10 | `main.active_profiles` | main | main (gán list), test_switch_cases (test) | Session; gán lại khi nạp profile | Thấp | Test-only writer + owner main | Giữ; test được phép (đã ghi trong test) |
| 11 | `main.last_profile_switch` | main | main (timestamp), test_switch_cases | Session; cập nhật khi switch | Thấp | Test-only writer | Giữ |
| 12 | `main.loot_full_confirmed_profiles` | main | **farming** `.add()`/`.clear()` (bot thread) + main (gán lại/clear) | Session; xóa khi Start, khi switch profile, khi chờ 30 phút xong | Thấp về race (một thread ghi); ý nghĩa: set tên profile đã xác nhận đầy kho | Shared **hợp lệ** (bot thread tự cập nhật khi farm) | Giữ — đổi sang API sẽ thêm wrapper không giá trị |
| 13 | `main.profile_loot_status` | main | **ui.bot_worker** ghi `{}` (run/finally/stop); `settings_catalog` ghi chú chỉ-đọc | Session; reset khi Start/Stop | Thấp: chỉ reset, không sửa nội dung ngoài main | Shared **hợp lệ** (lifecycle của worker) | Giữ |

## 3. Kết luận phân loại

- **Shared state hợp lệ (giữ nguyên): 9** — `adb.DEBUG_VISION`, `deploy_zone.ENABLED`,
  `BotControl.paused`, `main.active_config`, `main.active_profiles`, `main.last_profile_switch`,
  `main.loot_full_confirmed_profiles`, `main.profile_loot_status`, và `BotControl.worker`
  (sau khi qua `attach_worker`).
- **External mutation cần bỏ (làm cho owner chịu trách nhiệm): 3** —
  `BotControl.hold_until` (3 thread ghi), `BotControl.running` (7 chỗ gán trong main),
  `adb._CACHED_TARGET` (main ghi trực tiếp).
- **Race condition thực sự: không tìm thấy.** Mọi ghi là gán một thuộc tính (GIL-atomic), không có
  read-modify-write; ba cờ Control được đọc độc lập từng cờ, không có bất biến chéo cờ bắt buộc
  cùng lúc. Thêm Lock/Event chỉ làm chậm hot path (`adb.py:135` đọc `stop_requested` ở **mọi**
  tap/screenshot) mà không mua tính đúng đắn nào → **không thêm lock**.
- **State chỉ dùng cho test:** `main.active_profiles`/`last_profile_switch` có writer test
  (`test_switch_cases.py`) — được phép, đã ghi trong test, không đổi.

## 4. API BotControl sau Batch 1 (contract)

| API | Ý nghĩa | Thay thế chỗ gọi |
|---|---|---|
| `reset_session()` | Start phiên mới: running=True, paused=False, stop_requested=False, hold_until=0 | `bot_worker.run` (3 dòng), `main.main()` (3 dòng) |
| `end_session()` | Bot **tự kết thúc** (end condition / lỗi startup / handoff): chỉ running=False, KHÔNG set stop_requested → unwind graceful như cũ | 7 chỗ `BotControl.running = False` trong main |
| `request_stop()` | Stop người dùng: running=False, paused=False, stop_requested=True → BotStopped ở ADB call kế | `bot_worker.stop()` (3 dòng) |
| `set_hold(seconds)` / `clear_hold()` | hold_until: đặt bằng thời điểm hiện tại + seconds; seconds ≤ 0 → 0 | `smart.service.back_off`, popup device-conflict trong main, hết hạn hold |
| `attach_worker(worker)` | GUI đăng ký worker | `crb/form_window` |

Không tạo: BotStateManager/ControlManager/SessionManager, getter/setter máy móc, Lock/Event mới.
`paused` vẫn do worker ghi trực tiếp (pause/resume phải đồng bộ Stats — một nơi, một ý nghĩa).

## 5. Lỗi nghiệp vụ cũ phát hiện khi lập bản đồ (BUG_FOUND — chưa sửa)

- **BUG_FOUND #1**: `bot_worker.stop()` dừng cả khi `paused=True` nhưng **không** đánh thức vòng
  `while control.BotControl.paused` trong `main.pause_if_needed()` bằng cách nào khác ngoài
  `paused=False` — thực tế `request_stop` đặt `paused=False` nên vòng thoát (đúng). Tuy nhiên
  `smart/events.py` đọc `BotControl.worker` **không kiểm tra None** (`getattr(BotControl.worker,
  'log_path', None)` — an toàn vì dùng getattr trên None vẫn hợp lệ). *Không phải bug.* Giữ ghi chú.
- **BUG_FOUND #2** (nghiêm trọng hơn, ghi lại để quyết định): `main.profile_loot_status` được
  `settings_catalog.py:90` ghi chú là "only ever reset" — xác nhận đúng (3 chỗ đều gán `{}`).
  *Không phải bug.*
- Chưa phát hiện lỗi nghiệp vụ nào cần sửa trong Batch 1; các phân tích chi tiết từng batch
  (Batch 2–6) sẽ bổ sung mục BUG_FOUND riêng nếu có.

## 6. Kết quả thực hiện Phase 4 (bản đồ trước → sau)

| Batch | Hành động | Kết quả ownership |
|---|---|---|
| 1 — BotControl | Thêm API `reset_session` / `end_session` / `request_stop` / `set_hold` / `clear_hold` / `attach_worker`; chuyển mọi nơi gọi | `running`, `hold_until`, `worker` **hết** tình trạng multi-writer; còn lại `paused` + `stop_requested` (worker ghi, đúng hợp đồng) |
| 2 — ADB | Thêm `adb.set_cached_target(serial)`; main.py gọi qua API | `adb._CACHED_TARGET` **hết** writer ngoài (chỉ adb) |
| 3 — Profile | Chỉ characterization tests (9 test): cooldown, switch fail không tăng chỉ số, loot-full set giữ qua switch **có chủ đích** | Không đổi; không tìm thấy race |
| 4 — Config | 5 test mới; `ConfigManager.save()` ghi chú trap pop-in-place; 4 key "multi-writer" xác nhận là runtime-override dict tạm (war/ranked) — false positive | Không đổi hành vi |
| 5 — JSON | Xác minh 5 file: bot.config RMW theo section (an toàn, có fallback khi JSON hỏng), config.json của smart.farm là **per-instance** (false positive theo basename), 3 file updates là lifecycle tuần tự | Không thêm lock (không có bằng chứng) |
| 6 — GUI/Worker | 4 test TeeStream (khoá timeout vẫn ghi — hành vi chủ đích); settings khóa khi bot chạy (đã xác minh) | Không đổi |

Tổng: shared mutable state **13 → 9**; external mutation đã loại bỏ ở 4 trạng thái
(`BotControl.hold_until`, `BotControl.running`, `BotControl.worker`, `adb._CACHED_TARGET`).
