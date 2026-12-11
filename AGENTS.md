# AGENTS.md — cách làm việc trong repo này

Tài liệu cho agent/cộng tác viên. Đọc trước khi sửa `source/`.

## 1. Bối cảnh

Clash Rekt Bot: bot tự động Clash of Clans chạy trên emulator Android qua ADB, giao diện
PySide6. Điều khiển tuần tự, một tiến trình. Python 3.12.

- Nguồn: `source/` (≈99 module). Giao diện: `source/crb/`. Chiến thuật: `source/attack/`.
  Tính năng phụ: `source/smart/`.
- Cấu hình: `source/defaults.py` (giá trị mặc định) + `runtime/profiles/` (của người dùng,
  **không commit**, không xoá).
- Thử trên emulator chỉ trong phạm vi ủy quyền: xem mục 6b.

## 2. Dune — kiến trúc

Module chỉ được import cùng tầng hoặc tầng thấp hơn:

| Tầng | Nội dung |
|---|---|
| 0 | `utils` |
| 1 | `core` (`fixed_points`, `defaults`, `control`, `stats`, `debug_dump`), `vision` (glyph/OCR regions, pixel + storage checks), `cg_tree_gen` |
| 2 | `emulator` (`adb`, `zoomnorm`, `ui2_zoom`), `vision.vision`, `actions`, `vision.error_popup_watcher`, `core.scheduler` |
| 3 | `emulator.startup`, `home`, `village`, `builder_base`, `new_ui_intro`, `attack`, `smart`, `profiles`, `updates`, `gen_tree`, `core.recovery` |
| 4 | `main`, `ui`, `crb` |

Quy tắc:

- **Không tạo vòng import ở cấp module.** Cần phá vòng thì import *trong hàm* (late binding);
  harness theo dõi các import này riêng (`dune.lazy-import`, mức `info`).
- **Không import ngược tầng.** `vision` không được import `farming`; `actions` không được
  import `upgrades`.
- **BotControl ownership (Phase 4):** module ngoài điều khiển phiên chạy qua API của
  `control.BotControl` (`reset_session` / `end_session` / `request_stop` / `set_hold` /
  `clear_hold` / `attach_worker`), không gán trực tiếp `running` / `hold_until` / `worker`.
  `adb` tự quản cache serial qua `adb.set_cached_target()`.
- **Stop latch (Phase 4.1):** `stop_requested` là chốt chặn — được set bởi `request_stop()`,
  sống sót qua mọi `reset_session()` (run(), main.main(), recovery re-entry), và chỉ được
  xóa đúng một nơi: `finally` của `BotWorker.run()`. Không thêm nơi xóa khác.
- **bot.config ownership (Phase 4.1):** ba writer RMW toàn file (crb.store / startup /
  updates.client) đều phải giữ `BOT_CONFIG_LOCK` (từ `utils.runtime_paths`) quanh
  đọc-sửa-ghi; không đọc file trực tiếp ngoài khoá.
- Trạng thái dùng chung phải có **một chủ sở hữu** rõ ràng. Không ghi vào biến toàn cục của
  module khác (trừ trường hợp đã có trong baseline). Audit theo dõi state ownership.
- Vấn đề kiến trúc **đã có** được ghi trong `reports/audit_baseline.json`. Không thêm vi phạm
  mới; sửa dần khi chạm vào module đó.

## 3. Ponytail — thay đổi nhỏ nhất đủ dùng

- Giải pháp nhỏ nhất giải quyết **toàn bộ** vấn đề, kể cả chỗ gọi hàm bị ảnh hưởng.
- Ưu tiên: bỏ code > dùng lại code sẵn có > thư viện chuẩn > dependency đã cài > thêm mới.
- Không thêm abstraction, option, wrapper hay "để sau" khi chưa ai cần.
- Bug fix: grep **mọi** chỗ gọi hàm trước khi sửa, sửa một lần ở chỗ gốc.
- Với logic không tầm thường: ghi rõ cách xác minh trên ứng dụng thật và phần chưa chạy.
- Không thêm dependency runtime. Dev tool chỉ nằm trong `requirements-dev.txt`.

## 4. Kiểm tra

- `validate.bat`: audit Dune với baseline hiện có, kiểm tra syntax Python và import entrypoints sản phẩm. Exit 0 chỉ nói về gate tĩnh.
- CI installer vẫn dùng `tools/ci_smoke.py` để xác nhận import và mở form off-screen trong app đã cài; không dùng nó làm bằng chứng test emulator.
- Kiểm thử ứng dụng production trên MEmu thật: xem mục 6b. Không thay hàm sản phẩm bằng mock/stub và không dùng một fixture làm bằng chứng PASS cho emulator.

## 5. Audit và báo cáo

- `reports/PROJECT_STATUS.md` là báo cáo tổng hợp duy nhất. Cập nhật file này sau mỗi phase; không tạo Markdown riêng theo phase.
- `reports/audit_baseline.json` là baseline Dune v2; giữ riêng, không gộp vào Markdown. Chỉ thay baseline khi được phê duyệt rõ, không chạy `--update-baseline` để che vi phạm.
- Migration package: only remap baseline paths and symbol identities after explicit approval; keep schema, counts, severity and metrics unchanged.
- `tools/audit.py` đọc baseline tại đường dẫn trên và ghi chi tiết vào `generated/audit/` mặc định. Dùng `--reports <thư mục>` để đổi chỗ xuất; `validate.bat` dùng thư mục tạm. File Markdown/JSON ở đầu ra này không phải tài liệu nguồn.
- `benchmarks/bench.py` và `tools/bench_config.py` ghi mặc định vào `generated/benchmarks/`; nghiên cứu Win32 ghi vào `generated/win32/`. `--out` vẫn dùng được với công cụ hỗ trợ, ngoài thư mục báo cáo nguồn. Kết quả và ảnh ADB chỉ lưu tạm.
- Giữ dữ liệu thô ở máy khi cần. Không commit log, ảnh debug, Markdown sinh tự động hoặc JSON generated.

Quy tắc cổng chất lượng:

- Thiếu baseline, JSON hỏng, hoặc sai schema/version → **FAIL** (mã lỗi 2); không tự tạo baseline.
- `error`/`warn` (`import-cycle`, `upward-dependency`, `exact-duplicate`, `renamed-duplicate`,
  `near-duplicate`, `long-function`, `complexity`, `large-file`, `dead-code`, `state-ownership`):
  mọi mục `NEW` hoặc tăng `complexity` / tăng số lần xuất hiện / tăng >5 dòng đều **BLOCK** (mã lỗi 1).
- `info` (`lazy-import`, `block-duplicate`): chỉ báo cáo, không block build.
- Khởi tạo/nâng cấp baseline chỉ thực hiện tường minh qua `--bootstrap-baseline` hoặc `--migrate-baseline`.

Khi sửa xong nợ kỹ thuật hoặc chấp nhận nợ một cách tường minh:

```bat
.venv\Scripts\python.exe tools\audit.py --update-baseline
```

Chỉ chạy `--update-baseline` khi các vi phạm mới là **đã chấp nhận**. Nếu không, audit trả mã
lỗi 1 và `validate.bat` dừng.

## 6. Benchmark

`benchmarks/bench.py` đo xử lý dữ liệu/ảnh offline (có warmup, raw samples, median, p95 nearest-rank,
min/max, spread, OpenCV thread count, git revision). Chạy `--only` ghi ra `benchmark_partial.json`,
không ghi đè báo cáo full. Dao động >40% trả về `INCONCLUSIVE` thay vì kết luận đạt/chậm.
**Không tuyên bố nhanh hơn khi chưa đo lại trên cùng máy.**

Verdict rule (Phase 4.1): không có baseline tương thích → `NO_BASELINE`, không bao giờ PASS
trơn. Có baseline và đạt tiêu chí → `PASS`; regression đủ bằng chứng → `REGRESSION`;
dữ liệu nhiễu → `INCONCLUSIVE`. Chỉ `--save-baseline` mới ghi baseline (chạy full, không `--only`).

## 6b. Kiểm thử ứng dụng thật

1. `validate_runtime.bat [--port 21523] [--samples 6]` chỉ gửi lệnh ADB đọc: liệt kê thiết bị, đọc size/density và chụp PNG qua `exec-out`; không kết nối lại, không tap, không ghi vào emulator. Kiểm tra 860×732 / 160 DPI, Vision/OCR từ HUD làng chính, Debug Log và ảnh RAW/Overlay bằng code sản phẩm. Báo cáo JSON và ảnh nhạy cảm nằm trong thư mục tạm cục bộ.
2. Kiểm tra riêng cửa sổ ứng dụng production: mở bằng `runtime/run_bot.py` và xác minh Close cùng exit code. Start/Pause/Resume/Stop chỉ chạy khi có thể ngăn bot tự tìm trận hoặc đổi tài khoản, hoặc đã có ủy quyền riêng cho phần có tác động lên game. Không dùng mock/stub thay cho kết quả này.

Exit của ADB: **0** = những phép kiểm tra ADB nêu trên đã đạt, **1** = FAIL, **3** = NOT_RUN. Không gộp kết quả ADB thành PASS cho vòng đời app. Ghi NOT_RUN cùng lý do nếu thiếu thiết bị, HUD hoặc điều kiện an toàn. Lỗi teardown native (ví dụ `0xC0000005`) phải ghi mã thật; không coi là thoát sạch.

## 7. Không được làm

- Sửa `source/` chỉ để làm audit vui lòng; audit phản ánh code, không ngược lại.
- Tự động hợp nhất code trùng lặp: chỉ báo ứng viên.
- Xoá `runtime/profiles/`, `runtime/logs/`, `.crb/`.
- Force push, merge tự động, sửa lịch sử Git. Commit/push **có điều kiện** được phép theo
  ủy quyền của người dùng trong từng phase: chỉ khi mọi Quality Gate đạt, chỉ stage file
  thuộc phạm vi phase, không stage thay đổi của người dùng/agent khác đang dang dở.
- Đổi Python khỏi 3.12 hoặc thay PySide6.
