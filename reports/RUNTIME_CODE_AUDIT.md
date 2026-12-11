# RUNTIME CODE AUDIT — runtime/run_bot.py + vòng đời app

- HEAD: `c424627`. Đã đọc **toàn bộ** `runtime/run_bot.py` (200 dòng) và các module đối chiếu:
  `source/crb/app.py` (102), `source/ui/bot_worker.py` (237), `source/core/control.py` (110),
  `source/core/debug_log.py` (191), `source/core/debug_dump.py`, `source/updates/engine.py`
  (các đoạn startup_hook/apply/scope), `source/utils/runtime_paths.py` (92).
- Mục tiêu: startup, update recovery, diagnostics, exception handlers, monkey patch, auto-restart,
  stop/close, headless, multi-instance, file handle, native crash, log trùng lặp.

## 1. Startup

| # | Finding | Bằng chứng | Rủi ro | Đề xuất |
|---|---|---|---|---|
| 1.1 | run_bot đặt app root, **chdir về instance dir** trước khi import module bot | run_bot.py:29-37 (`DATA = CRB_INSTANCE_DIR or RUNTIME`, `APP_LAUNCH_DIR`, `os.chdir(DATA)`, `sys.path.insert(SOURCE)`) | none | **KEEP** |
| 1.2 | `UIAUTOMATOR2_DATA` env set theo `runtime/Tools/uiautomator2_data` | run_bot.py:35 | none — khớp loader ui2_zoom.py:27-49 | **KEEP** |
| 1.3 | `main()` mở diagnostics trước khi import module bot | **VERIFIED (đọc mã):** `def main()` tại dòng 130; `_open_diagnostics()` tại 147; guard `if __name__ == "__main__":` tại 198 gọi update hook rồi `main()` | Không bao phủ lỗi trước `_open_diagnostics()` | **KEEP** |
| 1.4 | GUI tạo qua `crb.app.run(hook)`; loop rebuild window khi đổi ngôn ngữ | app.py:77-88 (`while True: WindowClass() → hook → show → exec`) | none | **KEEP** |
| 1.5 | App gọi `os._exit(code)` sau `faulthandler.disable()` + 0,5 s sleep | app.py:91–102 | **VERIFIED (đọc mã):** workaround hiện có, không phải bằng chứng lỗi teardown đã được giải quyết | **KEEP** |

## 2. Update recovery

| # | Finding | Bằng chứng | Rủi ro | Đề xuất |
|---|---|---|---|---|
| 2.1 | `_finish_update_first()` chạy **trước mọi import module bot**; skip cho farm instance | run_bot.py:46-50 (`if os.environ.get("CRB_INSTANCE_DIR"): return`) | none | **KEEP** |
| 2.2 | Load engine bằng importlib từ file (không qua package) | run_bot.py:52-55 (`spec_from_file_location("crb_update_engine", SOURCE/"updates"/"engine.py")`) | none (engine là stdlib-only) | **KEEP** |
| 2.3 | Verdict `exit` → updater đang chạy, app tự mở | run_bot.py:59-60 + engine.py:877-879 (`_updater_busy` → 'exit') | none | **KEEP** |
| 2.4 | Verdict `restart` → set `CRB_UPDATE_LAUNCHED` (LAUNCH_ENV) + **relaunch chính nó**: `subprocess.Popen(..., creationflags=0x00000208)` (DETACHED+NEW_GROUP? — 0x00000208 = DETACHED_PROCESS \| CREATE_NEW_PROCESS_GROUP... thực ra 0x208 = CREATE_NO_WINDOW(0x08000000)? — KHÔNG: 0x00000208 = DETACHED_PROCESS(0x8) \| NEW_PROCESS_GROUP(0x200)) trên Windows, `os.execv` trên POSIX | run_bot.py:61-68 | Thấp — tự relaunch đúng argv | **KEEP** |
| 2.5 | Journal/health state machine: 'started' → so health.json version/timestamp → finish_ok; window không mở → `_fail(... launch=False)` + 'restart' | engine.py:886-918 | none | **KEEP** |
| 2.6 | Catch-all trong `startup_hook` **không bao giờ chặn** app mở | engine.py:859-866 (log + 'go') | none | **KEEP** |
| 2.7 | `_report_started` báo update engine biết app mở thành công | run_bot.py:71-77 + QTimer 1500 ms (173) + updates/client.py:381 | Thấp — exception bị nuốt, chỉ ghi diag | **KEEP** |
| 2.8 | Update **scope** đè `runtime/run_bot.py`, Start scripts, launcher/, templates_860x732/, CSV/, uiautomator2_data/; **không đụng** profiles/bot.config/logs/.crb/adb | engine.py:46-52 | none | **KEEP** |

## 3. Diagnostics (3 kênh, không trùng mục đích)

| Kênh | File | Bằng chứng |
|---|---|---|
| **Diagnostics cấp process** (trước và trong debug session) | `logs/diagnostics-<stamp>.log` + `logs/faults-<stamp>.log` | run_bot.py:80–93 (diagnostics lock-guarded, append, line-buffered; fault handler), 111–127 (worker), 149–155 (Qt), 172,176 (status/finished) |
| **Session log** (stdout tee) | `logs/log-<stamp>.txt` | bot_worker.py:120-130 (`resolve_writable_path('logs/log-...')`, TeeStream) |
| **Feature debug** (unified debug system) | `logs/log-<stamp>_<uuid>/debug.log` + images | debug_log.py:106-160 (`_event`, `debuglog`, `debuglog_img`; MAX_EVENTS 10k, MAX_BYTES 64 MB, DEBUG_MAX_IMAGES), prune 7 ngày (49-58 + bot_worker.py:120) |

| # | Finding | Bằng chứng | Rủi ro | Đề xuất |
|---|---|---|---|---|
| 3.1 | `diag()` vẫn hoạt động trong session; chỉ bỏ qua khi `_diag is None` | **VERIFIED (đọc mã):** `_diag` ban đầu `None`, được mở trong `main()`; không phụ thuộc trạng thái debug session; process con chỉ re-import không tự mở log | Không suy ra mọi lỗi native được log | **KEEP** |
| 3.2 | `diag("STATUS", s)` mirror toàn bộ `worker.status` vào diagnostics log | run_bot.py:172 | Thấp — dư I/O khi bot chạy, nhưng hữu ích khi không có session log | **KEEP** (có thể gate theo flag sau) |
| 3.3 | Qt warnings/criticals vào diag qua `qInstallMessageHandler` | run_bot.py:149-155 | none | **KEEP** |
| 3.4 | `win32_capture.capture` ghi `debuglog` + `debuglog_img` mỗi lần capture | win32_capture.py:331-335 | Thấp — chỉ tốn khi DEBUG_IMAGE bật (debug_log chỉ ghi khi `_session` active) | **KEEP** |
| 3.5 | Secret redaction cho event fields | debug_log.py:21-22, 97-103 | none | **KEEP** |

## 4. Exception handlers (run_bot.py)

| # | Vị trí | Handler | Đánh giá |
|---|---|---|---|
| 4.1 | run_bot.py:57-58 | `except Exception: return` — update hook thất bại thì vẫn mở app | Đúng chủ đích (không bao giờ chặn start). Ghi log traceback? KHÔNG (chưa có diag file lúc này). Rủi ro: lỗi update bị nuốt câm. Thấp |
| 4.2 | run_bot.py:76-77 | `_report_started` catch → `diag("UPDATE", ...)` | OK |
| 4.3 | run_bot.py:96-98 | `_excepthook` → diag("UNCAUGHT") rồi chain `sys.__excepthook__` | OK |
| 4.4 | run_bot.py:101-104 | `_thread_excepthook` → diag("THREAD") đầy đủ traceback | OK |
| 4.5 | run_bot.py:122-125 | Monkey-patch worker: catch BaseException → diag("BOT-CRASH") → **re-raise** | OK — không nuốt |
| 4.6 | run_bot.py:122 | `except BaseException` (bao gồm KeyboardInterrupt/SystemExit) | Cần thiết cho diagnostics; re-raise nên không chặn unwind. OK |
| 4.7 | engine.py:861-866 | catch-all → 'go' | Đúng chủ đích |

Không có bare `except:` (không kèm loại) trong run_bot.py — kiểm tra toàn file.

## 5. BotWorker monkey patch

`run_bot.py:111-127`: `_install_worker_hooks()` lưu `original_run = BotWorker.run`, thay bằng wrapper
ghi `diag("BOT", "worker started"/"worker returned normally")`, `diag("BOT-CRASH", traceback)` và
**re-raise**; được cài trong `main()` (156) trước `crb.app.run`.

- Patch nằm **trên class method**, không phải instance → mọi BotWorker instance đều có.
- Không đụng `stop_requested`, không gán `running/hold_until/worker` → tuân thủ ownership Phase 4
  (AGENTS.md §2); clear stop latch vẫn chỉ ở `control.BotControl.finish_session()` (control.py:43-51)
  được gọi từ `BotWorker._finish_session()` (bot_worker.py:152-155) trong `finally` của `run()`.
- Rủi ro: nếu module khác cũng patch `BotWorker.run` thì chồng nhau — hiện chỉ run_bot patch. **KEEP**.

## 6. Auto-restart / recovery (3 tầng)

| Tầng | Bằng chứng | Giới hạn |
|---|---|---|
| **App-level** (worker.finished → start lại worker) | run_bot.py:175-188 — skip khi `win.user_stop`; cửa sổ 30 phút (1800 s) sliding; tối đa `--auto-restart N`; delay 30 s qua `QTimer.singleShot(30000, win.start_bot)` | N = argv, default 0 (tắt) |
| **Worker-level** (main() lỗi → chạy lại main) | bot_worker.py:159-204 — `DeviceLostError` → restart emulator, tối đa 3/30 phút (174-177); Exception khác → log traceback + 15 s, tối đa 5/30 phút (194-200); quá hạn → raise (worker chết → tầng app quyết định) | hard-count mỗi 30 phút |
| **ADB-level** | adb.py:477-537 — `RECONNECT_SECONDS = 150` (481): reconnect → kill-server/start-server; `ensure_connected` 3 attempt (540-577) | 150 s |

Đánh giá: ba tầng **không trùng lặp logic** (đơn vị thời gian và loại lỗi khác nhau); counters
độc lập. Rủi ro chồng lấn: tầng app restart trong khi tầng worker vẫn recover — nhưng tầng app
chỉ đăng ký hẹn giờ sau khi worker `finished`. **VERIFIED (đọc mã):** hook bỏ qua lúc `user_stop` đã bật; callback `QTimer.singleShot(30000, win.start_bot)` không kiểm tra lại cờ tại điểm hẹn. **INFERRED:** Stop/Close sau khi đã lên lịch cần kiểm chứng riêng. **NOT_RUN:** tương tác Stop/Close với auto-restart bật, gồm tình huống hẹn giờ đang chờ. Harness `validate_runtime.bat` chỉ chạy `startup,lifecycle`, không chứng minh đường đi này. **KEEP** trong M2.5.

## 7. Stop/Close lifecycle

| # | Finding | Bằng chứng |
|---|---|---|
| 7.1 | **Stop latch duy nhất được clear** ở `BotControl.finish_session()` | control.py:43-51 (comment: "Called only in BotWorker.run()'s finally") — gọi từ bot_worker.py:155 |
| 7.2 | `BotWorker.stop()` → `request_shutdown` → `BotControl.request_stop()` (API ownership) | bot_worker.py:80-83, 220-223 |
| 7.3 | Chờ shutdown hợp tác 30 s → `terminate()` cưỡng chế → khôi phục stdout + watchdog cleanup | bot_worker.py:225-237 |
| 7.4 | run_bot **không** clear latch, không gán trực tiếp `running/worker` | run_bot.py toàn file — chỉ đọc `win.worker.finished/status`, `win.start_bot`, `win.user_stop` |
| 7.5 | Đóng app: `cleanup_children()` kill process con (trừ emulator + `KEEP_PIDS` updater) | app.py:49-74 (updates/client.py:34 `KEEP_PIDS`) |
| 7.6 | run_bot không cài signal handler/atexit; dọn dẹp phụ thuộc Qt closeEvent + finally của worker | — |
| 7.7 | `main.stop_error_popup_watchdog_for_cleanup()` gọi ở 4 nơi (bot_worker.py:142,179,202,233) | dọn popup watcher trước khi thoát |

**Rủi ro nhẹ (7.3):** `terminate()` (QThread.terminate) giữa chừng có thể để adb subprocess mồ côi;
được `cleanup_children()` (app.py:49-74) dọn khi app đóng — chấp nhận được. **KEEP**.

## 8. Headless mode

run_bot.py:136-146: `--headless` → `QT_QPA_PLATFORM=offscreen`, `CRB_HEADLESS=1`;
`--web-port` → `CRB_WEB_PORT`; `sys.argv = sys.argv[:1]` để Qt không thấy flag;
`CRB_LAUNCH_ARGS` (139) lưu argv để update mở lại app cùng tham số. `--classic` là arg legacy
đã retire, `argparse.SUPPRESS` (135) — **DELETE_CANDIDATE** khi chắc không còn shortcut dùng.

## 9. Multi-instance (farm)

- `CRB_INSTANCE_DIR` chọn DATA riêng cho từng instance (run_bot.py:33); farm instance **bỏ qua**
  update recovery (49-50 — app chính lo updates).
- `os.chdir(DATA)` (37) → mọi đường tương đối (builder_base `logs/bb_state.json` — builder_base.py
  STATE_FILE; csv_script `logs/csv_frame.png` — csv_script.py:605,619; adb `debug_tap_overlay`
  `debug_tap_<stamp>.png` — adb.py:802-806) ghi vào instance dir, tách bạch giữa instance.
- Chú ý: `csv_script.scripts_dir` fallback `APP_LAUNCH_DIR or os.getcwd()` (csv_script.py:303-305) —
  APP_LAUNCH_DIR = DATA nên ổn, nhưng chạy trực tiếp `python main.py` không qua run_bot thì
  APP_LAUNCH_DIR không có → cwd = repo root → đọc CSV/ ở root (repo root không có CSV/) →
  list_scripts rỗng. Rủi ro chỉ ảnh hưởng dev-run. **KEEP** (ghi chú).

## 10. File handle ownership

| Handle | Mở ở | Đóng ở | Đánh giá |
|---|---|---|---|
| `_diag` | run_bot.py:83 (`open(DIAG_PATH, "a", buffering=1)`) | Không đóng (process lifetime) | OK — lock-guarded, chết cùng process. **KEEP** |
| faults log | run_bot.py:84 | Không giữ reference; faulthandler sở hữu | OK — comment 43: multiprocessing children không log |
| Session log `fh` | bot_worker.py:126 | `finally` bot_worker.py:145-149 (nested finally đảm bảo end_session chạy sau close) | Tốt |
| TeeStream lock | bot_worker.py:24-37 | acquire(timeout=1.0) chống thread chết giữ lock | Tốt |
| debug_log event | debug_log.py:118-123 | open/close mỗi event | OK, I/O thấp (rate-limit 1/s/key) |
| `_finish_update_first` Popen | run_bot.py:66 | Không wait — đúng ý (app mới tự mở) | OK |

## 11. Native crash handling

- `faulthandler.enable(faults, all_threads=True)` (run_bot.py:84–85) — ghi native traceback vào
  `logs/faults-<stamp>.log` khi handler còn được bật, cả trước lẫn trong debug session. **KEEP**.
- **VERIFIED (đọc mã):** `app.py:97–101` tắt faulthandler trước `os._exit`; `validate_runtime.bat` nhận diện hai mã teardown `0xC0000005` / `0xC0000409` là `PASS_WITH_WARNING` khi dữ liệu harness đạt.
  Workaround hiện có không chứng minh native teardown sạch. Nguyên nhân/khắc phục triệt để vẫn chưa giải quyết; mã thoát thực tế của lượt M2.5 ghi trong báo cáo gate.

## 12. Log trùng lặp — kết luận

- Ba kênh log (§3) khác phạm vi, **có thể cùng ghi trong session**: diagnostics/faults theo process;
  session log thu stdout trong phiên worker; debug log ghi event/ảnh theo tính năng và cấu hình.
  Không xóa kênh nào.
- Điểm dư duy nhất: `diag("STATUS")` mirror (3.2) + `main.profile_loot_status = {}` clear ở
  **2 nơi** (bot_worker.py:117 và 156) — vô hại, **MERGE_CANDIDATE** nhẹ (không làm trong phase này).

## 13. Tổng hợp đề xuất

| File | Tag |
|---|---|
| runtime/run_bot.py (toàn bộ) | **KEEP** — bootstrap sống ngoài package, update engine đè đúng file này (engine.py:48) |
| `_install_worker_hooks` (run_bot.py:111-127) | **KEEP** |
| Auto-restart tầng app (run_bot.py:175-188) | **KEEP** |
| `--classic` suppressed arg (run_bot.py:135) | **DELETE_CANDIDATE** (sau khi xác nhận không launcher nào còn truyền; bootstrap.ps1:105 vẫn truyền `--classic` khi có flag → xoá cả hai cùng lúc) |
| `diag("STATUS")` mirror (run_bot.py:172) | **SIMPLIFY** (tuỳ chọn: gate theo flag) |
| app.py `os._exit` + faulthandler.disable (app.py:95-102) | **KEEP** — workaround AV teardown có mốc kiểm chứng |
| bot_worker terminate fallback (bot_worker.py:225-237) | **KEEP** |
| `main.profile_loot_status = {}` ×2 (bot_worker.py:117,156) | **MERGE_CANDIDATE** (nhẹ) |

## 14. VERIFIED / INFERRED / NOT_RUN

- **VERIFIED (đọc mã):** đường vào `run_bot.py`, vòng đời diagnostics, wiring auto-restart/Stop/Close và workaround teardown.
- **INFERRED:** callback hẹn giờ và lỗi native teardown là các rủi ro còn lại, không phải kết quả test hành vi mới.
- **NOT_RUN:** `--headless` / áp dụng update thật; auto-restart bật cùng Stop/Close; thử nghiệm riêng để xác nhận từng nguồn diagnostics thực sự tạo bản ghi trong phiên.
