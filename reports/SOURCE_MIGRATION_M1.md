# SOURCE MIGRATION — M1/3 (core + vision packages)

Base: `389395f4b7f0be949b789eb608c5465afdd64383`. Chỉ di chuyển cơ học, **không đổi nghiệp vụ**.
Ba commit, gate xanh sau từng bước. Kế hoạch gốc: `reports/REKTBOT_SOURCE_MIGRATION_PLAN.md`.

## 1. Task 0 — Dune resolver (commit `66a8d39`)

`tools/audit.py`:

```python
def layer_of(module):
    if module in LAYER_OF:            # exact `pkg.module` entry wins...
        return LAYER_OF[module]
    return LAYER_OF.get(module.split('.')[0])   # ...over the package entry
```

- Package có thể chứa module nhiều tier: `LAYERS` giữ **cả** key package (`'core'`) và key có dấu
  chấm (`'core.scheduler'`, `'core.recovery'`, `'vision.vision'`,
  `'vision.error_popup_watcher'`).
- Regression test mới trong `tests/test_architecture.py`:
  - `test_dotted_module_tier_beats_its_package_tier` (probe synthetic, chứng minh precedence),
  - `test_core_package_keeps_the_tiers_of_its_modules`,
  - `test_vision_package_keeps_the_tiers_of_its_modules`.
- Audit vẫn quét đầy đủ subpackage: `load_modules()` dùng `iter_py_files(SOURCE)` (rglob) và
  `test_every_source_module_parses` so số module với số file `.py` → 98 → **100** sau M1.
- Xoá entry shared-state đã chết `main.loot_full_confirmed_profiles` khỏi allow-list.
  Đã xác minh trước khi xoá: `rg loot_full_confirmed_profiles source/` → 0 kết quả (biến bị xoá ở
  Agent 2). Entry `main.profile_loot_status` cũng không còn trong source nhưng **giữ nguyên** vì
  ngoài phạm vi được giao.

## 2. Task 1 — `core/` (commit `85c34e0`)

`git mv` 7 file, giữ **nguyên tên file, class, hàm, public API**:

| Cũ | Mới | Tier |
|---|---|---:|
| `source/fixed_points.py` | `source/core/fixed_points.py` | 1 |
| `source/defaults.py` | `source/core/defaults.py` | 1 |
| `source/control.py` | `source/core/control.py` | 1 |
| `source/stats.py` | `source/core/stats.py` | 1 |
| `source/debug_dump.py` | `source/core/debug_dump.py` | 1 |
| `source/scheduler.py` | `source/core/scheduler.py` | **2** |
| `source/recovery.py` | `source/core/recovery.py` | **3** |

- `source/core/__init__.py`: chỉ docstring (không re-export, không shim).
- **Dune**: `LAYERS[1] += {'core'}`; `LAYERS[2] += {'core.scheduler'}`;
  `LAYERS[3] += {'core.recovery'}`; xoá tên cũ `scheduler`/`recovery` khỏi danh sách.
  Package `core` = tier 1 (bằng module nhẹ nhất) nên không nới contract: `core.scheduler` (2) và
  `core.recovery` (3) vẫn bị chặn khi bị tier thấp import — test khoá lại.
- **Import rewrites**: 71 file trong `source/`, `tests/`, `tools/`, `benchmarks/` (73 file đổi, gồm
  2 file sửa tay cho `import x, y, mod` dạng nhiều tên).
  Dạng: `import fixed_points as fp` → `from core import fixed_points as fp`;
  `from fixed_points import (...)` → `from core.fixed_points import (...)`; tương tự cho 6 module
  còn lại. Import trong hàm (`adb.check_stop`, `attack/lootmax`) cũng đổi, giữ nguyên vị trí lazy.
- **Shared state**: không có instance thứ hai — `core.control` chỉ được import một lần; kiểm chứng
  `core.control is (from core import control)` → `True`, `BotControl` class và instance duy nhất.
- **Audit mapping**: 2 entry `dune.state-ownership` đổi **identity** (không đổi metric):
  `control.BotControl.paused|stop_requested` → `core.control.BotControl.*`, file →
  `source/core/control.py`. `reports/audit_baseline.json` chỉ khác đúng 6 dòng
  (2 × `id`/`file`/`symbol`), `metrics` và `count` giữ nguyên.
- **Smoke/harness**: `tools/ci_smoke.MODULES` thêm `core.fixed_points`, `core.control`,
  `core.stats`, `core.scheduler`, `core.recovery`; `AGENTS.md` tier table cập nhật.

## 3. Task 2 — `vision/` (commit `b5d2853`)

`git mv` 7 file, giữ nguyên thuật toán (không tách `vision.py`):

| Cũ | Mới | Tier |
|---|---|---:|
| `source/vision.py` | `source/vision/vision.py` | **2** |
| `source/error_popup_watcher.py` | `source/vision/error_popup_watcher.py` | **2** |
| `source/autoit_ocr.py` | `source/vision/autoit_ocr.py` | 1 |
| `source/digit_ocr.py` | `source/vision/digit_ocr.py` | 1 |
| `source/ocr_regions.py` | `source/vision/ocr_regions.py` | 1 |
| `source/pixel_checks.py` | `source/vision/pixel_checks.py` | 1 |
| `source/storage_checks.py` | `source/vision/storage_checks.py` | 1 |

- **Dune**: `LAYERS[1] += {'vision'}` (package = module nhẹ nhất), `LAYERS[2] += {'vision.vision',
  'vision.error_popup_watcher'}`; bỏ `vision`/`error_popup_watcher` khỏi tier 2.
  Lý do chọn package = tier 1 thay vì "package 2 + 5 dotted tier-1": `resolve_import()` ghi **cả**
  base package và submodule cho `from vision import pixel_checks`; nếu package ở tier 2 thì
  `vision.storage_checks` (tier 1) → `vision` (2) bị báo upward. Package ở tier 1 + dotted tier-2
  cho 2 module nặng giữ đúng contract mà không phải đổi hình thức import. Test khoá cả 6 mức tier.
- **Import rewrites**: 22 file (package rewrite) + 13 file sửa `from vision import vision` bị
  rewrite hai lần (lỗi thứ tự 2 regex trong script, đã sửa và quét lại toàn bộ; `benchmarks/`
  nằm ngoài lần quét đầu nên phải sửa riêng).
  Dạng: `import vision as vision_mod` → `from vision import vision as vision_mod`;
  `from vision import Vision` → `from vision.vision import Vision`;
  `from autoit_ocr import AutoItOcr` → `from vision.autoit_ocr import AutoItOcr`; tương tự 5 module.
- **Runtime resource path (đã kiểm tra)**: `autoit_ocr.default_samples_dir()` dùng `__file__` để
  tìm `OcrSamples`; sau khi file sâu thêm 1 cấp, thêm candidate
  `here.parent.parent/'runtime'/'OcrSamples'`. Kiểm chứng thật:
  `default_samples_dir() → F:\...\runtime\OcrSamples` (122 models), không đổi so với trước.
  `app_root()`/`bundle_root()` vẫn là 2 candidate đầu (đường dẫn cài đặt không đổi).
- **Không đổi**: template loader (`vision.template_dir` ← `defaults.TEMPLATES_DIR`), `ImgXML`
  (không import), `pixel_checks`/`storage_checks` logic.
- **`actions.py` — quyết định: KHÔNG di chuyển.** Nó là shared screen actions (tier 2, 8 importee:
  `main`, `home_core`, `profiles.profile_manager`, `ranked`, `war`, `clangames`, `builder_base`,
  `vision`?). Di chuyển vào `vision/` hay `home/` đều sẽ đổi tier hoặc tạo phụ thuộc ngược
  (`home` tier 3 → `actions`). Giữ ở `source/actions.py` (tier 2) cho tới khi M2 quyết định
  `emulator/` xong.
- **Audit mapping**: 40 entry baseline đổi **identity theo đường dẫn** (long-function, complexity,
  large-file, near/renamed/block-duplicate, dead-code, lazy-import): `source/<m>.py` →
  `source/vision/<m>.py` trong `id`/`file`/`symbol`. `metrics`/`count` **không đổi**. Annotation
  clone hard-code trong `tools/audit.py` (`INTRA_FUNCTION_CLONE … source/autoit_ocr.py`) đổi theo.

## 4. Cây `source/` sau M1

```
source/
├─ core/        8 module 1,258 LOC  (fixed_points, defaults, control, stats, debug_dump, scheduler, recovery, __init__)
├─ vision/      8 module 3,390 LOC  (vision 1840, autoit_ocr 455, ocr_regions 597, error_popup_watcher 218,
│                                    storage_checks 130, digit_ocr 78, pixel_checks 73, __init__)
├─ attack/  builder_base.py (root)  … 25 module còn ở gốc + 6 package cũ
```
`source/**`: **100 module** (98 + 2 `__init__`), `source/` gốc còn **25 module** (trước M1: 39).

## 5. Kiểm chứng (sau mỗi commit)

| Gate | Trước (baseline `389395f`) | Sau M1 (`b5d2853`) |
|---|---|---|
| `python -m unittest discover -s tests -t .` | **266 OK** | **269 OK** (+3 test tier) |
| `python -m unittest tests.test_architecture -v` | 5 OK | **8 OK** (cycles=0, upward=0, dotted mapping) |
| `tools/audit.py` | exit 0, `no new or worsened` | exit 0, `cycles=0 upward=0`, không vi phạm mới |
| `validate.bat` | exit 0 | **exit 0**, `ALL CHECKS PASSED` |
| `validate_runtime.bat` | exit 0 `PASSED_WITH_WARNING` | **exit 0** `PASSED_WITH_WARNING` (teardown `0xC0000005` đã biết; 28/28 scenario, ADB stub) |
| `git diff --check` | 0 | **0** (`-c core.whitespace=cr-at-eol`, 0 dòng trailing space thật) |

Kiểm tra thêm bằng script:
- `import core.control` và `from core import control` → cùng object; `BotControl` một class/instance.
- `from vision import vision` → `source/vision/vision.py`; `import vision` (package) không còn trả
  module cũ; không còn dòng `import vision`/`import ocr_regions` trần nào trong repo.
- `utils.runtime_paths.resolve_writable_path('profiles')` → `runtime/profiles` (không đổi);
  template dir vẫn `templates_860x732`; OCR samples vẫn `runtime/OcrSamples`.
- Không có module nào import được `fixed_points`/`control`/… bằng tên cũ (đã xoá, không shim) —
  đúng yêu cầu "không tạo compatibility shim".

## 6. Audit identity: old → new (chỉ đường dẫn)

| Rule | Cũ | Mới | Metric |
|---|---|---|---|
| state-ownership ×2 | `control.BotControl.paused` / `.stop_requested`, file `source/control.py` | `core.control.BotControl.*`, file `source/core/control.py` | writers 2/2, readers 3/1 — **giữ nguyên** |
| long-function ×1 | `source/autoit_ocr.py AutoItOcr.read` | `source/vision/autoit_ocr.py AutoItOcr.read` | 159 dòng |
| complexity ×5 | `source/vision.py Vision.*`, `source/autoit_ocr.py AutoItOcr.read` | `source/vision/vision.py …`, `source/vision/autoit_ocr.py …` | CC 26–31 |
| large-file ×1 | `source/vision.py` | `source/vision/vision.py` | 1840 dòng |
| near/renamed/block-duplicate ×20 | `source/vision.py`, `source/ocr_regions.py`, `source/pixel_checks.py`, `source/error_popup_watcher.py`, `source/autoit_ocr.py` | cùng tên trong `source/vision/` | không đổi |
| dead-code ×4 | `source/ocr_regions.py|pixel_checks.py|storage_checks.py <fn>` | `source/vision/…` | confidence không đổi |
| lazy-import | `vision -> autoit_ocr`, `vision -> ocr_regions`, `vision -> storage_checks`, `autoit_ocr -> utils.runtime_paths` | cùng nội dung, file mới | không đổi |

Tổng: **2 + 40 entry** đổi identity, **0 entry bị xoá**, **0 metric/count bị giảm**.
`dune.lazy-import` (mức `info`) có thêm cặp mới do loader tách `from core import X` thành cả
`core` và `core.X` (`adb -> core` + `adb -> core.control`, `attack.lootmax -> core` + `…core.fixed_points`,
`core.debug_dump -> core`, `core.recovery -> core`). Đây là **cùng những dòng import cũ**, không
phải import mới; mức `info` không chặn build và đã đối chiếu ở bảng trên.

## 7. Remaining blockers / việc còn lại

1. **Lazy-import identity drift** (mức `info`) như mục 6 — nếu muốn sạch báo cáo: hoist
   `from core import control` trong `adb.check_stop`/`_bot_running` lên đầu file (control không
   import adb → không tạo vòng). Chưa làm trong M1 vì là thay đổi vị trí import ngoài phạm vi
   mechanical tối thiểu.
2. **`actions.py`** vẫn ở `source/` gốc (tier 2). Cần quyết định ở M2: `emulator/` (nếu coi là
   input chung) hay `home/` (nếu chỉ Home Village dùng). Hiện 8 importee nên di chuyển sẽ chạm
   nhiều nơi.
3. **Tên `vision.vision`** (module trùng tên package) hoạt động nhưng hơi khó đọc. M1 giữ tên theo
   yêu cầu; M2/M3 có thể đổi thành `vision/templates.py`/`vision/match.py` khi tách file lớn.
4. **`source/` gốc còn 25 module** (adb, startup, zoomnorm, ui2_zoom, actions, builder_base,
   home_core, walls, upgrades, clangames, …). Đó là phạm vi M2 (emulator/village/home) — không
   đụng ở M1.
5. `main.py` vẫn import `from vision.vision import Vision` (đúng tier 4→2); `crb/upgrade_debug.py`
   lazy-import `Vision` — giữ nguyên hành vi.

## 8. Handoff cho M2

- **Đã sẵn sàng**: resolver dotted-key hoạt động; thêm package mới chỉ cần
  `LAYERS[tier] |= {'pkg', 'pkg.heavy_module'}` + `test_layers_cover_every_top_level_package`
  (đã tự bắt package chưa map).
- **Bài học M1** (dùng lại cho M2):
  1. Import có thể nằm trên dòng nhiều tên (`import time, json, math, control`) — regex một-tên
     không bắt; rà bằng AST sau khi rewrite.
  2. `from pkg import mod` do loader ghi **cả** package base → nếu package ở tier cao hơn module
     thì bị báo upward; đặt package = tier nhỏ nhất + dotted key cho module nặng.
  3. `__file__`-relative paths phải kiểm tra sau mỗi lần đổi độ sâu (đã gặp ở `autoit_ocr`).
  4. Baseline: đổi identity theo đường dẫn thì sửa đúng `id`/`file`/`symbol`, giữ `metrics`/`count`,
     và in bảng old→new trong báo cáo.
  5. Chạy `validate.bat` **và** `validate_runtime.bat` mỗi bước; GUI thật bắt lỗi import mà unit
     test bỏ sót (đã xảy ra với `bench.py`).
- **M2 dự kiến**: `emulator/` (adb, startup, zoomnorm, ui2_zoom — 69 import rewrite, rủi ro cao:
  `adb` 35 importee + `adb.DEBUG_VISION`/`_CACHED_TARGET` trong shared-state allow-list phải đổi
  identity), rồi `village/` (13 module, 12 DETACHED — nhớ đổi `DETACHED_ENTRY_POINTS` trong
  `tools/audit.py`).

## 9. Commits

| SHA | Nội dung |
|---|---|
| `66a8d39` | `refactor: preserve dune tiers for package modules` |
| `85c34e0` | `refactor: migrate shared core modules into package` |
| `b5d2853` | `refactor: migrate vision and OCR modules into package` |

Push: `lvmai/custom-ui-fixes` (không branch/worktree/force).
