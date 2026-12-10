# AGENTS.md — cách làm việc trong repo này

Tài liệu cho agent/cộng tác viên. Đọc trước khi sửa `source/`.

## 1. Bối cảnh

Clash Rekt Bot: bot tự động Clash of Clans chạy trên emulator Android qua ADB, giao diện
PySide6. Điều khiển tuần tự, một tiến trình. Python 3.12.

- Nguồn: `source/` (≈99 module). Giao diện: `source/crb/`. Chiến thuật: `source/attack/`.
  Tính năng phụ: `source/smart/`.
- Cấu hình: `source/defaults.py` (giá trị mặc định) + `runtime/profiles/` (của người dùng,
  **không commit**, không xoá).
- Không chạy game/emulator và không kết nối tài khoản thật khi kiểm thử **thuần unit**.
  Kiểm thử runtime được ủy quyền: xem mục 6b.

## 2. Dune — kiến trúc

Module chỉ được import cùng tầng hoặc tầng thấp hơn:

| Tầng | Nội dung |
|---|---|
| 0 | `utils` |
| 1 | `core` (`fixed_points`, `defaults`, `control`, `stats`, `debug_dump`), `vision` (glyph/OCR regions, pixel + storage checks), `cg_tree_gen` |
| 2 | `emulator` (`adb`, `zoomnorm`, `ui2_zoom`), `vision.vision`, `actions`, `vision.error_popup_watcher`, `core.scheduler` |
| 3 | `emulator.startup`, `home_core`, `walls`, `upgrades`, `builder_base`, `capital`, `clangames`, `collect`, `donate`, `helperhut`, `obstacles`, `ranked`, `rewards`, `supertroop`, `war`, `battle_end`, `new_ui_intro`, `attack`, `smart`, `profiles`, `updates`, `gen_tree`, `core.recovery` |
| 4 | `main`, `ui`, `crb`, `test_switch_cases` |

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
  xóa đúng một nơi: `finally` của `BotWorker.run()`. Không thêm chỗ nào xóa nó; regression
  test khóa ở `tests/test_control.py`.
- **bot.config ownership (Phase 4.1):** ba writer RMW toàn file (crb.store / startup /
  updates.client) đều phải giữ `BOT_CONFIG_LOCK` (từ `utils.runtime_paths`) quanh
  đọc-sửa-ghi; không đọc file trực tiếp ngoài khoá.
- Trạng thái dùng chung phải có **một chủ sở hữu** rõ ràng. Không ghi vào biến toàn cục của
  module khác (trừ trường hợp đã có, xem baseline). `tests/test_architecture.py` khóa đúng 9
  trạng thái shared được chấp nhận — trạng thái hoặc writer mới làm test FAIL.
- Vấn đề kiến trúc **đã có** được ghi trong `reports/audit_baseline.json`. Không thêm vi phạm
  mới; sửa dần khi chạm vào module đó.

## 3. Ponytail — thay đổi nhỏ nhất đủ dùng

- Giải pháp nhỏ nhất giải quyết **toàn bộ** vấn đề, kể cả chỗ gọi hàm bị ảnh hưởng.
- Ưu tiên: bỏ code > dùng lại code sẵn có > thư viện chuẩn > dependency đã cài > thêm mới.
- Không thêm abstraction, option, wrapper hay "để sau" khi chưa ai cần.
- Bug fix: grep **mọi** chỗ gọi hàm trước khi sửa, sửa một lần ở chỗ gốc.
- Logic mới không tầm thường phải kèm một test nhỏ trong `tests/`.
- Không thêm dependency runtime. Dev tool chỉ nằm trong `requirements-dev.txt`.

## 4. Kiểm thử

```bat
validate.bat
```

Lần lượt: `tools/audit.py` → `python -m unittest discover -s tests -t .` →
`benchmarks/bench.py` → `tools/ci_smoke.py`.

Chạy riêng:

```bat
.venv\Scripts\python.exe tools\audit.py
.venv\Scripts\python.exe -m unittest tests.test_core_logic -v
.venv\Scripts\python.exe benchmarks\bench.py --mode full
```

Quy ước test:

- `unittest` (stdlib). Không bắt buộc pytest; `pytest` chỉ là tiện ích trong
  `requirements-dev.txt`.
- Không gọi ADB, không mở emulator, không đọc `runtime/profiles/` thật. Dùng
  `tempfile.TemporaryDirectory` và `unittest.mock.patch` cho mọi I/O bên ngoài.
- Test khoá **hành vi hiện tại**, kể cả khi hành vi đó chưa lý tưởng. Muốn đổi hành vi thì
  sửa test cùng lúc và ghi lý do.

## 5. Audit

`tools/audit.py` chỉ đọc. Kết quả:

- `reports/AUDIT_HARNESS.md` — báo cáo tổng quan tiếng Việt.
- `reports/BLOCK_DUPLICATES.md` + `reports/block_duplicates.json` — trùng lặp khối lệnh.
- `reports/STATE_OWNERSHIP.md` — quyền sở hữu trạng thái dùng chung và config/JSON.
- `reports/audit_index.json` — chỉ mục class/hàm/method/import kèm file và dòng.
- `reports/audit_findings.json` — dữ liệu máy đọc đầy đủ (không cắt xén).
- `reports/audit_baseline.json` — baseline Dune v2 (theo dõi identity + metric + số lần xuất hiện).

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

## 6b. Runtime testing (được ủy quyền, có kiểm soát)

`validate_runtime.bat` chạy hai tầng, phân biệt rõ trong output và JSON:

1. **GUI thật + Worker thật + ADB stub** (`tools/live_runtime_test.py`): emulator ảo thay
   `adb._run_subprocess`, cấu hình sống ở thư mục tạm qua `APP_LAUNCH_DIR` — không chạm
   emulator/game/profile thật. Kết quả được phán xét bằng dữ liệu JSON
   (`tools/check_runtime_report.py`), không đọc log tay.
2. **ADB thật chỉ đọc** (`tools/live_adb_check.py`): `devices`, `wm size/density`,
   `screencap`, phân tích Vision/OCR trên khung chụp. Không tap, không đổi settings,
   không restart server. Không có thiết bị → `NOT_RUN`, không phải FAIL.

Quy tắc:

- Không ghi PASS cho test chưa thực hiện; hạng mục không chạy phải ghi `NOT_RUN` + lý do.
- Exit code `0xC0000005` khi teardown được báo riêng (WARNING), không tính là PASS im lặng:
  báo cáo ghi xong không chứng minh process thoát sạch.
- Vòng farm thật trên tài khoản thật cần ủy quyền riêng; mặc định **không** chạy.
- Soak dài (10 phút) chỉ chạy khi được yêu cầu; mặc định validate runtime dùng chu kỳ ngắn.

## 7. Không được làm

- Sửa `source/` chỉ để làm audit vui lòng; audit phản ánh code, không ngược lại.
- Tự động hợp nhất code trùng lặp: chỉ báo ứng viên.
- Xoá `runtime/profiles/`, `runtime/logs/`, `.crb/`.
- Force push, merge tự động, sửa lịch sử Git. Commit/push **có điều kiện** được phép theo
  ủy quyền của người dùng trong từng phase: chỉ khi mọi Quality Gate đạt, chỉ stage file
  thuộc phạm vi phase, không stage thay đổi của người dùng/agent khác đang dang dở.
- Đổi Python khỏi 3.12 hoặc thay PySide6.
