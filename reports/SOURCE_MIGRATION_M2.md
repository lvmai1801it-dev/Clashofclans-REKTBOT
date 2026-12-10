# SOURCE MIGRATION — M2/3 (emulator package)

Base: `d88d83253f2cac355d6b62569186ef1fbc100854` (M1). Di chuyển cơ học nhóm Emulator,
**không đổi nghiệp vụ/thuật toán/public API**. Một commit, gate xanh.
Kế hoạch: `reports/REKTBOT_SOURCE_MIGRATION_PLAN.md` (Bước 3).

## 1. Task 1 — Files moved (`git mv`, giữ nguyên tên file/class/hàm)

| Cũ | Mới | Tier |
|---|---|---:|
| `source/adb.py` | `source/emulator/adb.py` | 2 |
| `source/startup.py` | `source/emulator/startup.py` | 3 |
| `source/zoomnorm.py` | `source/emulator/zoomnorm.py` | 2 |
| `source/ui2_zoom.py` | `source/emulator/ui2_zoom.py` | 2 |

- `source/emulator/__init__.py`: chỉ docstring — không re-export, không compatibility shim.
- `actions.py` **giữ nguyên** tại `source/` (tier 2) theo đúng kế hoạch M1 mục 5.
- `zoomnorm` và `ui2_zoom` không gộp.

## 2. Task 2 — Dune

```python
LAYERS[2] += {'emulator', 'emulator.adb', 'emulator.zoomnorm', 'emulator.ui2_zoom'}
LAYERS[3] += {'emulator.startup'}          # bỏ 'adb'/'zoomnorm'/'ui2_zoom'/'startup' cũ
```

- Package `emulator` = tier 2 (module nhẹ nhất); `emulator.startup` giữ tier 3 qua **dotted key**
  (resolver precedence từ M1: key có dấu chấm thắng key package) — **không nới contract**.
- Test mới: `tests/test_architecture.py::test_emulator_package_keeps_the_tiers_of_its_modules`
  (5 assertion tier). Toàn bộ 9 architecture test OK: `cycles=0`, `upward=0`.
- Không chạy `--update-baseline`.

## 3. Task 3 — Import migration

**99 câu import** (AST scan trước: adb 65, startup 16, ui2_zoom 11, zoomnorm 7) trong
`source/` + `tests/` + `tools/` + `benchmarks/` — **54 file** ở pass 1, **+9 file** pass 2
(dòng có trailing comment mà regex `$`-anchored bỏ sót — đúng bài học M1 #1).

| Dạng cũ | Dạng mới |
|---|---|
| `import adb` / `import adb as M` | `from emulator import adb` / `… as M` |
| `from adb import tap, swipe` | `from emulator.adb import tap, swipe` |
| `import startup` / `from startup import X` | `from emulator import startup` / `from emulator.startup import X` |
| `import zoomnorm` / `from zoomnorm import …` | `from emulator import zoomnorm` / `from emulator.zoomnorm import …` |
| `import ui2_zoom` / `from ui2_zoom import …` | `from emulator import ui2_zoom` / `from emulator.ui2_zoom import …` |

- Chọn kiểu `from emulator import adb` (bind tên `adb`) → **mọi call site `adb.*` không đổi**.
- Lazy imports giữ nguyên vị trí (`emulator.adb` bên trong hàm của `attack.attacklogic`,
  `emulator.startup` trong `emulator.adb._reconnect`…).
- **AST verify sau rewrite: CLEAN** — 0 import cũ còn lại trong `source/`+`tests/`+`tools/`
  +`benchmarks/` (không đếm tài liệu lịch sử `.crb/`); mọi file parse OK.
- Không double-rewrite (pass 2 chỉ chạy trên 9 file đã biết sót, không quét lại toàn repo).
- Dynamic import `main.py:433 __import__(name)` là danh sách chore (`collect`…) — không thuộc
  4 module này, giữ nguyên. Không có `import_module('adb')`/`__import__('adb')` nào trong repo.
- String patch target: `tests/test_worker_lifecycle.py` `patch('startup.…')` →
  `patch('emulator.startup.…')`.

## 4. Task 4 — ADB shared state (đã xác minh bằng script chạy thật)

| Kiểm chứng | Kết quả |
|---|---|
| `emulator.adb is (from emulator import adb)` | **True** — một module object |
| `emulator.ui2_zoom.adb is emulator.adb` | **True** — không bản sao |
| `startup` không giữ bản copy adb riêng | True |
| `set_cached_target('emulator-5554')` nhìn thấy qua import kiểu thứ hai và qua `ui2_zoom.adb` | `'emulator-5554'` |
| `DEBUG_VISION`/`_CACHED_TARGET` dùng chung | True |
| Stop callback `check_stop` đọc `core.control.BotControl` | True |
| ADB executable resolve được | True |

Screenshot backend (`_capture` → `exec-out screencap -p`) không đổi; không tối ưu ADB.

## 5. Task 5 — Runtime paths (không đổi)

| Path | Giá trị sau migration |
|---|---|
| `resolve_writable_path('profiles')` | `<repo>\runtime\profiles` |
| `resolve_writable_path('logs')` | `<repo>\runtime\logs` |
| `startup.BOT_CONFIG_PATH` | `<repo>\runtime\bot.config` |
| ADB binary | `runtime\Tools\platform-tools\adb.exe` (exists: True) |
| Native contract | `adb.GAME_SIZE=(860, 732)`, `adb.GAME_DPI=160` |

- Bốn module di chuyển **không có `__file__`-relative path** riêng (kiểm tra: chỉ `ui2_zoom`
  đọc `__file__` của pip module `uiautomator2` bên ngoài — không phải path của bot).
- `resolve_resource_path('templates_860x732')` / `runtime/OcrSamples` trả False khi chạy dev-tree
  là **hành vi có sẵn của hàm** (không liên quan 4 module — chúng không load template); chứng thực
  runtime: validate_runtime nạp đúng 261 templates + 122 OCR models từ `runtime\`.
- Launch scripts/GUI entry point không tham chiếu đường dẫn 4 module (grep toàn repo).

## 6. Task 6 — Audit identity & harness

- `tools/audit.py`: `LAYERS` như mục 2; `DEAD_CODE_EXEMPT_FILES` so theo basename nên
  `startup.py` vẫn khớp `source/emulator/startup.py` (không đổi).
- `tools/ci_smoke.py`: `MODULES` → `emulator.adb`, `emulator.startup`, `emulator.zoomnorm`,
  `emulator.ui2_zoom`.
- `tests/test_architecture.py`: shared-state allow-list `adb.DEBUG_VISION` →
  `emulator.adb.DEBUG_VISION`, `adb._CACHED_TARGET` → `emulator.adb._CACHED_TARGET`.
- `AGENTS.md`: bảng tier cập nhật (mục 2/3).
- **Baseline identity remap**: 20 giá trị string trong `reports/audit_baseline.json`
  (`id`/`file`/`symbol` của complexity ×2, near-duplicate ×3, block-duplicate ×1 nhóm,
  state-ownership ×2, lazy-import ×N) đổi `source/<m>.py` → `source/emulator/<m>.py` và
  `adb.DEBUG_VISION|_CACHED_TARGET` → `emulator.adb.…`. **Metrics/count giữ nguyên; 0 entry bị
  xoá; không chạy `--update-baseline`** (đúng M1 precedent). Sau remap: audit
  `no new or worsened blocking violations vs baseline`.

## 7. Task 7 — Validation (exit codes)

| Cổng | Kết quả | Exit |
|---|---|---|
| `python -m unittest tests.test_architecture -v` | **9 OK** (8 cũ + 1 test tier emulator) | 0 |
| Test đích: test_adb_cache + test_control + test_home_core (16) + test_resolution_contract + test_config_concurrency + test_worker_lifecycle + test_phase2_verification | **68 OK** + 16 OK | 0 |
| `validate.bat` | **ALL CHECKS PASSED — 270 tests OK** (M1: 269, +1 test tier) | 0 |
| `validate_runtime.bat` | **PASSED_WITH_WARNING** — checker OK (28 scenario rows, 20/20 cycles, startup+lifecycle proven, no leaks, no lost stops, no tracebacks); real-ADB read-only chạy trên thiết bị live (`reports/runtime_adb_metrics.json`); teardown `0xC0000005` sau `app.quit()` báo riêng, không thêm vào allow-list mã mới | 0 |
| `git diff --check` | sạch với `core.whitespace=cr-at-eol` (chuẩn repo theo plan — các file CRLF committed sẵn) | 0 |

Không tap/swipe trên emulator thật; không thao tác tài khoản game; ADB thật chỉ đọc
(`devices`/`wm size`/`screencap`).

## 8. Task 8 — Preserve (đã tôn trọng)

Không di chuyển/rewrite: `home_core.py`, `builder_base.py`, `actions.py`, `battle_end.py`,
village features, `attack/`, `profiles/`, `smart/`, GUI architecture — chỉ sửa import của chúng.
Không đổi ONNX/OCR/ImgXML/template loader; không thêm dependency; không khôi phục feature phụ.

## 9. Remaining risks / handoff cho M3

1. **`source/` gốc còn 21 module** (actions, builder_base, home_core, walls, upgrades,
   clangames, donate, helperhut, obstacles, rewards, supertroop, ranked, war, battle_end,
   new_ui_intro, main, test_switch_cases, gen_tree, cg_tree_gen, …) — là phạm vi M3
   (`village/`, `home/`).
2. **`main.py:433` dynamic `__import__(name)`** sẽ cần `village.` prefix ở M3 (Bước 4 kế hoạch).
3. **`DETACHED_ENTRY_POINTS`** trong `tools/audit.py` sẽ phải đổi đường dẫn khi di chuyển
   village modules (12 module DETACHED) — nhớ cùng commit.
4. Lazy-import identity drift (mức `info`) tiếp tục tăng nhẹ do `from emulator import adb` được
   loader ghi thành cả package + submodule — cùng bản chất M1, không chặn build.
5. Native teardown `0xC0000005` sau `app.quit()` chưa có clean exit (đã biết từ Agent 1) —
   nằm ở `source/crb/app.py`, ngoài phạm vi migration.

## 10. Commits

| SHA | Nội dung |
|---|---|
| *(SHA in ở phần tổng kết)* | `refactor: migrate emulator modules while preserving runtime behavior` |

Push: `lvmai/custom-ui-fixes` (không branch/worktree/merge/force).
