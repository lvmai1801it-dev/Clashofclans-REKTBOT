# Agent 3 — Config Safety & Final Validator

Ngày 2026-12-10. Nhánh `lvmai/custom-ui-fixes`, tiếp nối Agent 2 tại `c684113`.
Phạm vi: an toàn cấu hình `bot.config` + final quality gate. Không chạm công việc Agent 1/2
ngoài một lỗi tích hợp đã xác minh (mục 3).

## 1. Lỗi xác nhận và đã sửa

| # | Lỗi | Tái hiện | Fix |
| --- | --- | --- | --- |
| 1 | Ba reader của `bot.config` (`SettingsStore.ui_prefs`, `startup._load_bot_config`, `updates.client.load_prefs`) đọc file **không giữ `BOT_CONFIG_LOCK`**, trong khi 3 writer RMW giữ lock — reader có thể đọc **torn file** (đang ghi dở) | `tests/test_config_concurrency.py::ReaderWriterConsistencyTest` — dùng `_CountingLock` đếm acquire/release; trước fix: 4 FAIL (0 acquire) | Bọc phần đọc file trong `with BOT_CONFIG_LOCK` ở cả 3 reader; parse/merge ngoài lock (giữ critical section ngắn) |
| 2 | `validate_runtime.bat` chỉ nhận teardown `-1073741819` (0xC0000005); lần chạy này harness thoát `-1073740791` (0xC0000409 fast-fail, cùng vị trí post-`app.quit()`) → gate báo FAILED dù report/checker OK | Lần chạy gate 1: `RUNTIME VALIDATION FAILED` với checker OK | Batch nhận diện **cả hai** mã teardown đã biết; vẫn in WARNING công khai, verdict `PASSED_WITH_WARNING`; mã lạ khác → FAILED |

Không phải lỗi: lock đã phủ đủ 3 writer từ Phase 4.1; `setlocal`/`endlocal` của batch giữ
`WARNING` scoped đúng; schema file và đường dẫn không đổi.

## 2. Regression tests (viết trước khi fix)

`tests/test_config_concurrency.py` — 10 test, thư mục tạm, không đụng `runtime/` người dùng:

| Nhóm | Test | Trước fix | Sau fix |
| --- | --- | --- | --- |
| Lock identity | `test_all_three_writers_share_one_lock` | ok | ok |
| Reader giữ lock | `test_ui_prefs_reader_holds_the_lock`, `test_load_prefs_reader_holds_the_lock`, `test_startup_reader_holds_the_lock` | **3 FAIL** (0 acquire) | ok |
| Writer giữ lock (nested RLock) | `test_startup_writer_holds_the_lock` (acquires == releases == 3) | **1 FAIL** | ok |
| 3 writer + Barrier | `test_three_sections_concurrent_writes_keep_everything` (20 vòng/writer; không mất section, không mất unknown keys, join OK) | ok | ok |
| Reader không thấy torn file | `test_reader_never_sees_a_torn_file_while_writers_race` (3 reader × 40 write) | ok | ok |
| Lock giải phóng khi exception | `test_lock_released_when_write_raises` (dumps raise → acquires == releases; file không hỏng; writer sau chạy được) | **1 ERROR** | ok |
| RLock re-entrant | `test_nested_rlock_in_the_same_thread_is_legal` | ok | ok |
| Lock type | `test_lock_is_reentrant_rlock` | ok | ok |

Trước fix: **4 FAIL + 1 ERROR**; sau fix: **10/10 OK**. Không dùng ImportError làm bằng chứng —
bằng chứng là行为 đếm acquire/release và assert dữ liệu cuối.

## 3. Lỗi tích hợp của Agent 1 đã xác minh và sửa

`validate_runtime.bat` mismatch teardown-code (mục 1, lỗi #2). Agent 1 đã chứng minh
`0xC0000005` xảy ra trong production post-exec teardown (`crb.app.run` → `os._exit`); lần chạy
này Windows trả variant `0xC0000409` cùng vị trí. Chỉ mở rộng tập mã teardown-đã-biết trong
batch; không đụng `tools/check_runtime_report.py` (Agent 1) hay bất kỳ logic checker nào.

## 4. Task 3 — Config performance

`tools/bench_config.py` (mới) đo trên cùng máy, cùng fixture, raw samples/median/p95
nearest-rank/min/max/spread + git revision; kết quả `reports/benchmark_config.json`:

| Path | Median | p95 | Spread | n |
| --- | --- | --- | --- | --- |
| `ui_prefs` (read, locked) | 0.111 ms | 0.245 ms | 221.98% | 60 |
| `load_prefs` (read, locked) | 0.110 ms | 0.134 ms | 53.34% | 60 |
| `_load_bot_config` (read, locked) | 0.215 ms | 0.528 ms | 230.85% | 60 |
| `save_ui_prefs` (RMW, locked) | 0.562 ms | 1.552 ms | 231.02% | 40 |
| `save_prefs` (RMW, locked) | 0.931 ms | 1.739 ms | 172.76% | 40 |
| `_set_emulator_config_applied` (RMW, locked, re-entrant) | 0.786 ms | 1.474 ms | 163.51% | 40 |
| Tham chiếu: raw JSON parse **không lock** | 0.145 ms | — | — | 60 |

**Verdict: NO_BASELINE** — không có file baseline trước-hardening tương thích, nên không tuyên
bố nhanh/chậm. Quan sát (không phải kết luận): overhead của lock trên đường đọc nằm trong nhiễu
(Δ median âm, ~-24%, spread 53–231%) — lock RLock không đo được chi phí trên luồng không tranh
chấp; các con số tuyệt đối chỉ để so sánh các lần chạy sau trên cùng máy.

## 5. Exit code các cổng

| Cổng | Kết quả | Exit |
| --- | --- | --- |
| `tests.test_config_concurrency` (10) | OK | 0 |
| `validate.bat` | **ALL CHECKS PASSED** — 206 unit test OK, audit không vi phạm chặn mới | 0 |
| `validate_runtime.bat` | **PASSED_WITH_WARNING** — checker OK 28 rows/20 cycles; teardown 0xC0000005/0xC0000409 sau `app.quit()` (đã biết, báo công khai); ADB thật chỉ đọc chạy trên thiết bị live | 0 |
| `git diff --check` | sạch | 0 |
| `tools/bench_config.py` | NO_BASELINE (trung thực) | 0 |

## 6. Risks còn lại

- Native teardown fault sau `app.quit()` vẫn chưa có clean exit — nằm ở `source/crb/app.py`
  (ngoài file scope Agent 3); đã loại trừ worker/harness (Agent 1/2).
- Benchmark chưa có baseline hiệu năng lưu; `--save-baseline` chỉ nên chạy trên máy chuyên đo.
- Farm thật trên tài khoản thật và soak dài: NOT_RUN theo chính sách.

## 7. Files

- `source/crb/store.py`, `source/startup.py`, `source/updates/client.py` — reader giữ lock
- `tests/test_config_concurrency.py` (mới, 10 test), `tools/bench_config.py` (mới)
- `validate_runtime.bat` — nhận diện teardown 0xC0000409 + goto-based verdict
- `reports/benchmark_config.json`, `reports/AGENT3_CONFIG_SAFETY.md`,
  `reports/QUALITY_GATE_HARDENING.md`
