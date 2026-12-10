# REKTBOT SOURCE MIGRATION PLAN (structure only)

Kèm theo: `reports/MYBOT_SOURCE_STRUCTURE.md` (phân tích & đề xuất).
**Phase này không sửa source.** Đây là kế hoạch để thực hiện sau, theo bước mechanical.

## 1. Nguyên tắc

1. **Mỗi bước = một package**, không trộn di chuyển file với thay đổi thuật toán/nghiệp vụ.
2. Sau **mỗi** bước: `git mv` + sửa import + `validate.bat` phải xanh, `tests.test_architecture`
   phải xanh, `git diff --check` sạch. Không gộp 2 bước vào 1 commit.
3. Không đổi tên class/hàm/public API trong migration; chỉ đổi đường dẫn module.
4. Không xoá module trong migration (module DETACHED/DORMANT giữ nguyên; DELETE_CANDIDATE để
   quyết định riêng, có test).
5. `tools/audit.py` `LAYERS` và `tools/ci_smoke.py` `MODULES` được cập nhật **trong cùng commit**
   với bước move tương ứng — đây là gate, không phải baseline; tuyệt đối không
   `--update-baseline` để né vi phạm.
6. Giữ Python 3.12, PySide6, không thêm dependency.

Kích thước công việc đã đo: **203 câu import** trong `source/`, **89 câu** trong
`tests/`+`tools/`+`benchmarks/`, **1 dynamic import** (`main.py:433`), 3 danh sách trong harness
(`LAYERS`, `ci_smoke.MODULES`, `test_architecture.known_shared_states`).

## 2. Thứ tự thực hiện (8 bước)

Mỗi bước chọn theo tiêu chí: **ít importee → nhiều importee**, để lỗi import lộ sớm ở phạm vi nhỏ.

### Bước 1 — `core/` (5 module, 84 import rewrite)

| Việc | Chi tiết |
|---|---|
| Move | `fixed_points.py`, `defaults.py`, `control.py`, `stats.py`, `debug_dump.py` → `source/core/` |
| Giữ tên module? | **Không đổi tên file** ở bước này (`core/fixed_points.py`), chỉ đổi package → import thành `from core import fixed_points as fp`, `from core.control import BotControl` |
| Import phải sửa | 84 câu trong `source/` + tests (`tests/test_control.py`, `test_core_logic.py`, `test_resolution_contract.py`…), `tools/*` |
| Harness | `LAYERS[1] += {'core'}`; `ci_smoke.MODULES` thay 5 tên; `DEAD_CODE_EXEMPT_FILES` so theo basename nên vẫn khớp; `test_architecture.known_shared_states` đổi `adb.*`/`control.*`/`main.*` prefix nếu đổi package của chúng (chưa đổi ở bước này → **chỉ `control`**) |
| Rủi ro | **Trung bình**: `control` là state dùng chung, `fixed_points` có 39 importee; sai sót ở đây là lỗi import hàng loạt nhưng lộ ngay (`ImportError`), không lỗi ngầm |
| Kiểm chứng | `validate.bat` + `python -m unittest tests.test_architecture` |

### Bước 2 — `vision/` (5 module, 16 import rewrite)

| Việc | Chi tiết |
|---|---|
| Move | `vision.py`, `ocr_regions.py`, `autoit_ocr.py`, `digit_ocr.py`, `pixel_checks.py`, `storage_checks.py` → `source/vision/` |
| Đổi tên | **Không** ở bước này. `vision.py` vẫn là `vision/vision.py` (giữ `import vision` chỉ đổi thành `from vision import vision`) — tách file (`templates/match/state/bar`) là bước riêng sau, khi có test bao phủ |
| Import phải sửa | 16 câu (`vision` chỉ có 4 importee trực tiếp; `ocr_regions` 2; `autoit_ocr` 1) + `crb/template_tool.py`, `actions.py`, `adb` (không import vision) |
| Harness | `LAYERS[1] += {'vision'}`? **Không**: `vision` phải ở tier 2 (như hiện tại) còn `ocr_regions`/`pixel_checks`/`autoit_ocr`/`digit_ocr` đang ở tier 1. `LAYER_OF` chỉ đọc phần đầu tên module (`layer_of()` gọi `module.split('.')[0]`), nên đặt chúng dưới `vision/` sẽ khiến cả 4 module bị coi là tier 2 — gate **không fail**, nhưng contract bị nới (các module hằng số được phép import tier 2). Hai cách: (a) mở rộng `layer_of()` để key có dấu chấm thắng key package (≈5 dòng), hoặc (b) đặt `ocr_regions`/`pixel_checks`/`autoit_ocr`/`digit_ocr` vào **`core/`** (tier 1) và chỉ giữ `vision.py` ở `vision/`. **Khuyến nghị (a)** — đúng bản chất, không phải di chuyển thêm |
| Rủi ro | Trung bình: `vision` là module lớn nhất; đổi package nhưng **không** đổi tên hàm → 76 hàm giữ nguyên |
| Kiểm chứng | `validate.bat`; `tests/test_vision_bars.py`; `benchmarks/bench.py` (`import vision as vision_mod`) |

### Bước 3 — `emulator/` (4 module, 69 import rewrite)

| Việc | Chi tiết |
|---|---|
| Move | `adb.py`, `startup.py`, `zoomnorm.py`, `ui2_zoom.py` → `source/emulator/` |
| Giữ tên | `emulator/adb.py`, `emulator/startup.py`, `emulator/zoomnorm.py`, `emulator/ui2_zoom.py` |
| Import phải sửa | 69 câu — `adb` có **35 importee**, trong đó nhiều `import adb` trần; đổi thành `from emulator import adb` (hoặc `import emulator.adb as adb` — chọn một kiểu và áp dụng nhất quán) |
| Bẫy | `adb._get_cached_target`/`set_cached_target` dùng trong tests; `main.py` gọi `adb.<fn>` → giữ nguyên tên hàm; `utils.runtime_paths.adb_candidates` không đổi |
| Harness | `LAYERS[2] += {'emulator'}` (bỏ `adb` top-level); `ci_smoke.MODULES`; `test_architecture.known_shared_states` đổi `adb.DEBUG_VISION` → `emulator.adb.DEBUG_VISION` và `adb._CACHED_TARGET` → `emulator.adb._CACHED_TARGET` (nếu không đổi, test fail — đúng như mong đợi) |
| Rủi ro | **Cao nhất trong 3 bước đầu** (35 importee + shared state + GUI `crb.devices` import adb). Giảm rủi ro: làm sau khi `tests/test_control.py`/`test_adb_cache.py` đã xanh ở bước 1–2, chạy `rg "\badb\b"` để rà toàn bộ chuỗi |
| Kiểm chứng | `validate.bat` + `validate_runtime.bat` (GUI thật + ADB stub) |

### Bước 4 — `village/` (13 module, 18 import rewrite)

| Việc | Chi tiết |
|---|---|
| Move | `walls.py`, `upgrades.py`, `collect.py`, `donate.py`, `helperhut.py`, `obstacles.py`, `rewards.py`, `supertroop.py`, `clangames.py`, `capital.py`, `ranked.py`, `war.py`, `scheduler.py` → `source/village/` (scheduler cân nhắc `core/`) |
| Dynamic import | `main.py:433 __import__(name)` → `__import__(f'village.{name}')` (danh sách chore vẫn là tên ngắn) |
| Import phải sửa | 18 câu; `main` import `clangames.ClanGames`; `crb/form_window` không import các module này (chỉ catalog) |
| Harness | `LAYERS[3] += {'village'}`; `DEAD_CODE_EXEMPT_FILES`/`DETACHED_ENTRY_POINTS` (audit) đổi đường dẫn `('source/ranked.py', …)` → `('source/village/ranked.py', …)` — **bắt buộc**, nếu không 5 dead-code mới sẽ BLOCK |
| Rủi ro | Thấp–trung bình: 12/13 module ĐÃ DETACHED (không có importee), chỉ `upgrades`/`walls`/`clangames` còn ACTIVE |
| Kiểm chứng | `validate.bat` (audit dead-code là gate chính ở bước này) |

### Bước 5 — `home/` + `builder_base/` (5 module, 16 import rewrite)

| Việc | Chi tiết |
|---|---|
| Move | `home_core.py`, `actions.py`, `battle_end.py`, `recovery.py` → `source/home/`; `builder_base.py` → `source/builder_base/base.py` |
| Đổi tên | `home/home_core.py` → `home/core.py` (đổi tên **và** move cùng lúc được vì chỉ 1 importee là `main`) — nếu muốn tuyệt đối mechanical, giữ `home/home_core.py` ở bước này và đổi tên ở bước 8 |
| Import phải sửa | 16 câu (`home_core` 1 importee; `actions` **8**; `battle_end` 1; `recovery` 1; `builder_base` 2) |
| Harness | `LAYERS[3] += {'home', 'builder_base'}` |
| Rủi ro | Trung bình: `actions` có 8 importee và là một phần của vòng Home Village native |
| Kiểm chứng | `validate.bat` + `tests/test_home_core.py` + `validate_runtime.bat` |

### Bước 6 — `config/` (3 module, 5 import rewrite)

| Việc | Chi tiết |
|---|---|
| Move | `profiles/config_manager.py`, `profiles/profile_manager.py`, `profiles/shared_prefs.py` → `source/config/` |
| Giữ tên class | `ConfigManager`, `ProfileManager`, `SharedPrefsManager` **không đổi**; `BASE_DIR` vẫn `resolve_writable_path('profiles')` (đường dẫn runtime không đổi) |
| Import phải sửa | 5 câu trong `source/`, 1 trong `benchmarks/bench.py` (`from profiles import config_manager`) |
| Rủi ro | Thấp; **nhưng** `crb/store.py` và `tests/test_config_concurrency.py`, `test_profile_state.py` phụ thuộc tên class/đường dẫn file config — không đổi các thứ đó |
| Ghi chú | Nếu muốn ít rủi ro hơn: **giữ nguyên `profiles/`** và coi nó đã đúng vai trò `config/`. Đây là lựa chọn Ponytail được khuyến nghị |

### Bước 7 — `attack/` (không move, chỉ dọn nội bộ)

| Việc | Chi tiết |
|---|---|
| Không đổi package | `attack/*` đã đúng; 3.115 LOC / 12 module |
| Tuỳ chọn | `geometry.py` (13 dòng toạ độ 1600) → MERGE vào `deploy_zone.py` hoặc DELETE_CANDIDATE khi hằng legacy được migrate (hiện `geometry` có 7 importee: `attacklogic`, `deploy_zone`, `scripted`…) |
| Tách tuỳ chọn | `attacklogic` (634 dòng) → `attack/bar.py` (đọc thanh quân) + `attack/deploy.py` (thả quân) — **chỉ khi** có test bao phủ `read_battle_snapshot`/`deploy_troop`; hiện `tests/test_attack_engine.py` đã phủ phần lớn |
| Rủi ro | Thấp (không đổi đường dẫn) — nhưng đây là **thay đổi cấu trúc code**, không còn mechanical → tách thành phase riêng |

### Bước 8 — dọn tên & hàng đợi (khi 7 bước trên xanh)

| Việc | Chi tiết |
|---|---|
| Đổi tên module trong package | `home/home_core.py` → `home/core.py`; `core/fixed_points.py` → `core/coords.py` (nếu muốn); `emulator/adb.py` giữ nguyên (tên `adb` đã rõ) |
| Chuyển khỏi runtime | `test_switch_cases.py` (46 dòng), `gen_tree.py` (48), `cg_tree_gen.py` (104) → `tools/` hoặc `source/core/` tuỳ caller thực tế |
| DELETE_CANDIDATE (cần quyết định + test riêng) | `crb/updates_ui.py` (526, 0 importee), `smart/farm.py` (91), `smart/goals.py` (158), `utils/update_checker.py` (10) — **không xoá trong migration** |
| Tách file lớn | `crb/form_window.py` (1947/104) theo tab; `vision` theo nhóm chức năng; `clangames`, `upgrades` khi khôi phục tính năng |
| Rủi ro | Đổi tên = churn lớn, giá trị thấp → chỉ làm nếu chủ dự án muốn; mặc định **không đổi tên** |

## 3. Bảng rủi ro

| Bước | Import rewrite | Rủi ro | Lý do | Giảm thiểu |
|---|---:|---|---|---|
| 1 `core/` | 84 | Trung bình | `fixed_points` 39 importee, `control` là state dùng chung | Làm đầu tiên, mỗi lần sửa 1 file nguồn; chạy test_architecture ngay |
| 2 `vision/` | 16 | Trung bình | module lớn nhất, `LAYERS` xử lý submodule | Mở rộng `LAYER_OF` cho key có dấu chấm trước khi move |
| 3 `emulator/` | 69 | **Cao** | `adb` 35 importee + shared state + GUI | Sau bước 1–2; đổi theo lô `import adb` → `from emulator import adb`; chạy `validate_runtime.bat` |
| 4 `village/` | 18 | Thấp–TB | audit dead-code phụ thuộc đường dẫn | Cập nhật `DETACHED_ENTRY_POINTS` cùng commit |
| 5 `home/`+`builder_base/` | 16 | Trung bình | `actions` 8 importee, core native | Chạy `tests/test_home_core.py` + runtime |
| 6 `config/` | 5 | Thấp | tên class/đường dẫn config không đổi | Hoặc bỏ qua bước này (giữ `profiles/`) |
| 7 `attack/` | 0 | Thấp | không đổi package | Tách file để phase riêng |
| 8 dọn tên | — | Trung bình (churn) | đổi tên hàng loạt | Mặc định không làm |

## 4. Kiểm chứng (mỗi bước)

```bat
git status                                   :: chỉ file thuộc bước
.venv\Scripts\python.exe -m unittest tests.test_architecture -v
validate.bat                                 :: audit + 266 test + bench + smoke
validate_runtime.bat                         :: bắt buộc ở bước 1, 3, 5
git -c core.whitespace=cr-at-eol diff --check
```

Điều kiện dừng khẩn: nếu `audit` báo vi phạm BLOCKING mới (dead-code, upward, large-file…) →
**revert bước đó**, không cập nhật baseline. Nếu `cycles` hoặc `upward` > 0 → sai chiều import,
sửa ngay trong bước.

## 5. Files affected (dự kiến)

| Nhóm | File |
|---|---|
| Move (41 file) | `core/` 5 (fixed_points, defaults, control, stats, debug_dump) · `vision/` 6 (vision, ocr_regions, autoit_ocr, digit_ocr, pixel_checks, storage_checks) · `emulator/` 4 (adb, startup, zoomnorm, ui2_zoom) · `village/` 13 · `home/` 4 (home_core, actions, battle_end, recovery) · `builder_base/` 1 · `config/` 3 (nếu làm) |
| Import rewrite | 203 câu trong `source/**`; 89 câu trong `tests/`, `tools/`, `benchmarks/` |
| Harness | `tools/audit.py` (LAYERS, DETACHED_ENTRY_POINTS, `LAYER_OF` cho submodule), `tools/ci_smoke.py` (MODULES), `tests/test_architecture.py` (known_shared_states), `benchmarks/bench.py` (2 import) |
| Dynamic | `source/main.py:433` `__import__(name)` |
| Không đổi | `crb/**` (trừ import nội bộ), `ui/bot_worker.py`, `smart/**`, `updates/**`, `utils/**`, `attack/**`, `main.py` (vị trí), mọi template/model/runtime/profile |

## 6. Không thuộc migration này

- Tách `vision.py`/`form_window.py`/`clangames.py`/`upgrades.py` thành nhiều file (thay đổi cấu
  trúc code, cần test theo từng phần).
- Khôi phục module DETACHED vào core; xoá module DORMANT.
- Đổi tên public API (`ConfigManager`, `BotControl`, `run_attack`, `home_core.run`…).
- Bất kỳ thay đổi nghiệp vụ, toạ độ, hay baseline audit.

## 7. Definition of done

1. `source/` gốc còn ≤ 3 file (`main.py`, `__init__` không cần, và tối đa 1 file entry).
2. `LAYERS` phản ánh đúng 5 tầng; `cycles=0`, `upward=0`.
3. `tests/test_architecture.py` xanh với danh sách shared state cập nhật (bỏ entry chết
   `main.loot_full_confirmed_profiles`).
4. `validate.bat` và `validate_runtime.bat` xanh; không `--update-baseline`.
5. Không đổi hành vi: 266 test cũ vẫn xanh, số test chỉ tăng (không xoá test để né lỗi).
