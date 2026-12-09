# Phase 3 V2 — Xác minh, tính đúng đắn của audit & dò trùng lặp khối

Ngày: 2026-12-09. Nhánh: `lvmai/custom-ui-fixes`. Trạng thái tổng thể: **PASS** (không có BLOCKER,
không phát hiện behavior regression nào của Phase 2). Toàn bộ Phase 3 nằm trong working tree,
chưa commit; `source/` không thay đổi.

## 1. Phạm vi source thực sự đã quét

| Chỉ số | Giá trị |
|---|---|
| Module Python (`source/**/*.py`) | 98 |
| Dòng nguồn | 29.333 (giữ nguyên từ Phase 2) |
| Symbol (class + hàm) | 1.256 (55 class, 1.201 hàm/method) |
| Import cấp module / trong hàm (lazy) | 255 / 180 |
| Suite câu lệnh quét block-duplicate | 1.251 — trạng thái **COMPLETE**, 0 bucket bị bỏ qua |

`tools/` và `tests/` được đọc để kiểm tra tên có còn được dùng (dead-code) nhưng không nằm trong
chỉ mục kiến trúc. `runtime/Tools/**` (uiautomator2 bên thứ ba) cố ý không quét; chỉ `runtime/*.py`.

## 2. Git revision

- HEAD: `63def1427bbbee9fa1e3dc7628078dfa897ccc49` (không đổi trong Phase 3 — không commit/push/merge).
- Revision đối chiếu Phase 2: chính commit trên; diff Phase 2 so với `4206fb2` (harness v1.0).
- Working tree Phase 3 chỉ đổi: `tools/audit.py`, `benchmarks/bench.py`, `validate.bat`, `AGENTS.md`,
  `tests/` (4 file), `reports/` (báo cáo + baseline v2). `git status source/` — **trống**.
- Benchmark ghi kèm `git_revision` (kèm hậu tố `-dirty`) trong `reports/benchmark.json`.

## 3. Findings trước/sau (cùng cây source, so sánh chứng cứ)

| Chỉ số | Phase 2 ghi nhận | Phase 3 đo lại | Ghi chú |
|---|---|---|---|
| Vòng import / import ngược tầng | 0 / 0 | 0 / 0 | không đổi |
| Nhóm trùng khít (exact) | 2 | 2 | không đổi |
| Nhóm đổi tên (renamed) | 3 | 3 | không đổi |
| Cặp gần giống (near) | 12 | **18** | xem giải thích A/B dưới đây |
| Import không dùng | 4 (có lý do giữ) | 4 | không đổi |
| Hàm không tham chiếu | 7 | 7 (6 `documented`) | không đổi |
| Test unittest | 75 | **121** | +46 test Phase 3 |
| Block trùng lặp | 124 cặp (quét thử nghiệm cửa sổ 4 câu lệnh) | **428 nhóm / 875 vị trí** | cùng cây source, thuật toán khác — xem mục 3.2 |

### 3.1 Near 12 → 18 là độ chính xác detector, không phải code xấu đi

Chạy A/B **trên cùng một cây source không đổi**: nạp `tools/audit.py` tại `63def14` (detector cũ) và
bản hiện tại, gọi `find_duplicates` cho cả hai:

- Cũ: identical 2 / renamed 3 / **near 12** (khớp số Phase 2 ghi nhận — xác nhận số liệu tham chiếu đúng).
- Mới: identical 2 / renamed 3 / **near 18**.
- 8 cặp chung; **4 cặp cũ biến mất** — đều là false positive của chuẩn hoá thô cũ (mọi biến cục bộ
  thành cùng một token `V`, xoá sạch quan hệ biến): `_get_cached_adb_path↔_get_cached_target`,
  `find_donate_buttons↔_green_buttons`, `_launch_game↔_stop_game`, `smart/events.load↔learn.history`.
  Sau khi chuẩn hoá mới bảo toàn quan hệ biến, các cặp này rơi dưới ngưỡng 85%.
- **10 cặp mới** là ứng viên thật mà detector cũ bỏ sót (bucket >80 phần tử bị bỏ qua âm thầm +
  pre-filter thô): ví dụ `Vision.find_army_button↔find_army_dropdown`, `MultiCheck.__init__↔MultiCheckTree.__init__`,
  `startup.start_adb↔kill_adb_server`, `ConfigManager._ensure_global_defaults↔_ensure_profile_defaults`.

Kết luận: diff = 100% do detector; nợ kỹ thuật của source không tăng. Baseline đã được làm mới
tường minh theo đúng quy trình (mục 6), không để "NEW" ảo.

### 3.2 Block duplicate 124 → 428: vì sao

Phép quét Phase 2 (124 cặp) dùng cửa sổ cố định 4 câu lệnh, so từng cặp, không khử chồng lấn,
không kiểm ngưỡng AST node. Detector Phase 3: khối tối đa (maximal span), khử cửa sổ con,
gom nhóm theo hash chuẩn hoá, tách ranh giới `if/else/try`, ngưỡng ≥4 câu lệnh & ≥30 AST nodes.

Phân bố 428 nhóm: EXACT_BLOCK 21, RENAMED_BLOCK 9, INTRA_FUNCTION_CLONE 7, NEAR_BLOCK 391
(similarity 85.1–98.1%). Mỗi finding có finding_id/group_id/file/qualname/dòng/stmts/nodes/
similarity/confidence/classification/lý do — đủ trong `reports/block_duplicates.json`.

## 4. Kiểm soát false positive (candidate ≠ finding đã xác minh)

- **TRUE_CLONE không bao giờ tự gắn** — chỉ qua bảng `VERIFIED_BLOCK_NOTES` sau khi đọc code tay.
  Test khoá: `test_near_block_and_gui_boilerplate_classification` assert không có TRUE_CLONE tự sinh.
- 6 nhóm đã xác minh tay: 4 TRUE_CLONE (`ClanGames._handle_cg_troops` vòng tap+HSV lặp;
  `autoit_ocr.normalize_yellow_loot` lọc pixel lặp; `farming.run_farming↔main.main` chuỗi thoát
  Builder Base; `ClanGames._busy↔_failed` khối ROI màu) và 2 GUI_BOILERPLATE đã xác minh
  (`_build_cg_cat_page↔_build_tree_cat_page`, `icons.pixmap↔logo_pixmap`).
- 5 nhóm NEAR_BLOCK bị phân loại `DIFFERENT_RESPONSIBILITY` (API/thuộc tính khác ≥3 dấu) — không
  phải clone dù khung giống.
- 133 nhóm `GUI_BOILERPLATE` (khuôn dựng widget Qt) tách khỏi logic nghiệp vụ.
- 286 nhóm còn `NEEDS_REVIEW` — là **candidate**, chưa ai xác minh; không đếm là nợ đã chắc chắn.
- Không tạo abstraction (không có GenericManager/BaseBuilder/Factory) — đúng ràng buộc.

## 5. Giới hạn của detector (đã ghi trong báo cáo, không che)

1. `dune.near-duplicate` chỉ so **toàn hàm**; trùng khối trong hàm do rule riêng `dune.block-duplicate` (info) đảm nhiệm.
2. Similarity cao **không** phải bằng chứng tương đương ngữ nghĩa (yêu cầu 10 của Task 2): toàn bộ
   near/block chỉ là ứng viên cần đọc code.
3. NEAR_BLOCK đa số là GUI builder (khuôn Qt); ngưỡng 4 câu lệnh/30 nodes bỏ sót khối nhỏ hơn.
4. Dead-code là suy luận tĩnh; `documented` chỉ nghĩa là "có tên trong docs/CHANGELOG" — docs có thể cũ.
5. State ownership: alias cục bộ/`setattr` động gắn `SUSPECTED_WRITER`, không truy vết interprocedural.
6. Benchmark audit-index dao động ±44% giữa hai lần chạy trên cùng máy (1799→2596 ms) — xem mục 9.

## 6. Baseline migration (v1 → v2) và tính chính danh

- v1 lưu danh sách chuỗi display; v2 lưu **identity ổn định** (rule + path + qualname + loại,
  không phụ thuộc số dòng) tách khỏi **metric** (line_count, complexity, duplicate_score) và
  **số lần xuất hiện** (multiset, không dùng set).
- Baseline được làm mới **tường minh** sau Task 2 (thuật toán đổi → token stream đổi → identity v1
  lỗi thời). Cờ: `--bootstrap-baseline` (chỉ khi chưa có), `--migrate-baseline` (nâng cấp không
  chấp nhận nợ mới), `--update-baseline` (nợ đã chấp nhận).
- **Kiểm tra không che lỗi**: chạy `evaluate_baseline` đối chiếu baseline với findings hiện tại —
  `new/worsened/improved/resolved` đều rỗng; số identity/occurrence khớp từng rule
  (vd `dune.lazy-import`: 127 identity / 180 occurrences; `dune.block-duplicate`: 292 identity /
  428 occurrences). Không có mục nào bị giấu để PASS.
- Thiếu/hỏng/sai-version baseline → **exit 2**, không tự tạo (test
  `test_missing_corrupt_and_invalid_schema_baselines_fail` khoá).
- Phân loại gate: NEW (error/warn → block), WORSENED (CC tăng → block; >5 dòng → block; +1–5 dòng,
  score +0.02 → warn), IMPROVED/RESOLVED (không block). INFO không bao giờ block (test khoá).

## 7. New/worsened violations

**Không có.** `audit.py` exit 0 với thông điệp "no new or worsened blocking violations vs baseline";
`warnings` cũng rỗng. Gate chạy đầy đủ 428 nhóm block + 13 trạng thái dùng chung + 180 lazy import
không bị cắt ở mức JSON (test `test_findings_beyond_display_caps_are_not_truncated_in_gate_or_json`
nạp 210 vi phạm CC + 66 cặp near đều tới đủ gate/JSON).

## 8. Test count và kết quả (exit code từng bước)

| Bước | Kết quả | Exit |
|---|---|---|
| `python -m unittest discover -s tests -t .` | **121 test OK** (20.1 s) | 0 |
| `tests.test_core_logic` | 29 test OK | 0 |
| `tests.test_smart_logic` | 17 test OK | 0 |
| `tests.test_vision_bars` | 8 test OK | 0 |
| `tests.test_phase2_verification` (Task 1: find_treasure_*, wait_until, feature_due, API compat) | 17 test OK | 0 |
| `tests.test_audit_tool` (Task 2/3/4/6/7: chuẩn hoá AST, baseline, block, state, import graph) | 42 test OK | 0 |
| `tests.test_architecture` (Dune gate: cycle/upward/parse/layers/shared-state) | 5 test OK | 0 |
| `tests.test_benchmark` (Task 8: validation, partial run, verdicts) | 3 test OK | 0 |
| `python tools/audit.py` | 98 module, 2/3/18, không vi phạm mới | 0 |
| `python tools/ci_smoke.py` (off-screen) | form + adb sẵn | 0 |
| `git diff --check` | sạch | 0 |
| `validate.bat` | **ALL CHECKS PASSED** | 0 |

Test Phase 2 không bị yếu đi: 75 test cũ vẫn nguyên; test_architecture còn **chặt hơn**
(khóa đúng 13 trạng thái dùng chung — trạng thái/writer mới fail ngay). Không đổi kỳ vọng test
nào để lấy màu xanh.

## 9. Benchmark và độ tin cậy

Cơ chế: warmup (1 cho slow, 3–5 cho fast), raw samples, median, p95 **nearest-rank** (phương pháp
ghi trong báo cáo), min/max, IQR, spread %, OpenCV thread count, fixture identity, git revision,
verdict PASS/REGRESSION/INCONCLUSIVE/NOT_RUN. `--only` ghi `benchmark_partial.json`, không đè
báo cáo full (test khoá). `--mode quick` (validate hằng ngày) vs `full`.

Chạy full mode (n=5 slow, n=40 fast): `audit-index` 2596 ms, `function-duplicates` 1699 ms,
`block-duplicates` 2284 ms, `full-audit` 9775 ms — verdict PASS (chưa có baseline hiệu năng).
`vision-bar-ratio` (0.17 ms) và `config-io` (3.5 ms) spread 98%/44% → **INCONCLUSIVE**, đúng chính
sách "dao động >40% không kết luận".

**Không commit `benchmark_baseline.json`**, vì bằng chứng cho thấy chưa đủ tin cậy để gate:
`audit-index` trên cùng máy dao động 1799 → 2596 ms (±44%) giữa các lần chạy; một baseline chốt
sẽ tạo REGRESSION giả và chặn `validate.bat` theo nhiễu. Gate đã sẵn sàng — bật bằng
`benchmarks/bench.py --save-baseline` khi môi trường đo ổn định (máy chuyên đo, tắt tải nền).
Điều này tuân thủ "chỉ block khi bằng chứng đủ tin cậy" và "không đưa ra kết luận thiếu bằng chứng".

## 10. Behavior regressions phát hiện (Task 1) — KHÔNG có BLOCKER

Đối chiếu diff `4206fb2 → 63def14` với test đối chứng + đọc code:

| Hạng mục | Kết luận |
|---|---|
| `Vision.find_treasure_*` | 3 khác biệt trước/sau, đều mở rộng an toàn: (a) fallback `cc_request_templates` khi thiếu template chính — trước đây trả None luôn; (b) template to hơn ảnh → None thay vì crash OpenCV; (c) template 3 kênh tự chuyển xám. Ngưỡng 0.85, toạ độ tâm, đúng 1 lần grab — giữ nguyên. 7 test khoá (template có/không, fallback, không khớp, nhiều khớp, biên 0.85, toạ độ, số grab). |
| `utils.wait_until` (từ 3 bản `_wait`) | Giữ hợp đồng: gọi `cond()` lần cuối sau deadline (thêm cơ hội thấy điều kiện chậm); timeout 0/âm → gọi đúng 1 lần; exception và `BotStopped` propagate; dùng `time.time()` (không đổi sang monotonic — đúng ràng buộc). 5 test mock clock, không chờ thật. |
| `utils.feature_due` (từ 6 bản `due`) | Short-circuit `bool(cfg.get(...)) and time.time() >= next_run` — test patch `time.time` raise nếu bị gọi khi feature tắt; biên deadline (bằng/qua/chưa tới) và đổi state profile đều khoá. |
| `_adb_candidates`/`_resolve_adb_path` | 1 bản duy nhất trong `utils.runtime_paths`; `adb.py`/`startup.py` alias tên cũ — identity test (`adb._adb_candidates is startup._adb_candidates`); prefix lỗi `[ADB]`/`[STARTUP]` giữ riêng; thứ tự bundled→PATH→rời và nhánh `os.name` (Windows/Unix) giữ nguyên. |
| `cost_region_from_*` | Cùng công thức toạ độ, gom vào `_cost_check_region`; chữ ký/kiểu trả về khoá test. |
| **30 API bị xoá** | Quét tham chiếu toàn repo (source, tools, tests, benchmarks, launcher, docs, .github, runtime/*.py, chuỗi/dynamic dispatch): **28 tên không còn tham chiếu nào**; 2 tên (`_adb_candidates`, `_resolve_adb_path`) là re-export hợp lệ. `attack/threeside_coords.py` xoá hẳn module — 0 tham chiếu sót. |
| Các nhánh git hiện có | `main` cũ hơn, không chứa tham chiếu mới; rủi ro merge của module đã xoá đã được Phase 2 ghi chú công khai. |

## 11. Files changed (working tree, chưa commit)

Sửa: `tools/audit.py` (Task 2/3/4/6/7 + self-audit), `benchmarks/bench.py` (Task 8),
`validate.bat` (--mode quick), `AGENTS.md` (policy gate), `tests/test_architecture.py` (chặt hơn),
`tests/test_audit_tool.py` (16 → 42 test method, chỉ thêm không xoá), `reports/AUDIT_HARNESS.md`,
`reports/audit_baseline.json` (v2), `reports/audit_findings.json`, `reports/audit_index.json`,
`reports/BENCHMARK.md`, `reports/benchmark.json`.
Mới: `tests/test_phase2_verification.py`, `tests/test_benchmark.py`, `reports/BLOCK_DUPLICATES.md`,
`reports/block_duplicates.json`, `reports/STATE_OWNERSHIP.md`, `reports/VERIFICATION_PHASE_3.md`.
**Không file nào trong `source/` bị sửa.**

## 12. Rủi ro và blocker còn lại

- **Không có BLOCKER.**
- 286 nhóm `NEEDS_REVIEW` (chủ yếu GUI builder) mới là candidate — muốn giảm phải xem tay từng
  nhóm rồi mới quyết định gộp/giữ; đó là việc của đợt refactor sau, không phải Phase 3.
- Benchmark baseline chưa bật (lý do bằng chứng ở mục 9).
- 5 wrapper công khai của `tools/audit.py` (`structure_tokens`, `cyclomatic`, `count_statements`,
  `state_ownership`, `compare_baseline`) không được production path gọi nhưng là API mà test
  import — giữ chủ đích, không phải dead code.
- Self-audit harness (Task 9): `_TEXT_CACHE` toàn cục đã xoá (cache dòng giờ là biến cục bộ theo
  từng lần gọi — không trả dữ liệu cũ khi file đổi giữa hai lần audit trong cùng process); không
  còn cặp hàm trùng lặp nội bộ (`structure_tokens` delegate `analyze_function`); module-level
  container chỉ còn hằng số không đổi.

## 13. Trạng thái từng task

| Task | Trạng thái | Bằng chứng |
|---|---|---|
| 0 Pre-flight | Xong | validate.bat xanh trước khi sửa; số liệu gốc đã lưu |
| 1 Refactor verification | Xong | 17 test + quét 30 API xoá + diff review (mục 10) |
| 2 AST normalization | Xong | `_Scope`/`_resolve_name` V0,V1… per-scope; 27 test bắt buộc (a−b≠b−a, closure, nested, kwarg, global, consistency…) |
| 3 Quality gate | Xong | baseline v2 integrity/identity/metrics/occurrence; truncation chỉ ở display; exact/renamed được gate; INFO không block |
| 4 Block duplicate | Xong | 5 loại clone; ranh giới nhánh không nối; hash index + inverted index (không O(N²)); 428 nhóm đầy đủ JSON |
| 5 False positive | Xong | TRUE_CLONE chỉ tay; GUI_BOILERPLATE 133; DIFFERENT_RESPONSIBILITY 5 |
| 6 State ownership | Xong | owner/reader/confirmed/suspected; test 2 module ghi cùng state qua 8 mẫu mutation |
| 7 Dependency graph | Xong | init vs lazy vs TYPE_CHECKING/platform/optional; test phân loại đủ |
| 8 Benchmark | Xong | warmup, validation, verdicts, partial run; baseline chưa bật (có lý do) |
| 9 Ponytail harness | Xong | self-audit: hết cache cũ, hết trùng lặp nội bộ, wrapper chỉ dành cho test |
| 10 Verify & report | Xong | 121 test exit 0, audit exit 0, smoke exit 0, validate exit 0, `git diff --check` exit 0 |

---

*Phase 3 chỉ đọc `source/` và chỉ ghi `tools/`, `tests/`, `benchmarks/`, `reports/`, `AGENTS.md`.
Không chạy game/emulator, không tài khoản thật, không xoá dữ liệu người dùng, không commit/push.*
