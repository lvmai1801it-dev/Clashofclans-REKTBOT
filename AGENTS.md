# AGENTS.md — cách làm việc trong repo này

Tài liệu cho agent/cộng tác viên. Đọc trước khi sửa `source/`.

## 1. Bối cảnh

Clash Rekt Bot: bot tự động Clash of Clans chạy trên emulator Android qua ADB, giao diện
PySide6. Điều khiển tuần tự, một tiến trình. Python 3.12.

- Nguồn: `source/` (≈99 module). Giao diện: `source/crb/`. Chiến thuật: `source/attack/`.
  Tính năng phụ: `source/smart/`.
- Cấu hình: `source/defaults.py` (giá trị mặc định) + `runtime/profiles/` (của người dùng,
  **không commit**, không xoá).
- Không chạy game/emulator và không kết nối tài khoản thật khi kiểm thử.

## 2. Dune — kiến trúc

Module chỉ được import cùng tầng hoặc tầng thấp hơn:

| Tầng | Nội dung |
|---|---|
| 0 | `utils` |
| 1 | `defaults`, `fixed_points`, `control`, `debug_dump`, `autoit_ocr`, `digit_ocr`, `ocr_regions`, `pixel_checks`, `storage_checks`, `stats` |
| 2 | `adb`, `vision`, `actions`, `zoomnorm`, `ui2_zoom`, `scheduler`, `error_popup_watcher` |
| 3 | `farming`, `walls`, `upgrades`, `builder_base`, `capital`, `clangames`, `collect`, `donate`, `helperhut`, `obstacles`, `ranked`, `rewards`, `supertroop`, `war`, `battle_end`, `recovery`, `new_ui_intro`, `startup`, `attack`, `smart`, `profiles`, `updates`, `gen_tree` |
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

## 7. Không được làm

- Sửa `source/` chỉ để làm audit vui lòng; audit phản ánh code, không ngược lại.
- Tự động hợp nhất code trùng lặp: chỉ báo ứng viên.
- Xoá `runtime/profiles/`, `runtime/logs/`, `.crb/`.
- Push/merge tự động.
- Đổi Python khỏi 3.12 hoặc thay PySide6.
