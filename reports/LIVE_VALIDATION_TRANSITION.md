# REKTBOT — Test Cleanup & Live Validation

**Gate bắt buộc trong phạm vi được phép đã đạt.** Dọn 53 file test, gỡ 7 blocker audit, xác minh Close khi app idle và ADB thật. Không làm M3; chưa kiểm thử vòng đời worker đang chạy.

## Phạm vi và caller

- HEAD thực tế và reference: `6a25798bad045ca9e914f51c5a10bd87988d248e`, nhánh `lvmai/custom-ui-fixes`. Đã đọc `AGENTS.md` tại HEAD.
- Kiểm kê `tests/`, `tools/test_*.py`, `tools/live_*.py`, `source/test_switch_cases.py`, hai công cụ Win32, runtime report checker, `benchmarks/`, hai batch validate và workflow installer. Đối chiếu tên file, module, import, lệnh CLI và caller. Không còn caller thực thi từ production, tools hay CI tới file đã xóa. Changelog/báo cáo cũ giữ nguyên làm lịch sử, không phải lệnh của gate hiện tại.
- Giữ `tools/audit.py` và baseline v2. Không bỏ kiểm tra Dune, duplicate, complexity, dead code hay state ownership; không cập nhật baseline. Audit nhận đúng tên gốc của import alias đang được dùng: `wait_until`, `resolve_adb_path` không còn báo sai.
- Giữ `tools/ci_smoke.py` và workflow installer/update không đổi. Giữ `benchmarks/bench.py` và `tools/bench_config.py` cho đo hiệu năng tùy nhu cầu, không buộc chúng vào gate. Giữ `tools/win32_capture_research.py` vì còn là chẩn đoán render/ADB thật, khác fixture W5. Không tích hợp Win32 vào production.
- Giữ chẩn đoán `tools/check_vision_ratio.py`, nhưng nhận đường dẫn ảnh do người chạy truyền vào, không phụ thuộc ảnh do probe cũ tạo.
- Giữ `tools/live_adb_check.py` làm kiểm tra ADB thật. Không đổi gameplay, tọa độ, OCR, ONNX, template, runtime paths, vendor, Python **3.12.10**, profile, config hay log người dùng.

## File đã xóa và LOC

**53 file, 8,392 → 0 LOC.**

### Suite offline (28 file, 4,713 → 0 LOC)

- `tests/__init__.py`
- `tests/test_adb_cache.py`
- `tests/test_architecture.py`
- `tests/test_attack_engine.py`
- `tests/test_audit_tool.py`
- `tests/test_battle_reward.py`
- `tests/test_benchmark.py`
- `tests/test_config_concurrency.py`
- `tests/test_control.py`
- `tests/test_core_logic.py`
- `tests/test_debug_log.py`
- `tests/test_gui_boundary.py`
- `tests/test_home_core.py`
- `tests/test_home_star_bonus.py`
- `tests/test_home_storage.py`
- `tests/test_memu_zoom.py`
- `tests/test_phase2_verification.py`
- `tests/test_profile_state.py`
- `tests/test_rage_cast.py`
- `tests/test_red_close_button.py`
- `tests/test_resolution_contract.py`
- `tests/test_runtime_checker.py`
- `tests/test_smart_logic.py`
- `tests/test_vision_bars.py`
- `tests/test_win32_capture.py`
- `tests/test_win32_capture_fixture.py`
- `tests/test_win32_capture_research.py`
- `tests/test_worker_lifecycle.py`

### CLI test trong source (1 file, 47 → 0 LOC)

- `source/test_switch_cases.py`

### Probe/mock/stub và fixture cũ (24 file, 3,632 → 0 LOC)

- `tools/check_runtime_report.py`
- `tools/live_bb_only.py`
- `tools/live_bb_readonly.py`
- `tools/live_goto_bb.py`
- `tools/live_main_handoff.py`
- `tools/live_main_ocr_fail.py`
- `tools/live_menu_check.py`
- `tools/live_preflight.py`
- `tools/live_preflight_ocr_off.py`
- `tools/live_profile_switch.py`
- `tools/live_runtime_test.py`
- `tools/live_set_bb_only.py`
- `tools/live_startup_wait.py`
- `tools/live_state.py`
- `tools/test_debug_dump.py`
- `tools/test_main_handoff.py`
- `tools/test_startup_bugs.py`
- `tools/test_startup_detectors.py`
- `tools/test_startup_wiring.py`
- `tools/test_stop_live.py`
- `tools/test_wall_log.py`
- `tools/test_wall_logic.py`
- `tools/test_wall_thresholds.py`
- `tools/win32_capture_fixture.py`

### Files cập nhật

| File | LOC trước | LOC sau |
|---|---:|---:|
| `AGENTS.md` | 155 | 119 |
| `pyproject.toml` | 28 | 23 |
| `requirements-dev.txt` | 10 | 9 |
| `tools/audit.py` | 3059 | 3066 |
| `tools/live_adb_check.py` | 130 | 105 |
| `validate.bat` | 46 | 21 |
| `validate_runtime.bat` | 76 | 10 |
| `tools/check_vision_ratio.py` | 48 | 33 |

## Gate và kết quả lần đầu

`validate.bat` chạy audit Dune, kiểm tra syntax Python và import production, dừng ở bước lỗi. CI smoke giữ riêng. `validate_runtime.bat` chỉ dùng ADB thật: `devices`, `wm size/density`, `exec-out screencap`; không tap, reconnect, đổi setting hay ghi vào emulator. Exit **0 = PASS** của bước ADB, **1 = FAIL**, **3 = NOT_RUN**. Kiểm tra GUI production riêng và ghi exit thực, không lấy ADB PASS thay cho lifecycle.

| Phép kiểm | Exit thực | Kết quả |
|---|---:|---|
| `validate.bat` | 1 | **FAIL** ở audit: 0 cycles, 0 upward, 7 dead-code blocker. Syntax/import không được batch gọi vì dừng sớm, đã chạy riêng. |
| Python syntax `compileall` và import production | 0 / 0 | PASS. Có cảnh báo escape trong docstring `tools/bench_config.py` đã tồn tại. |
| Installer CI smoke off-screen, checkout cục bộ | 0 | PASS: import 26 module và mở form. Không dùng làm bằng chứng emulator. |
| `validate_runtime.bat`, MEmu thật | 3 | **NOT_RUN** cho bước OCR tự động vì Vision không xác nhận HUD làng chính sẵn sàng trên ảnh tối. Game ở foreground. Không tap để thay đổi màn. |
| ADB thật + native frame + Debug trong lần chạy đó | — | Thiết bị online, **860×732 / 160 DPI**, **6/6** ảnh hợp lệ. Trung vị chụp + giải mã **1.112,35 ms**. Debug Log ghi event, RAW khớp từng pixel, Overlay native và khác RAW. Ảnh để cục bộ, không commit. |
| OCR production độc lập trên đúng ảnh RAW ở trên | 0 | **3/3** số Gold/Elixir/Dark khớp HUD nhìn thấy; không chỉnh ảnh. Không thay đổi verdict batch vì detector chưa xác nhận HUD sẵn sàng. |
| GUI production mở và Close khi worker chưa Start | 3221225477 | Form mở và có log `[LAUNCH]`. Close đúng cửa sổ thử nghiệm: **FAIL native teardown, 0xC0000005** (signed `-1073741819`). Không dùng stub; không đóng app đang dùng của người dùng. |
| Start/Pause/Resume/Stop | — | **NOT_RUN**: Start hiện không có cổng chỉ đọc chặn thao tác game; pause không thể khóa startup nguyên tử. Không tự đánh/đổi tài khoản. |
| `git diff --check HEAD` | 0 | Không lỗi whitespace. |

## Blocker ghi nhận lần đầu

- 7 hàm mất caller khi xóa test: `attack.attacklogic.jitter`, `builder_base.run_only`, `core.scheduler.gate`, `donate.run_only`, `emulator.ui2_zoom.zoom_out_verified`, `emulator.win32_capture.window_state`, `walls.cost_region_from_add_button`. Không xóa API sản phẩm hoặc thêm tham chiếu giả trong đợt dọn test; không nới baseline.
- App crash khi Close dù worker chưa Start. ADB thật và OCR đọc được không chứng minh teardown sạch.
- Bước ADB/OCR tự động cần HUD làng chính sáng, không lớp che. Vòng đời worker cần cách chặn tác động gameplay hoặc ủy quyền riêng.

Ở lần đầu, giữ thay đổi cục bộ vì gate chưa đạt. Không merge hoặc force push.

## Xác minh sau khi xử lý hai blocker

- **Dead-code:** bỏ 7 hàm không còn caller và các helper chỉ phục vụ nhánh đã bỏ. Không tháo cả production module. Audit báo **0 lỗi chặn mới/nặng hơn**, **0 vòng import**, **0 phụ thuộc ngược tầng**; baseline v2 giữ nguyên. `validate.bat` exit **0** (audit, syntax, import); installer smoke off-screen exit **0**.
- **Close:** trên Windows, lỗi cũ tái hiện lúc thoát ngay cả khi worker chưa chạy. Probe đối chiếu cho thấy vòng lặp Qt đã trả về và `cleanup_children()` đã xong trước đường thoát cưỡng bức cũ. `source/crb/app.py` giữ nguyên cleanup và mã thoát, thay `os._exit(code)` bằng `raise SystemExit(code)` để Python/PySide dọn bình thường; không tắt faulthandler và không ngủ cứng. Không sửa logic Start hay gameplay.
- **Xác minh GUI idle thật:** mở `runtime/run_bot.py` với `CRB_INSTANCE_DIR` trỏ thư mục tạm mới, không autostart; đợi cửa sổ hiện và gửi `WM_CLOSE` đúng cửa sổ của phiên thử. **6/6** lần ở checkout thử + **3/3** lần trong checkout thật (1 `python.exe`, 2 `pythonw.exe`): tất cả exit **0**, có log `[LAUNCH]`; không tự Start worker. Không dùng fixture hay đụng tiến trình người dùng.
- **ADB thật sau cleanup:** `validate_runtime.bat` exit **0**, **6/6** ảnh native đúng **860×732 / 160 DPI**, HUD làng chính được nhận diện, OCR Gold/Elixir đọc được, Debug Log + RAW/Overlay hợp lệ. Trung vị chụp và giải mã **919,52 ms** trong lượt này, không phải so sánh hiệu năng.
- **Còn chưa kiểm tra:** Start/Pause/Resume/Stop hoặc Close đang có worker chạy: **NOT_RUN** vì không có cổng an toàn ngăn gameplay. Không dùng kết quả idle để khẳng định vòng đời worker đã đạt. Không làm M3.

### LOC phần xử lý blocker

| File | Trước | Sau |
|---|---:|---:|
| `source/attack/attacklogic.py` | 634 | 627 |
| `source/builder_base.py` | 434 | 411 |
| `source/core/scheduler.py` | 133 | 47 |
| `source/donate.py` | 372 | 294 |
| `source/emulator/ui2_zoom.py` | 449 | 418 |
| `source/emulator/win32_capture.py` | 339 | 333 |
| `source/walls.py` | 577 | 573 |
| `source/crb/app.py` | 102 | 92 |
