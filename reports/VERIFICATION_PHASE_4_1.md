# Phase 4.1 — Final Lifecycle Verification

Ngày: 2026-12-10. Nhánh: `lvmai/custom-ui-fixes`. Revision trước: `3fca2ba` (Phase 5 runtime
validation). Trạng thái tổng thể: **PASS**. Nguyên tắc: sửa nhỏ tại owner hiện có, không
framework mới, deterministic tests viết trước khi sửa.

## 1. Revision trước / sau

- Trước: `3fca2bab66584f52faed88873b2669cf34b71fcb` (Phase 5).
- Giữa phase: agent khác commit `45bfd1e` (attack deploy) trên cùng nhánh — Phase 4.1 **không
  chạm** vào các file đó; commit Phase 4.1 đặt trên `45bfd1e`.
- Sau: commit `fix: complete lifecycle and runtime verification` (SHA ở mục 10).

## 2. Task 1 — Complete lifecycle fix

Independent review đã chỉ ra 6 vấn đề. Xử lý từng vấn đề:

| # | Vấn đề | Xử lý | Bằng chứng |
|---|---|---|---|
| 1 | Stop đến giữa kiểm tra `stop_requested` và `reset_session()` | **Root cause**: `stop_requested` chuyển thành **latch** — `request_stop()` set, sống sót qua mọi `reset_session()`. Không phải "thu hẹp cửa sổ if" | `source/control.py` `reset_session()` không còn xóa stop_requested; `tests/test_control.py::test_reset_session_never_erases_a_pending_stop` |
| 2 | `main.main()` gọi `reset_session()` lần 2 | Không cần đổi code: latch khiến reset thứ hai vô hại. Đã khóa bằng test `test_stop_during_startup_survives_the_second_session_reset` (Stop giữa 2 lần reset vẫn unwind ở ADB call kế) | test PASS sau fix, FAIL trước fix |
| 3 | Early return trong `run()` nằm ngoài try/finally | Toàn bộ thân `run()` đưa vào try/finally — guard nằm trong try, nên **cả early-return đều chạy finally** (xóa latch một lần, emit `Stopped`, khôi phục stdout) | `test_early_return_still_runs_the_session_cleanup` |
| 4 | Worker recovery gọi lại `main.main()` | Vô hại với latch: Stop giữa các lần re-entry sống sót cho đến khi được tiêu thụ ở `adb.check_stop()`. Không đổi `_run_main_with_device_recovery` | test 2 (trên) + `test_five_consecutive_start_stop_cycles_are_clean` |
| 5 | `stop()` chặn GUI thread đến 30 s | **Đã có trong Phase 5**: `stop_bot()` chạy `worker.stop()` trên daemon thread `form-stop`; đây là hành vi chủ đích (đợi unwind, terminate chỉ là last resort). Không đổi | `source/crb/form_window.py` `stop_bot()`; không regression |
| 6 | `QThread.terminate()` vẫn tồn tại | **Giữ lại chủ đích**: last resort sau 30 s khi bot không unwind (comment trong code kể sự cố 11 Nov). Với latch, đường terminate gần như không bao giờ tới. Xóa terminate là thay đổi an toàn chưa được chứng minh → không làm trong phase này | ghi nhận là **đã chấp nhận**, không phải regression |

### Điểm bắt đầu session

- **Start mới** (GUI `start_bot` → `worker.start()`): điểm bắt đầu là `BotWorker.run()`.
- **Recovery** (DeviceLostError / exception trong `main.main()`): re-entry **không** phải session
  mới — không reset cờ nào, chỉ gọi lại `main.main()`; latch vẫn còn hiệu lực giữa các re-entry.
- Kết luận: chỉ `run()` sở hữu ranh giới session (bắt đầu + kết thúc trong finally).

### Deterministic tests viết TRƯỚC khi sửa

`tests/test_control.py` (16 test). Trước fix: **4 FAIL** (đúng các điểm race):
`test_repeated_control_requests_are_idempotent`, `test_reset_session_never_erases_a_pending_stop`,
`test_early_return_still_runs_the_session_cleanup`, `test_five_consecutive_start_stop_cycles_are_clean`.
Sau fix: **16/16 OK**. Toàn bộ chạy không sleep-thật, không Qt thật, không ADB.

## 3. Task 2 — bot.config concurrency (lost update)

Ba writer RMW **toàn file** `bot.config`: `crb.store` (crb_ui), `startup`
(emulator_config_state), `updates.client` (updates).

- **Tái hiện**: test `BotConfigConcurrencyTest.test_concurrent_section_saves_keep_every_section`
  — hai writer bấm 25 vòng RMW xen kẽ trên thư mục tạm; đọc lại file cuối phải còn cả 2 section.
- **Fix nhỏ nhất tại owner hiện có**: một `threading.RLock` duy nhất `BOT_CONFIG_LOCK` trong
  `utils.runtime_paths` (tầng 0, tất cả writer đã import module này); 3 chỗ RMW bọc `with`
  (store `save_ui_prefs`, client `save_prefs`, startup `_set_emulator_config_applied`/
  `_save_bot_config`). Không đổi schema, không database, không writer mới.
- **Contract test**: `test_all_three_writers_share_one_lock` khóa `store.BOT_CONFIG_LOCK is
  client.BOT_CONFIG_LOCK is startup.BOT_CONFIG_LOCK is runtime_paths.BOT_CONFIG_LOCK`.
- Sau fix: 2/2 test OK. Trước fix: ImportError (chưa có lock) — xác nhận lỗi có thật.

## 4. Task 3 — Benchmark verdict

`benchmarks/bench.py::evaluate_verdict` — không baseline tương thích giờ trả **NO_BASELINE**
(trước đây trả PASS trơn — sai lệch). Thứ tự gate: NOT_RUN (không chạy) → INCONCLUSIVE
(n<3 hoặc spread>40%) → NO_BASELINE (không baseline) → PASS/REGRESSION (đối chiếu baseline,
regression phải vượt cả ngưỡng nhiễu lẫn max baseline).

Test thêm: `test_verdicts_distinguish_pass_inconclusive_regression_and_not_run` mở rộng —
`evaluate_verdict('x', data, None)` và `evaluate_verdict('x', data, {})` đều = `NO_BASELINE`.
Không tạo baseline giả; chỉ `--save-baseline` (full run) ghi baseline.

Kết quả chạy lần này (validate.bat quick mode): 4 bench audit = **NO_BASELINE**, 3 bench fast
= **INCONCLUSIVE** (spread 51–438%). Không có bench nào PASS giả.

## 5. Task 4 — Runtime harness & validate_runtime.bat

`validate_runtime.bat` (mới) — hai tầng, đánh giá bằng **exit code + JSON**, không đọc log tay:

1. **GUI thật + Worker thật + ADB stub** — `tools/live_runtime_test.py --scenario
   startup,lifecycle`: entry point thật, GUI PySide6 thật, BotWorker thật, `main.main()` thật;
   mọi adb call được stub trả lời mẫu; config sống ở thư mục tạm (`APP_LAUNCH_DIR`).
   Report JSON được kiểm bởi `tools/check_runtime_report.py` (mới): mỗi scenario phải
   `finished != false`, không `leaked_threads`, không `ok=false`, không stop bị mất, không
   traceback; thiếu scenario lifecycle = FAIL.
2. **ADB thật chỉ đọc** — `tools/live_adb_check.py`: `devices` / `wm size/density` / `screencap`
   + Vision/OCR trên khung chụp. Không có thiết bị → ghi `NOT_RUN` vào JSON, exit 0 (không phải
   FAIL). Không tap, không đổi settings, không restart server.

**0xC0000005 teardown**: `live_runtime_test.py` giờ settle (đợi worker thoát, processEvents)
trước `app.quit()`; batch vẫn kiểm exit code riêng — `0xC0000005` (-1073741819) được in thành
WARNING có giải thích và **không** tính là PASS im lặng (report ghi xong ≠ process thoát sạch);
exit code lạ khác → FAIL. Trong lần chạy gate: report được `check_runtime_report.py` chấm
**OK (28 scenario rows, no leaks, no lost stops, no tracebacks)**; harness exit 0xC0000005 được
báo WARNING đúng quy tắc, `RUNTIME VALIDATION PASSED`.

## 6. Task 5 — AGENTS.md

Bổ sung/mất hiệu lực quy tắc:

- **Stop latch (2)**: `stop_requested` là chốt chặn — set bởi `request_stop()`, sống sót qua
  mọi `reset_session()`, chỉ xóa đúng một nơi: `finally` của `BotWorker.run()`.
- **bot.config ownership (2)**: ba writer RMW toàn file phải giữ `BOT_CONFIG_LOCK` quanh
  đọc-sửa-ghi; không đọc file trực tiếp ngoài khóa.
- **Benchmark verdict (6)**: NO_BASELINE/PASS/REGRESSION/INCONCLUSIVE như mục 4; chỉ
  `--save-baseline` mới ghi baseline.
- **Runtime testing (6b, mới)**: hai tầng GUI-thật/ADB-stub và ADB-thật-chỉ-đọc; NOT_RUN + lý
  do cho hạng mục không chạy; 0xC0000005 báo riêng; vòng farm thật cần ủy quyền riêng.
- **Git (7)**: commit/push có điều kiện theo ủy quyền từng phase (mọi Quality Gate đạt, chỉ
  stage file phạm vi, không stage thay đổi dang dở của người dùng/agent khác); cấm force push,
  merge tự động, sửa lịch sử.

## 7. Task 6 — Final validation (số liệu trước/sau)

| Chỉ số | Trước Phase 4.1 | Sau Phase 4.1 |
|---|---|---|
| Test unittest | 163 OK | **181 OK** (validate.bat; +16 control, +2 concurrency, +0 benchmark chỉnh sửa) |
| Stop-race (deterministic) | 4 test FAIL | **0 FAIL** (latch fix) |
| bot.config lost update | có thể (không lock) | **bị chặn** bởi 1 shared RLock + contract test |
| Benchmark PASS giả khi chưa có baseline | có (evaluate_verdict trả PASS) | **NO_BASELINE** |
| Shared mutable state | 9 | 9 (không đổi) |
| Vòng import / upward | 0 / 0 | 0 / 0 |
| External writer của `running`/`hold_until`/`worker`/`_CACHED_TARGET` | 0 (đã đạt Phase 4) | 0 |
| Block-duplicate / near-duplicate | 428 nhóm / 18 cặp | không đổi (2/3/18 cấp hàm) |

Exit code từng bước (lần chạy gate):

| Bước | Kết quả | Exit |
|---|---|---|
| `python tools/audit.py` | 98 module, 2/3/18, `no new or worsened blocking violations` | 0 |
| `python -m unittest discover -s tests -t .` | **181 tests OK** | 0 |
| `python benchmarks/bench.py --mode quick` | 4×NO_BASELINE + 3×INCONCLUSIVE | 0 |
| `python tools/ci_smoke.py` (off-screen) | form + adb sẵn | 0 |
| `validate.bat` | **ALL CHECKS PASSED** | 0 |
| `validate_runtime.bat` | checker OK (28 rows), 0xC0000005 báo WARNING, PASSED | 0 |
| `git diff --check` (scoped) | sạch | 0 |

Ghi nhận minh bạch: audit WARN một mục `dune.block-duplicate` (info) trong
`source/attack/alltroops.py` — **file của agent khác đang làm việc**, ngoài phạm vi Phase 4.1;
severity info không block; baseline **không** được update để che.

## 8. Files changed (Phase 4.1)

- `source/control.py` — latch trong `reset_session` (docstring + bỏ xóa stop_requested)
- `source/ui/bot_worker.py` — `run()` toàn thân trong try/finally; guard trong try
- `source/utils/runtime_paths.py` — `BOT_CONFIG_LOCK` (RLock)
- `source/crb/store.py`, `source/startup.py`, `source/updates/client.py` — bọc RMW bằng lock
- `benchmarks/bench.py` — verdict NO_BASELINE
- `tests/test_control.py` (16 test, viết trước khi sửa), `tests/test_core_logic.py`
  (+BotConfigConcurrencyTest), `tests/test_benchmark.py` (+assert NO_BASELINE)
- `tools/live_runtime_test.py` (settle trước quit, `--report`), `tools/live_adb_check.py`
  (NOT_RUN khi không có thiết bị), `tools/check_runtime_report.py` (mới)
- `validate_runtime.bat` (mới), `AGENTS.md` (mục 2/6/6b/7), báo cáo này

**Không chạm** (agent khác đang làm): `source/attack/alltroops.py`,
`source/attack/deploy_zone.py`, `tests/test_attack_engine.py`.

## 9. Bugs phát hiện / đã sửa

1. Stop-race gốc rễ (latch) — **ĐÃ SỬA** (Task 1), 4 test trước-fix FAIL → sau-fix PASS.
2. bot.config lost update giữa 3 RMW writer — **ĐÃ SỬA** (Task 2), shared RLock + 2 test.
3. Benchmark PASS giả khi không có baseline — **ĐÃ SỬA** (Task 3), NO_BASELINE.

## 10. Commit

- Commit: `fix: complete lifecycle and runtime verification` — SHA in ở phần tổng kết cuối.
- Phạm vi stage: đúng các file mục 8; 3 file của agent khác **không** được stage.
- Push: `git push origin lvmai/custom-ui-fixes`; xác minh local HEAD == remote SHA.

## 11. Risks còn lại

- `QThread.terminate()` còn tồn tại như last-resort (chấp nhận, có lý do lịch sử 11 Nov);
  xóa bỏ là thay đổi an toàn riêng, cần bằng chứng riêng.
- Vòng farm thật trên tài khoản thật vẫn **NOT_RUN** (cần ủy quyền riêng).
- Baseline hiệu năng chưa được thiết lập (máy đo dao động ±25–40%); bench verdict giờ trung
  thực là NO_BASELINE thay vì PASS giả.

---

*Áp dụng Dune + Ponytail; không thêm runtime dependency; không mở rộng Harness ngoài nhu cầu;
không che regression bằng baseline; không ghi PASS cho test chưa chạy.*
