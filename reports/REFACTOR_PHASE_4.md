# Refactor Phase 4 — Dune Architecture & State Ownership

Ngày: 2026-12-10. Nhánh: `lvmai/custom-ui-fixes`. Revision trước: `7df7fb7`; revision sau: commit
Phase 4 (xem mục 19). Nguyên tắc: **Audit First, Refactor Second**; chỉ đổi ownership, không đổi
hành vi nghiệp vụ, thuật toán attack/OCR, ngưỡng template, GUI hay dependency runtime.

## 1. Revision trước / sau

- Trước: `7df7fb77997b9682ad65fd72c233f1136593fc39` (Phase 3 V2).
- Sau: commit mới trên cùng nhánh (SHA ở mục 19), working tree sạch sau commit.

## 2. Batch đã thực hiện

| Batch | Nội dung | Gate |
|---|---|---|
| 1 — BotControl ownership | 6 API nhỏ trong `control.py`; chuyển 12+ chỗ gọi ở `ui/bot_worker.py`, `main.py`, `smart/service.py`, `crb/form_window.py`; 11 test mới | validate.bat PASS |
| 2 — ADB state ownership | `adb.set_cached_target(serial)`; main.py:667 qua API; 12 test mock toàn bộ ADB | validate.bat PASS |
| 3 — Profile isolation | 9 characterization test (không đổi source): cooldown, switch-fail, loot-full set | validate.bat PASS |
| 4 — Config ownership | 5 test ConfigManager; docstring cảnh báo trap `save()`; xác minh 4 key "multi-writer" là runtime-override dict tạm | (gom với gate cuối) |
| 5 — JSON file ownership | Xác minh 5 file, không thêm lock (không có bằng chứng cần thiết) | (gom với gate cuối) |
| 6 — GUI/Worker boundary | 4 test TeeStream (khoá timeout vẫn ghi — hành vi chủ đích, đã khoá thành test) | validate.bat PASS |

## 3. Batch chưa thực hiện và lý do

- Không còn batch nào trong phạm vi Phase 4. Các mục "không làm" theo ràng buộc: không tách
  `form_window.py`, không viết lại GUI, không hợp nhất 428 block-duplicate groups, không đổi
  update protocol, không chuyển JSON sang SQLite, không thêm EventBus/DI/async.

## 4. File/hàm đã sửa (source)

| File | Thay đổi |
|---|---|
| `source/control.py` | +6 classmethod: `reset_session`, `end_session`, `request_stop`, `set_hold`, `clear_hold`, `attach_worker` (+49/-0) |
| `source/ui/bot_worker.py` | `run()` → `reset_session()`; `stop()` → `request_stop()` |
| `source/main.py` | `main()` đầu → `reset_session()`; 7 chỗ `running = False` → `end_session()`; hold: `clear_hold()` / `set_hold(wait_seconds)`; `adb._CACHED_TARGET = serial` → `adb.set_cached_target(serial)` |
| `source/smart/service.py` | `back_off()` → `BotControl.set_hold(...)` (hết ghi trực tiếp từ remote thread) |
| `source/crb/form_window.py` | `control.BotControl.worker = self.worker` → `attach_worker(...)` |
| `source/adb.py` | +`set_cached_target(serial)` (owner tự quản cache) |
| `source/profiles/config_manager.py` | docstring cảnh báo trap `save()` pop-in-place (chỉ chú thích, không đổi hành vi) |

Test mới: `tests/test_control.py` (11), `tests/test_adb_cache.py` (12),
`tests/test_profile_state.py` (9), `test_core_logic.py` +5 config, `tests/test_gui_boundary.py` (4).

## 5. State ownership trước / sau

Shared mutable state: **13 → 9**. Bị loại khỏi danh sách shared (chỉ owner ghi, qua API):

- `control.BotControl.running` — trước: main (7 chỗ) + ui.bot_worker; sau: chỉ control.py
- `control.BotControl.hold_until` — trước: main (2 thread) + smart.service; sau: chỉ control.py
- `control.BotControl.worker` — trước: crb.form_window; sau: chỉ control.py
- `adb._CACHED_TARGET` — trước: adb + main; sau: chỉ adb

Còn lại 9, được review và **chấp nhận có lý do** (STATE_OWNERSHIP_PLAN.md): `paused` +
`stop_requested` (worker là chủ pause/resume/cleanup — phải đồng bộ Stats), `adb.DEBUG_VISION`
(hook debug gán 1 lần), `deploy_zone.ENABLED` (config runtime một chiều GUI → engine),
`main.active_config` (GUI ghi khi bot dừng), `main.active_profiles`/`last_profile_switch`
(writer test), `main.loot_full_confirmed_profiles` (bot thread tự quản), `main.profile_loot_status`
(worker chỉ reset).

## 6. External writer trước / sau

- Trước: 10 trạng thái có ≥2 writer; các ghi ngoài owner: 12+ chỗ gán trực tiếp.
- Sau: 9 trạng thái shared (tất cả có lý do được giải trình); external writer chỉ còn các cặp
  đã được review chấp nhận. Test `test_architecture` khóa đúng 9 trạng thái — bất kỳ trạng thái
  hoặc writer mới nào sẽ fail ngay.

## 7. Config ownership trước / sau

- 4 key báo "nhiều writer" (CSV_ATTACK_SCRIPT, SELECTED_ATTACK_STRATEGY, EMULATOR_SELECTION,
  START_PROFILE) — xác minh: `war.py`/`ranked.py` chỉ ghi vào **dict tạm** (`copy.copy(cfg)`)
  cho một lần tấn công, không persist; EMULATOR_SELECTION/START_PROFILE là global config với
  2 đường ghi hợp lệ (GUI settings + rename/selection flow). **Không đổi scope/schema.**
- `ConfigManager.save()`: xác minh 8 call site — 6 an toàn (dict nội bộ/copy), `save_to_all_profiles`
  đã dùng `cfg.copy()`, `save_current_config` an toàn vì `_ctl_changed` đã persist global key
  ngay khi widget đổi (settings khóa khi bot chạy). Trap pop-in-place được ghi docstring + test.

## 8. JSON ownership trước / sau

| File | Kết luận |
|---|---|
| `bot.config` | 3 writer (crb.store `crb_ui`, startup `emulator_config_state`, updates.client `updates`) — RMW **theo section**, mỗi writer chỉ đè section của mình, reader chịu được JSON hỏng (fallback section). Cùng process, không đa tiến trình → **không thêm lock** (không có bằng chứng lost update hay corruption thật). |
| `config.json` | smart.farm ghi **`<instance>/profiles/config.json` per-instance** — false positive theo basename; `crb.store` ghi QUA ConfigManager (một đường). |
| `info.json` / `last_result.json` / `pending.json` | lifecycle tuần tự của hệ update: client tạo pending → app đóng → engine (tiến trình riêng) tiêu thụ → last_result. Không đồng thời. |

## 9. Regression test trước / sau

121 → **162 test** (tất cả OK, ~20s). Chi tiết: test_core_logic 29→34, test_control 11,
test_adb_cache 12, test_profile_state 9, test_gui_boundary 4. Không test nào bị xoá/yếu;
test_architecture chặt hơn (khóa đúng 9 trạng thái chấp nhận — trạng thái/writer mới = FAIL).

## 10. Source LOC trước / sau

29.333 → **29.368** (+35: 6 API control.py +49, set_cached_target +6, docstring +2; bù phần
thu gọn chỗ gọi −22). Tăng rất nhẹ là giá của ownership API — không ép giảm LOC.

## 11. Function count trước / sau

1.201 → **1.206** (+5 classmethod công khai của control.py, +1 `adb.set_cached_target`).

## 12. Duplicate counts trước / sau

2 exact / 3 renamed / 18 near (không đổi). Block-duplicate 428 nhóm (không quét lại để so sánh
trong Phase 4 — không hợp nhất gì mới).

## 13. Architecture violations

Cycles 0, upward 0 — **không thay đổi**. Không thêm late-binding import để né Dune (Batch 1 chỉ
dùng import sẵn có; `smart/service.py` vẫn lazy-import control như cũ). Không thêm trạng thái
toàn cục mới; không thêm external writer.

## 14. Benchmark và mức độ tin cậy

| Bench (quick mode) | Trước Phase 4 | Sau Phase 4 | Verdict |
|---|---|---|---|
| audit-index | 2836 ms | 2644 ms | PASS (chưa có baseline hiệu năng) |
| function-duplicates | 3159 ms | 1949 ms | PASS |
| block-duplicates | 2795 ms | 2314 ms | PASS |
| full-audit | 11 704 ms | 10 222 ms | PASS |
| vision-bar-ratio / cv2-template-match / config-io | INCONCLUSIVE | INCONCLUSIVE | spread 56–86% |

**Không tuyên bố nhanh/chậm**: các bench audit đo harness (không phải runtime bot); dao động giữa
các lần chạy trên máy này vẫn ±25% (audit-index 2596→2836→2644) nên chênh lệch nằm trong nhiễu.
Control transition API đo riêng: direct write 0.147 µs vs API 0.110 µs (10k lần gọi/mẫu, 50 mẫu,
warmup 100; `set_hold` 0.327 µs do gọi `time.time()`) — **verdict NO_BASELINE**, chênh lệch ở bậc
nanogiay, không đủ bằng chứng kết luận.

## 15. Baseline changes

`reports/audit_baseline.json` (v2) được cập nhật **tường minh sau khi nợ đã trả**: 3 trạng thái
control + `_CACHED_TARGET` hết multi-writer → bỏ khỏi baseline. Trước: 13 shared-state identity;
sau: 9. Sau cập nhật, audit báo "no new or worsened blocking violations" — không mục NEW nào bị
che. Lịch sử trước/sau: `git show 7df7fb7:reports/audit_baseline.json` vs bản mới.

## 16. Behavior differences (xác minh Task 7)

| Khác biệt Phase 2 (`Vision.find_treasure_*`) | Phân loại | Bằng chứng |
|---|---|---|
| Fallback `cc_request_templates` khi thiếu template chính | **Compatible improvement** | `cc_request_templates` nạp từ nhóm `cc_requests` — key đặt theo mục đích; một key `treasure_hunt` ở đó là template hunt thật, không phải template không liên quan. Ngưỡng 0.85 và toạ độ tâm giữ nguyên. |
| Template lớn hơn ảnh → None thay vì crash OpenCV | **Intentional improvement** (guard) | Chỉ đổi crash → None; trường hợp cũ là crash. |
| Template 3 kênh tự chuyển xám | **Intentional improvement** | Trước đây template 3 kênh sẽ so khớp sai (so BGR-3ch với xám); nay đúng chuẩn xám. |

Không phát hiện regression; không cần đổi thuật toán nhận diện. `wait_until` giữ hợp đồng gọi
`cond()` lần cuối sau deadline; `feature_due` short-circuit — đã khoá bằng test Phase 3.

## 17. Bugs phát hiện nhưng chưa sửa

- Không có BUG chưa sửa trong phạm vi Phase 4. Ghi chú phân tích (đều kết luận *không phải bug*):
  `smart/events.py` đọc `BotControl.worker` bằng `getattr(..., None)` — an toàn;
  `main.profile_loot_status` "only ever reset" — xác nhận đúng;
  TeeStream vẫn ghi khi khoá timeout — hành vi chủ đích chống deadlock, nay có test khoá.
- Nghi vấn đã điều tra và loại: "global edit bị mất khi lưu profile" — `_ctl_changed` persist
  global key ngay khi widget đổi, nên Save-profile không mất gì.

## 18. Risks và blockers

- **BLOCKER: không có.**
- Rủi ro còn lại (đã chấp nhận, có recovery): bot.config RMW giữa GUI và update-check trong cùng
  process — cửa sổ hẹp, reader tự phục hồi khi JSON hỏng; cần bằng chứng thật mới thêm lock.
- `BotControl.paused`/`stop_requested` vẫn do worker ghi trực tiếp — hợp đồng có chủ đích;
  nếu sau này cần thêm thread ghi cờ pause, phải đưa qua API trước.
- Bench fast-mode INCONCLUSIVE về spread — không dùng để kết luận hiệu năng runtime bot.

## 19. Exit code từng bước (Task 12)

| Bước | Kết quả | Exit |
|---|---|---|
| `python tools/audit.py` | 98 module, 2/3/18, không vi phạm mới | 0 |
| `python -m unittest discover -s tests -t .` | **162 test OK** | 0 |
| `python benchmarks/bench.py --mode quick` | 4 PASS + 3 INCONCLUSIVE (spread) | 0 |
| `python tools/ci_smoke.py` (off-screen) | form + adb sẵn | 0 |
| `validate.bat` (cả 4 bước) | ALL CHECKS PASSED | 0 |
| `git diff --check` | sạch | 0 |

Đ gates theo batch: Batch 1 PASS (132 test) → Batch 2 PASS (144) → Batch 3–6 → cuối cùng 162.

## 20. Tổng kết

**PASS.** Shared mutable state 13 → 9 (4 external mutation loại bỏ qua ownership API), 162 test
OK, 0 vòng import, 0 upward, không đổi hành vi nghiệp vụ, không thêm dependency, không ép số liệu.

---

*Không chạy game/emulator, không tài khoản thật, không xoá dữ liệu người dùng, không reset
working tree. Commit/push thực hiện theo ủy quyền của Task 13 sau khi mọi Quality Gate đạt.*
