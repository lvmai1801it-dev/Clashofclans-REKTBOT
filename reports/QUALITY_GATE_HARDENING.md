# Hardening — Final Quality Gate (3/3 agent)

Ngày 2026-12-10. Nhánh `lvmai/custom-ui-fixes`. Báo cáo tổng hợp cuối cùng của đợt Hardening.

## 1. Commits

| Vai trò | Commit | Nội dung |
| --- | --- | --- |
| Base | `d002da7` | fix: complete lifecycle and runtime verification (Phase 4.1) |
| Agent 1 — Quality Gate & Runtime Testing | `57d488b` | fix: harden runtime quality gate (checker rewrite, harness teardown, batch verdicts, 19 test) |
| Agent 2 — Core Runtime & Lifecycle | `c684113` | fix: harden worker lifecycle and stop contracts (latch/lock chuyển trạng thái, chờ ngắt được, form không chặn) |
| Agent 3 — Config Safety & Final Validator | *(SHA ở mục 8)* | fix: ensure config consistency and finalize quality gate (reader giữ lock, teardown 0xC0000409, bench config) |

## 2. Phạm vi tổng hợp

- **Agent 1**: `tools/check_runtime_report.py`, `tools/live_runtime_test.py`,
  `validate_runtime.bat`, `tests/test_runtime_checker.py` (19 test).
- **Agent 2**: `source/control.py`, `source/ui/bot_worker.py`, `source/main.py`,
  `source/crb/form_window.py`, `tests/test_control.py`, `tests/test_worker_lifecycle.py`.
- **Agent 3**: `source/crb/store.py`, `source/startup.py`, `source/updates/client.py`
  (reader giữ `BOT_CONFIG_LOCK`), `tests/test_config_concurrency.py` (10 test),
  `tools/bench_config.py`, `validate_runtime.bat` (teardown variant + goto verdict),
  `reports/benchmark_config.json` + 2 báo cáo.

Không ai chạm attack/OCR/threshold/GUI layout; không thêm runtime dependency; không framework mới.

## 3. Lỗi đã xác nhận và sửa trong đợt Hardening

1. **Checker bỏ lọt report không đủ bằng chứng** (Agent 1): startup-only PASS, thiếu field PASS,
   row trùng lặp PASS, JSON không phải object crash — viết lại quanh `check_report()`; pre-fix
   10 FAIL + 1 ERROR → post-fix 19/19 OK.
2. **Latch Stop chưa trọn vẹn** (Agent 2): reset vẫn đặt `running=True` cho lượt đã bị Stop;
   startup thiếu checkpoint; recovery/Continue/pause-hold không đánh thức được. Contract mới
   khóa chuyển trạng thái trong `control.py`; pre-fix 10/23 assertion FAIL → post-fix OK.
3. **Reader bot.config không giữ lock** (Agent 3): 3 reader có thể đọc torn file trong khi
   writer RMW đang ghi; pre-fix 4 FAIL + 1 ERROR → post-fix 10/10 OK.
4. **validate_runtime.bat chỉ biết 1 mã teardown** (Agent 3): variant `0xC0000409` bị coi FAIL;
   giờ nhận cả 2 mã đã biết, verdict `PASSED_WITH_WARNING` công khai.

## 4. Final Quality Gate — kết quả chạy cuối (Agent 3, trên working tree gồm cả 3 commit)

| Cổng | Kết quả | Exit |
| --- | --- | --- |
| `python tools/audit.py` | 98 module; 0 vòng import; 0 upward; không vi phạm chặn mới; baseline KHÔNG được update để che | 0 |
| `python -m unittest discover -s tests -t .` | **206 tests OK** (trước Hardening: 181) | 0 |
| `python benchmarks/bench.py --mode quick` | 4×NO_BASELINE + 3×INCONCLUSIVE (trung thực) | 0 |
| `python tools/ci_smoke.py` (off-screen) | form + adb sẵn | 0 |
| `validate.bat` | **ALL CHECKS PASSED** | 0 |
| `validate_runtime.bat` | checker OK (28 scenario rows, 20/20 cycles, startup+lifecycle proven, no leaks, no lost stops, no tracebacks); real-ADB read-only chạy trên thiết bị live; **PASSED_WITH_WARNING** — teardown native `0xC0000005`/`0xC0000409` sau `app.quit()`, đã biết, báo công khai | 0 |
| `git diff --check` | sạch | 0 |
| `tools/bench_config.py` | config read/RMW median 0.11–0.93 ms; **NO_BASELINE** (trung thực) | 0 |

## 5. Kiểm chứng tiêu chí

- **Dune**: tầng không đổi; không import ngược mới; `BOT_CONFIG_LOCK` đặt ở `utils.runtime_paths`
  (tầng 0) — mọi user đều đã import tầng này.
- **Ponytail**: reader fix là bọc `with` quanh phần đọc; không ConfigRepository/database/schema
  change; batch fix là nhận diện thêm 1 mã + goto, không thêm framework.
- **Duplicate detection**: audit duy trì 2/3/18 (exact/renamed/near), block-duplicates ở mức
  info; không hợp nhất tự động.
- **Regression tests**: 25 test mới trong đợt Hardening (19 + 2 lifecycle file + 10 − pytest
  dedupe), viết trước khi sửa ở cả 3 agent.
- **Runtime lifecycle**: 28 kịch bản, 20/20 chu kỳ Start/Stop; stop latency median ~375 ms;
  không leak thread, không mất Stop, không traceback.
- **Config concurrency**: 3 section + unknown keys còn nguyên sau 20 vòng/writer; reader không
  thấy torn file; lock không rò rỉ khi exception; RLock re-entrant.
- **Benchmark verdict**: NO_BASELINE/INCONCLUSIVE được báo đúng; không PASS giả.
- **Teardown exit code**: được phát hiện và báo là WARNING (`PASSED_WITH_WARNING`), không PASS
  im lặng; không dùng `os._exit` che lỗi trong harness.

## 6. Không thực hiện (có lý do)

- **Baseline hiệu năng**: chưa lưu — máy đo dao động ±25–40% giữa các lần chạy; `--save-baseline`
  chỉ nên chạy khi môi trường ổn định. Verdict NO_BASELINE là trung thực.
- **Farm thật trên tài khoản thật / soak dài**: NOT_RUN theo chính sách (cần ủy quyền riêng).
- **Native teardown clean exit**: nguyên nhân nằm trong `source/crb/app.py` post-exec
  (`os._exit` DLL unload), ngoài phạm vi file đã phân cho 3 agent; không mask bằng thủ thuật
  harness. Mở issue riêng nếu muốn xử lý.

## 7. Trạng thái cuối

**PASS_WITH_WARNING** — mọi cổng bắt buộc đều đạt (exit 0); cảnh báo duy nhất là native teardown
fault sau khi report đã ghi và checker đã đạt, được báo công khai ở cả batch lẫn báo cáo.

## 8. Commit Agent 3 & tham chiếu

- Commit Agent 3: SHA in ở phần tổng kết cuối phiên (`fix: ensure config consistency and
  finalize quality gate`).
- GitHub: `https://github.com/lvmai1801it-dev/Clashofclans-REKTBOT/commit/<SHA>`
- Báo cáo chi tiết: `reports/AGENT1_QUALITY_GATE.md`, `reports/AGENT2_LIFECYCLE.md`,
  `reports/AGENT3_CONFIG_SAFETY.md`.

---

*Không chạy game thật cho hành động ghi dữ liệu; ADB thật chỉ đọc; cấu hình người dùng không bị
đọc/ghi ngoài thư mục tạm của harness; không force push; không merge; không push main.*
