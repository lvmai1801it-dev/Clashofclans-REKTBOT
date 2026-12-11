# FULL REPOSITORY INVENTORY (trước M3)

- Căn cứ HEAD: `c4246276b9923556a16b1245d554236fc27dabd8` (nhánh `lvmai/custom-ui-fixes`).
- Phạm vi: toàn repo — `source/`, `runtime/`, `launcher/`, `installer/`, `tools/`, `tests/`,
  `benchmarks/`, `.github/`, docs, root scripts. Read-only, không sửa code.
- Phương pháp: quét file + đếm LOC/hàm/class/import bằng AST/regex (script đo nằm trong
  scratchpad phiên làm việc; kết quả đã đối chiếu với `reports/audit_index.json`).
- Số liệu chụp tại thời điểm audit; file user data chỉ **đếm**, không đọc nội dung.

## 1. Tổng quan theo phân loại

| Phân loại | Files | LOC (text) | Dung lượng | Nội dung chính |
|---|---|---|---|---|
| **first-party** | 177 | 44 107 | ~2,8 MB | source (104 .py / 30 076 LOC), tools (34 / 8 571), tests (27 / 4 623), benchmarks (1 / 369), launcher .ps1/.sh, installer, root start scripts, 1 config |
| **vendored** | 48 (git-track 32) | 6 217 (.py) + NOTICE | ~24 MB | `runtime/Tools/platform-tools` (adb.exe 8,7 MB, sqlite3 3,1, fastboot 2,5, mke2fs×2, etc1tool, hprof-conv, AdbWinApi/UsbApi.dll, NOTICE.txt, source.properties) = 13 file ~18 MB; `runtime/Tools/uiautomator2_data` = 23 .py (6 217 LOC) + assets (apk 1,9 MB, u2.jar 3,7 MB) |
| **resource** | 1 874 | — | ~818 MB (gộp cả dump debug) | templates (595 / 10,6 MB), templates_860x732 (424 / 2,4 MB), OcrSamples (122 / 0,8 MB), CSV/Attack (8), assets (21 / 3,3 MB), upgrade_templates (12), models/deploy_zone.onnx (**73,9 MB**), docs screenshots |
| **generated** | 65 | 72 657 | ~2,3 MB (md/json/log) + **~700 MB PNG dump debug trong `runtime/logs/`** | reports/*, runtime/logs/* (debug session image dumps, benchmark_capture) |
| **user-data** | 86 | 2 275 | ~0,5 MB | runtime/profiles (73 .xml shared_prefs + 12 json), bot.config, .crb/venv (không quét nội dung) |
| **other** | 14 | 1 781 | 0,1 MB | README/CHANGELOG/NEW_UI/AGENTS... (root .md), .config, .yml |

Ghi chú phân loại:
- `runtime/logs/` chứa **~700 MB PNG dump debug** (các phiên log-2026-12-11_*, debug/*/walls,
  benchmark_capture/debug_on 250 file / 210 MB). Đây là *generated*, không phải resource.
  Không xóa trong phase audit (chỉ ghi nhận rủi ro dung lượng).
- `runtime/Tools/uiautomator2_data` git track 32 file; **apk/u2.jar/version.json không track**
  (chuẩn bị cho comment "ships without binaries" trong `source/emulator/ui2_zoom.py:71-76` —
  pip package là nguồn binary dự phòng). Chi tiết ở `VENDOR_DEPENDENCY_AUDIT.md`.

## 2. Python LOC theo thư mục (first-party)

| Thư mục | .py files | LOC | Ghi chú |
|---|---|---|---|
| source | 104 | 30 076 | 44 107 LOC first-party tính cả script |
| tools | 34 | 8 571 | `audit.py` 3 059, `win32_capture_research.py` 784, `win32_capture_fixture.py` 390, `live_runtime_test.py` 476 |
| tests | 27 | 4 623 | unittest, offline |
| benchmarks | 1 | 369 | `bench.py` |
| installer | 1 | 53 | `make_art.py` |
| runtime (không Tools) | 1 | 200 | `run_bot.py` |

Top file lớn (first-party .py):

| File | LOC | fn | cls |
|---|---|---|---|
| tools/audit.py | 3 059 | 78 | 4 |
| source/crb/form_window.py | 1 946 | 104 | 4 |
| source/vision/vision.py | 1 846 | 76 | 1 |
| source/main.py | 1 254 | 25 | 0 |
| source/clangames.py | 1 120 | 43 | 1 |
| source/updates/engine.py | 1 067 | 58 | 1 |
| source/upgrades.py | 831 | 37 | 0 |
| source/crb/template_tool.py | 823 | 36 | 3 |
| source/emulator/adb.py | 806 | 51 | 2 |
| source/core/fixed_points.py | 715 | 3 | 0 |

Hàm/class dài nhất (audit index, CC=1 là class lớn; CC cao chỉ ở hàm thật):

| Vị trí | Tên | Dòng | CC |
|---|---|---|---|
| source/crb/form_window.py:152 | FormMainWindow | 1 795 | 1 (class) |
| source/vision/vision.py:59 | Vision | 1 785 | 1 (class) |
| source/clangames.py:28 | ClanGames | 1 093 | 1 (class) |
| source/main.py:617 | main() | 623 | **118** |
| source/crb/template_tool.py:217 | TemplateToolDialog | 607 | 1 (class) |
| source/profiles/profile_manager.py:141 | ProfileManager | 557 | 1 (class) |
| source/crb/updates_ui.py:27 | UpdateController | 500 | 1 (class) |
| source/attack/csv_script.py:309 | CsvAttack | 314 | 1 (class) |
| source/ui/bot_worker.py:59 | BotWorker | 179 | 1 (class) |

## 3. Entrypoints

Số 41 file `.py` có khối `__main__` là số đếm lịch sử; chưa đếm lại trong M2.5. Nhóm theo vai trò:

| Nhóm | Files |
|---|---|
| Runtime bootstrap (production) | **VERIFIED (đọc mã):** `runtime/run_bot.py` (200 LOC): `def main()` ở dòng 130, khối `if __name__ == "__main__":` ở dòng 198 gọi `_finish_update_first()` rồi `main()` (199–200). Start script gọi `python run_bot.py`. |
| Ứng dụng / CLI nội bộ | `source/main.py`, `source/test_switch_cases.py`, `source/crb/settings_catalog.py`, `source/updates/engine.py` (CLI verify/install-dir cho CI) |
| Dev tools | 20 file trong `tools/` (audit, bench_config, build_unix_packages, build_update, check_runtime_report, crop_templates, glyph_trainer, live_adb_check, live_bb_only, live_main_handoff, live_main_ocr_fail, live_runtime_test, live_set_bb_only, test_main_handoff, test_wall_thresholds, win32_capture_fixture, win32_capture_research, ci_smoke...) |
| Tests | 18 file `tests/test_*.py` |
| Benchmarks | `benchmarks/bench.py` |
| Vendor | `runtime/Tools/uiautomator2_data/ext/...` (không chạy production) |

Root start scripts: `Start Clash Rekt Bot.bat` (Windows), `Start Clash Rekt Bot.command` (macOS),
`start-clash-rekt-bot.sh` (Linux) → gọi `launcher/bootstrap.*` → tạo venv `.crb/venv` → chạy
`runtime/run_bot.py`. Chi tiết ở `RUNTIME_CODE_AUDIT.md` §9 và `FULL_REPOSITORY_MIGRATION_PLAN.md`.

## 4. Imports / dynamic imports / monkey patches

- **Import nội bộ cấp module**: 622 lượt (audit index, chỉ source/). Vòng import: 0. Import ngược tầng: 0 (baseline Dune).
- **Lazy import trong hàm**: được ghi nhận ở mức `info` (`dune.lazy-import`), xem `reports/audit_findings.json`.
- **Dynamic import** (`importlib`/`__import__`/`exec`/`eval`/`setattr`/`globals()[...]`): 19 file,
  gồm production: `source/main.py`, `source/crb/app.py`, `source/crb/form_window.py`,
  `source/crb/widgets.py`, `source/emulator/ui2_zoom.py`, `source/updates/engine.py`,
  `runtime/run_bot.py`; còn lại tools/tests.
- **Monkey patch / sys.modules**:
  - `source/emulator/ui2_zoom.py:52-83` — thay `with_package_resource` của uiautomator2
    (`ui2_utils.with_package_resource = B`, `ui2_core.with_package_resource = B`).
  - `source/emulator/ui2_zoom.py:105-115` — xoá & thay `sys.modules['uiautomator2']` bằng package ngoài.
  - `runtime/run_bot.py` — monkey patch BotWorker (xem `RUNTIME_CODE_AUDIT.md` §5).
  - `source/updates/engine.py`, `source/crb/app.py`, `source/crb/form_window.py`, `widgets.py` — dùng
    importlib/setattr cho plugin UI i18n và cập nhật (chi tiết file:line trong RUNTIME_CODE_AUDIT.md).

## 5. Trạng thái dùng chung (shared state)

- `tools/audit.py` khóa **9 trạng thái shared được chấp nhận** trong
  `reports/audit_baseline.json` (AGENTS.md §2). Bất kỳ writer/trạng thái mới → test
  `tests/test_architecture.py` FAIL.
- Các nhóm trọng tâm: `control.BotControl.*`, `main.GLOBAL_VISION`, `adb.*` (cache serial),
  `attack.deploy_zone.*` — bảng phân vai OWNER/WRITER/READER trong `reports/STATE_OWNERSHIP.md`.

## 6. External processes

78 file .py có khả năng spawn process (`subprocess`/`os.startfile`/adb...). Nhóm:
- **Production runtime**: `source/emulator/adb.py` (adb exec-out/shell/input), `source/emulator/startup.py`
  (adb server, registry, config), `source/emulator/ui2_zoom.py` (uiautomator2 → adbutils), `launcher/*.ps1/.sh`.
- **Dev/CI**: tools/* (audit, live_runtime_test, live_adb_check, build_update, ci_smoke, win32_*).
- **Vendor**: `runtime/Tools/platform-tools/*` là binary được gọi; `uiautomator2_data` dùng adbutils.

## 7. Runtime path dependencies (đường dẫn sống còn khi migration)

| Đường dẫn | Ai dùng | Bằng chứng |
|---|---|---|
| `runtime/templates_860x732/` | vision + toàn bộ tính năng (TEMPLATES_DIR) | `source/vision/vision.py` (TEMPLATES_DIR → templates_860x732) |
| `runtime/templates/` | fallback digits/battle | `source/vision/vision.py` — fallback hardcode về `templates/` |
| `runtime/models/deploy_zone.onnx` | attack deploy zone (ONNX) | `source/attack/deploy_zone.py` |
| `runtime/CSV/Attack/*.csv` | chiến thuật tấn công | `source/attack/csv_script.py` |
| `runtime/OcrSamples/` | glyph trainer / OCR | `tools/glyph_trainer.py`, `source/vision/autoit_ocr.py` |
| `runtime/assets/` | icon app, bg.png (Qt UI) | `source/crb/icons.py`, `.github/workflows/build-installers.yml:82-85` |
| `runtime/Tools/platform-tools/adb.exe` | adb resolver | `source/utils/runtime_paths.py` `adb_candidates()` |
| `runtime/Tools/uiautomator2_data/` | vendor loader | `source/emulator/ui2_zoom.py:27-49` |
| `runtime/profiles/` | user data (không commit, không xoá) | AGENTS.md §7 |
| `bot.config` | config toàn bot, có `BOT_CONFIG_LOCK` | `source/utils/runtime_paths.py`, AGENTS.md §2 |
| `logs/` (cwd) | bb_state.json của builder_base | `source/builder_base.py` STATE_FILE = `logs/bb_state.json` (cwd-relative — rủi ro khi cwd khác) |
| `APP_LAUNCH_DIR` env | vendor loader + live_runtime_test | `source/emulator/ui2_zoom.py:31-33`, `tools/live_runtime_test.py` |

Rủi ro đường dẫn cần giữ khi migration M3 (đánh dấu KEEP):
1. Mọi đường trong bảng trên — đổi tên/thư mục là vỡ loader.
2. `runtime/run_bot.py` được Start script + update package gọi theo path tuyệt đối tương đối:
   đổi vị trí file phải đồng bộ `launcher/bootstrap.*`, `tools/build_update.py` manifest,
   `installer/ClashRektBot.iss`, `.github/workflows/build-installers.yml`.
3. `logs/bb_state.json` (builder_base) và các file cwd-relative khác phụ thuộc cwd mà Start script
   chọn — migration phải giữ nguyên cwd hoặc đổi sang `resolve_writable_path`.

## 8. Đề xuất theo phân loại

| Nhóm | Đề xuất |
|---|---|
| source/ 104 .py | **KEEP** cấu trúc tầng Dune; M3 chỉ di chuyển theo kế hoạch `FULL_REPOSITORY_MIGRATION_PLAN.md` |
| runtime/run_bot.py | **KEEP** (bootstrap sống riêng ngoài package để update engine không đè) |
| runtime/Tools/uiautomator2_data | **KEEP** vendor (chi tiết ở VENDOR_DEPENDENCY_AUDIT.md) |
| runtime/Tools/platform-tools | **KEEP** (adb bundled; NOTICE.txt giữ nguyên) |
| runtime/models/deploy_zone.onnx 73,9 MB | **KEEP** (đang dùng); cân nhắc cảnh báo dung lượng khi đóng gói |
| runtime/templates (595 file) | **KEEP** hiện tại; **DELETE_CANDIDATE** cho phần chỉ còn fallback digits/battle — xử lý riêng sau M3 (cần verify từng key) |
| runtime/templates_860x732 | **KEEP** — bộ chính 860 |
| runtime/logs (700+ MB PNG) | **DELETE_CANDIDATE** (cleanup có kiểm soát, không trong M3; hiện không xoá trong phase này) |
| reports/* | **KEEP** — đầu ra audit/benchmark |
| tools/, tests/, benchmarks/ | **KEEP** |
| launcher/, installer/, root scripts | **KEEP**; điểm sửa nhỏ liệt kê ở RUNTIME_CODE_AUDIT.md §9 |

## 9. Phạm vi đã xác minh vs NOT_RUN

- **Đã xác minh**: đếm file/LOC/hàm/class (quét thật trên HEAD), danh sách entrypoint/dynamic
  import, dung lượng thư mục, hash vendor so upstream, CI workflow, validate scripts.
- **NOT_RUN**: chạy thật bot/game (cấm theo AGENTS.md); nội dung user data (profiles/bot.config —
  chỉ đếm, không đọc); phân tích từng PNG template (không mở ảnh); `runtime/logs` nội dung từng file.
