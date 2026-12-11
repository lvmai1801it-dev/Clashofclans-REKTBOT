# FULL REPOSITORY MIGRATION PLAN — audit trước M3 (kèm launcher/installer/resource/harness)

- HEAD: `c424627`. Phase này **chỉ audit + lập kế hoạch**, chưa refactor, chưa chạy M3.
- Bổ sung cho: `FULL_REPOSITORY_INVENTORY.md`, `RUNTIME_CODE_AUDIT.md`, `VENDOR_DEPENDENCY_AUDIT.md`.

## 1. Kiến trúc toàn dự án (Task 7)

```
                       ┌────────────────────────────────────────────┐
                       │ .github/workflows/build-installers.yml     │  CI (release)
                       │  update pkg ← tools/build_update.py        │
                       │  macOS dmg ← tools/build_unix_packages.py  │
                       │  Linux deb ← ... (installer/ClashRektBot.iss cho Windows, ISCC)
                       └───────────────┬────────────────────────────┘
                                       │ sản phẩm: update zip + dmg/deb + installer
   ┌───────────────────────────────────▼───────────────────────────────────┐
   │ USER INSTALL                                                          │
   │  Start Clash Rekt Bot.bat / .command / start-clash-rekt-bot.sh        │
   │    └─ launcher/bootstrap.ps1|sh  (uv → .crb/venv Python 3.12 + reqs;  │
   │           adb ← dl.google.com nếu thiếu; shortcut desktop)            │
   │    └─ launcher/user_install.sh   (payload → user dir, giữ dữ liệu     │
   │           người dùng, .crb/payload_version)                           │
   │    └─ RUNTIME ENTRYPOINT: runtime/run_bot.py                          │
   │           ├─ update recovery: source/updates/engine.py startup_hook   │
   │           ├─ diagnostics: logs/diagnostics-*, faults-* (faulthandler) │
   │           └─ crb.app.run(hook) → FormMainWindow → BotWorker(QThread)  │
   │                  └─ main.main() → smart/* + feature modules           │
   └───────────────────────────────────────────────────────────────────────┘
   │ SOURCE (first-party, Dune 0-4)                                        │
   │  utils/runtime_paths (BOT_CONFIG_LOCK, app_root=APP_LAUNCH_DIR)       │
   │  core(control/stats/debug_log/debug_dump/recovery/scheduler/fixed_points)
   │  vision(vision/autoit_ocr/digit_ocr/error_popup_watcher)              │
   │  emulator(adb/startup/ui2_zoom/zoomnorm/win32_capture)                │
   │  attack/ + tính năng tầng 3 + crb(UI) + ui(bot_worker) + main         │
   └───────────────────────────────────────────────────────────────────────┘
   │ RUNTIME RESOURCES (read-only scope của update: engine.py:46-47)       │
   │  templates_860x732/ (TEMPLATES_DIR, defaults.py:34) · templates/      │
   │    (chỉ fallback digits/battle, vision.py:149-168)                    │
   │  models/deploy_zone.onnx (deploy_zone.py:49) · CSV/Attack             │
   │    (csv_script.py:303-305) · OcrSamples (autoit_ocr) · assets         │
   │  upgrade_templates/ (upgrades.py:127) + dataset 860 (upgrades.py:123) │
   └───────────────────────────────────────────────────────────────────────┘
   │ VENDOR                                                               │
   │  runtime/Tools/platform-tools (adb.exe...) — runtime_paths.py:53-79   │
   │  runtime/Tools/uiautomator2_data — loader duy nhất ui2_zoom.py:27-144 │
   │    (pip fallback: requirements.txt uiautomator2==3.5.0)               │
   └───────────────────────────────────────────────────────────────────────┘
   │ USER DATA (không đụng)                                               │
   │  runtime/profiles (config_manager.py:13, profile_manager.py:109,      │
   │    shared_prefs.py:46) · runtime/bot.config (store.py:147,            │
   │    startup.py:47, updates/client.py:65 — BOT_CONFIG_LOCK)             │
   │  runtime/logs · treasureloot (adb.py:786) · .crb/venv                 │
   └───────────────────────────────────────────────────────────────────────┘
   │ TESTS/TOOLS/BENCHMARKS: tests/test_* (27), tools/* (34) — dùng        │
   │  source như thư viện; tools/audit.py khóa baseline Dune;              │
   │  validate.bat (4 gate) + validate_runtime.bat (2 tầng, NOT_RUN khi    │
   │  không có thiết bị)                                                   │
```

**Ownership không được phá khi migration:**

| Thành phần | Chủ | Tại sao |
|---|---|---|
| `runtime/run_bot.py` | runtime bootstrap; update engine **đè** nó (engine.py:48) | Start scripts + shortcut (bootstrap.ps1:92,103) + update SCOPE_FILES đều trỏ đúng path này |
| `logs/diagnostics-*`, `faults-*` | run_bot.py:80-93 | Crash pre-session — KHÔNG xóa |
| Stop latch clear | `control.BotControl.finish_session()` duy nhất (control.py:43-51) | Phase 4.1; tests/test_control.py khóa |
| `BOT_CONFIG_LOCK` | runtime_paths.py:8 | 3 writer RMW (store/startup/client) |
| `TEMPLATES_DIR='templates_860x732'` | defaults.py:34 | Toàn bộ calibration 860 |
| `APP_LAUNCH_DIR` env | run_bot.py:34 | ui2_zoom (31-33), csv_script (304), config paths |
| Update SCOPE (engine.py:46-52) | updates engine | Khoanh vùng an toàn cho update; M3 đổi path nào phải đổi SCOPE cùng lúc |
| `launcher/*` + Start scripts | bootstrap layer | shortcut + CI trỏ vào |

## 2. LAUNCHER & INSTALLER AUDIT (Task 4)

| # | Finding | Bằng chứng | Rủi ro | Đề xuất |
|---|---|---|---|---|
| 4.1 | Python env: **uv** tải về `.crb/uv`, Python 3.12 only-managed vào `.crb/python`, venv `.crb/venv`; dev checkout có `.venv` hợp lệ → dùng luôn `.venv` | bootstrap.ps1:34-39,60-65; bootstrap.sh:54-81 | Thấp | **KEEP** |
| 4.2 | Idempotent setup: stamp = SHA256(requirements.txt)|root; re-check import `PySide6,cv2,uiautomator2`; `-Repair` | bootstrap.ps1:40-47; bootstrap.sh:55-61 | none | **KEEP** |
| 4.3 | adb: tải Google platform-tools chỉ khi thiếu cả `runtime/Tools/adb/` và `platform-tools/` (hoặc không có adb trên PATH — Linux/mac) | bootstrap.ps1:75-83; bootstrap.sh:85-91 | none | **KEEP** |
| 4.4 | Runtime entrypoint: `pythonw.exe "runtime\run_bot.py"` với WorkingDirectory=Root (Win), `nohup python runtime/run_bot.py` (Unix) | bootstrap.ps1:103-106; bootstrap.sh:95-97; .bat:4; .command:3; start-clash-rekt-bot.sh:3 | none — path khớp SCOPE_FILES engine.py:48 | **KEEP** |
| 4.5 | Shortcut desktop tự refresh; bỏ qua khi install từ Inno (unins000.exe) | bootstrap.ps1:87-98 | none | **KEEP** |
| 4.6 | Inno per-user `{localappdata}\Programs`, PrivilegesRequired=lowest; [Run] gọi Start .bat; uninstall xoá .crb qua đường `\\?\` chống lỗi MAX_PATH | ClashRektBot.iss:23,26,61-62,65-67 | none | **KEEP** |
| 4.7 | **Uninstall xoá `{app}\runtime\templates` (1600 set) nhưng KHÔNG xoá `runtime\templates_860x732`** | ClashRektBot.iss:77 | Thấp — có chủ đích (860 set chứa ảnh tự học của user, user_install.sh:9-11). Ghi chú: nếu sau này xoá templates/ khỏi repo thì xoá dòng 77 | **KEEP** (re-review khi xoá templates/) |
| 4.8 | user_install.sh: rsync có `--filter 'P ...'` bảo vệ templates/CSV người dùng sửa; dùng update engine `install-dir` khi có manifest | user_install.sh:25-43 | none | **KEEP** |
| 4.9 | `make_art.py` render wizard BMP từ logo (dev tool, cần PySide6 offscreen) | make_art.py:1-53 | none | **KEEP** |
| 4.10 | bootstrap.ps1: `Start-Sleep -Seconds 2` sau Start-Process (106-108) — chỉ để in thông báo; `Read-Host` trong catch (116) — interactive OK vì chạy từ .bat double-click | bootstrap.ps1 | none | **KEEP** |
| 4.11 | CI macOS test dùng `--no-launch` + ci_smoke; Linux tương tự; tag phải khớp VERSION | build-installers.yml:33-37,88-93,129-135 | none | **KEEP** |
| 4.12 | bootstrap.sh `nohup ... >/dev/null 2>&1 &` — stdout/stderr bị chuyển hướng; diagnostics chỉ có sau khi `run_bot.py` mở file log | bootstrap.sh:97; run_bot.py:80–93,147 | Không bao phủ lỗi xảy ra trước `_open_diagnostics()` | **KEEP** |

**VERIFIED (đọc mã):** `.app` và `.deb` là gói launcher/payload, không phải bản Python frozen. `.app` gọi `user_install.sh` khi cài hoặc `bootstrap.sh` khi dùng lại; `.deb` gọi `user_install.sh`. `user_install.sh:49` chuyển sang `bootstrap.sh`; script này tạo/tái dùng `.crb/venv` Python 3.12 và cài yêu cầu khi cần (`tools/build_unix_packages.py:77–95,119–126`; `launcher/bootstrap.sh:13,54–81`). `--no-launch` phục vụ kiểm tra setup và không phải bằng chứng chạy GUI đầy đủ.

**INFERRED:** Lần cài mới có thể cần mạng hoặc cache/asset đã chuẩn bị; không có bằng chứng vendor bảo đảm chạy offline. **NOT_RUN:** cài và chạy `.app`/`.deb` end-to-end trên máy sạch trong lượt rà soát này.

## 3. RESOURCE AUDIT (Task 5)

### 3.1 Định danh loaders (đã xác minh file:line)

| Thư mục | Loader | Ghi chú |
|---|---|---|
| `runtime/templates_860x732/` | `Vision._template_scan_roots` + `_load_template_group` (vision.py:78-136, 194-208); `defaults.py:34 TEMPLATES_DIR` | **ACTIVE** — bộ chính 860; subdirs digits/, tabs/, townhall/, walls/, cc_requests/, army_edit/ + top-level keys |
| `runtime/templates/` (595 file) | Chỉ **fallback digits/battle** khi 860 chưa có (vision.py:149-168) + `bundle_root()/templates` scan root thứ 2 (vision.py:78-92) | **LEGACY-ACTIVE**: 464/595 file **chỉ tồn tại ở đây** nhưng hầu hết không còn code nào trỏ tên key tương ứng → rác tiềm năng. 3 file trùng 860: `card_continue.png`, `chest_continue.png`, `snack_continue.png` |
| `runtime/models/deploy_zone.onnx` (73,9 MB) | deploy_zone.py:49 `resolve_resource_path('models/deploy_zone.onnx')` | **ACTIVE** (csv/alltroops red-zone) |
| `runtime/CSV/Attack/` (8 csv) | csv_script.py:303-305 (`APP_LAUNCH_DIR or cwd`) + `/CSV` | **ACTIVE** |
| `runtime/OcrSamples/` (122 file) | autoit_ocr.default_samples_dir (env `MYBOT_OCRSAMPLES` → app_root → bundle_root → source/../runtime) | **ACTIVE** |
| `runtime/assets/` (21 file, 3,3 MB: icons, bg.png, font) | crb/icons.py, app.py:13-25, theme.load_fonts; CI icon (yml:82-85) | **ACTIVE** |
| `runtime/upgrade_templates/` (12 file hash-name) | upgrades.py:126-127 `resolve_writable_path('upgrade_templates')` | **LEGACY**: comment upgrades.py:121-123 — dataset 860 thay thế (score 0.44 → dataset 860); cần verify trước khi DELETE_CANDIDATE |
| `runtime/treasureloot/` | adb.py:786 `resolve_writable_path('treasureloot')` | **USER-DATA** (loot screenshots) |
| `runtime/logs/` | bot_worker.py:87, debug_dump.py:149, nhiều module | **GENERATED** — ~700 MB PNG dump debug hiện hữu |

### 3.2 Duplicate / missing

- **Trùng name+hash giữa 2 thư mục template: 3/595** (danh sách trên). Không có trùng nội dung
  khác tên bên trong templates/ (0 nhóm).
- Only-in-templates/: 464; only-in-860/: 293. Tên key 860 mà code gọi nằm trong 424 file 860 —
  bot khởi động không báo "Failed to load" trên máy audit → không thấy missing reference ở bộ 860.
- Chưa verify từng key của 464 file legacy (cần script map key→code) — **NOT_RUN** chi tiết từng file;
  đề xuất làm trước M3 nếu muốn dọn templates/.

### 3.3 Đánh giá 860-only

- Code không còn đường 1600 runtime: `compact_display = True` cứng (vision.py:140), comment
  vision.py:139 "860x732 is the only supported screen now"; `DISPLAY_MODES` chỉ 860 (adb.py:648);
  `EXPECTED_SIZE` 860 (adb.py:623).
- Số dư 1600 còn lại: `templates/` (digits/battle fallback + 464 legacy file) và
  `upgrade_templates/` (12 crop 1600 cũ). **DELETE_CANDIDATE** cả hai *sau M3*, điều kiện:
  (1) cắt bộ digits/battle 860 rồi bỏ fallback vision.py:149-168; (2) verify upgrade dataset 860
  đủ tên building cho `TEMPLATE_GROUPS` (upgrades.py:115).

## 4. AUDIT HARNESS COVERAGE (Task 6)

### 4.1 Hiện trạng coverage

`tools/audit.py` (3 059 dòng) **chỉ index `source/`** (audit.py:39 SOURCE, :814 iter_py_files(SOURCE),
đọc tools/tests/benchmarks/runtime/*.py **chỉ để đếm usage dead-code** :1634-1647; loại trừ có chủ
đích `runtime/Tools/*` vì third-party :1632-1633). Các gate hiện có: import-cycle, upward-dependency,
long-function (>120), complexity (>25), large-file (>1500), exact/renamed/near-duplicate,
lazy-import (info), dead-code, block-duplicate (info), state-ownership (audit.py:2077-2267).

**First-party chưa được phân tích bởi harness:**

| Vùng | File | Lý do bỏ trống |
|---|---|---|
| Bootstrap | runtime/run_bot.py (200) | ngoài source/; chỉ đếm dead-code usage |
| Launcher | launcher/bootstrap.ps1 (118), bootstrap.sh (98), user_install.sh (49) | PowerShell/Bash — AST Python không áp dụng |
| Installer | installer/ClashRektBot.iss (80), make_art.py (53) | Inno script / tool nhỏ |
| Tools/CI | tools/* 34 file (8 571 LOC) — audit.py tự nó 3 059 | nằm ngoài SOURCE |
| Benchmarks | benchmarks/bench.py (369) | ngoài SOURCE |
| Module Dune thiếu khai báo | `emulator.win32_capture` (339) chưa có trong `LAYERS` (audit.py:48-59) — layer_of() suy từ package 'emulator' nên không sai, nhưng hợp đồng tầng chưa tường minh | bảng LAYERS |

### 4.2 Đề xuất mở rộng (không đụng baseline source)

1. **`--scope runtime` (flag riêng, mặc định tắt):** phân tích `runtime/run_bot.py` + launcher
   bằng cùng machinery (parse AST cho run_bot.py; regex-basis checks cho .ps1/.sh: hardcode path,
   URL, `rm -rf`, thiếu timeout). Xuất `reports/audit_runtime.json` + baseline riêng
   `audit_baseline_runtime.json` (bootstrap bằng `--bootstrap-runtime-baseline` tường minh).
   KHÔNG ghi vào `audit_baseline.json` → baseline source không đổi, gate validate.bat không vỡ.
2. **Bổ sung `emulator.win32_capture` vào `LAYERS[2]`** (tools/audit.py:51-53) — declaration-only,
   không sinh vi phạm mới (layer 2 import core layer 1 hợp lệ). Sau đó `--update-baseline` một lần
   tường minh nếu baseline đổi identity.
3. **PS1/SH lint nhẹ** (không bắt buộc CI): kiểm tra 3 bất biến bootstrap = "trỏ đúng
   runtime/run_bot.py", "ghim Python 3.12", "không xoá profiles/logs" — 3 assert trong
   tests/test_bootstrap_contract.py (đọc file text, không chạy).
4. **`tools/audit.py` tự được audit**: 3 059 dòng vượt ngưỡng large-file của chính nó — chấp nhận
   nợ, không refactor trong phase này.

### 4.3 W5 false PASS (tools/win32_capture_fixture.py) — đã xác minh bằng đọc code

| # | Bằng chứng | Ảnh hưởng | Mức |
|---|---|---|---|
| W5-1 | `fresh_ok` (fixture:369-371) chỉ gộp `resized_400x300`, `resize_back`, `parent_restored`, `parent_destroyed` — **bỏ quên `minimized_parent` (:304-305) và `hidden_parent` (:312-313)**. FAIL của 2 hàng này không đổi `report['status']` (:372) | False PASS khi PrintWindow-full trả frame cho cửa sổ ẩn/thu nhỏ (điều W5 phải bắt) | **CAO** |
| W5-2 | `report['status']` chốt tại :363/:372 **trước khi** chạy soak (:373-378). Soak đếm `api_failures`, `black_frames`, `incorrect_pixels`, milestone resource (:209-236) nhưng không bao giờ nhập vào status; return code main() chỉ dựa `ok` (:383) | Soak leak/incorrect vẫn PASS tổng | **CAO** |
| W5-3 | `_pixels_match` (:86-88) chỉ so **mỗi pixel thứ 32** (`frame[16:-16:32, 16:-16:32]`), không toàn frame | Frame sai cục bộ (vùng không rơi vào lưới) vẫn "correct"; `timings[...]['correct']` (:180) và `ok` (:360) có thể PASS sai | **TRUNG BÌNH** |
| W5-4 | `scaling` (:351-356): nếu fixture DPI ngoài {96,120,144} → `scale=None` → **tất cả** key 'NOT_RUN', nhưng `ok` không xét scaling → tổng PASS dù 100%/125%/150% chưa verify | Vi phạm nguyên tắc "NOT_RUN không tính PASS" | **TRUNG BÌNH** |
| W5-5 | Warm-up (fixture:171-172) bỏ qua kết quả — backend fail lúc warm-up không được đếm (chỉ bench `correct` trên `samples` sau warm-up) | Dấu hiệu flaky đầu phiên bị nuốt | **THẤP** |

Đề xuất sửa W5 (khi có phase riêng, không trong audit phase): đưa minimized_parent/hidden_parent
vào `fresh_ok` (1 dòng); thêm `soak_ok` = (api_failures==0 and black_frames==0 and
incorrect_pixels==0 and milestones GDI/RSS plateau) vào tổng status; đổi `_pixels_match` thành
`np.array_equal(frame, expected)` cho fixture màu đặc (rẻ, toàn frame); scaling tất-NOT_RUN →
status phải 'PARTIAL' hoặc FAIL. Đây là tool research — sửa không đụng production.

## 5. CẬP NHẬT ĐỀ XUẤT SOURCE MIGRATION M3 (theo dữ liệu thực)

Nguyên tắc: **không ép di chuyển để đẹp thư mục**; chỉ MOVE khi giảm rủi ro thật.

### 5.1 Việc M3 nên làm (theo thứ tự an toàn)

1. **Khai báo `emulator.win32_capture` vào LAYERS** (audit.py:51) — 1 dòng, không đụng code.
2. **`main.py` (1 254 LOC, CC 118 ở main(), 25 fn):** tách theo ranh giới đã có sẵn test
   (control/stats): nh `_disable_unmigrated_chores`, session/recovery glue vào `core.recovery` /
   module riêng; **chỉ khi** tests/test_control.py + test_core_logic.py phủ hành vi. Ưu tiên giảm
   CC main() bằng cách đưa các nhánh điều kiện sang feature flags đã có.
3. **`vision/vision.py` (1 846 LOC):** tách phần load template vào `vision/templates.py` (loader
   thuần, không trạng thái) — KEEP hành vi, di chuyển giữ nguyên error handling.
4. **`crb/form_window.py` (1 946 LOC):** tách builder trang theo tab đã có pattern
   (`_build_cg_cat_page` vs `_build_tree_cat_page` là GUI_BOILERPLATE đã xác minh — tools/audit.py
   VERIFIED_BLOCK_NOTES). Gom khuôn widget thành helper Qt nhỏ trước khi MOVE file.
5. **Dọn 3 file duplicate template** (card/chest/snack continue trùng giữa 2 thư mục) — giữ bản 860,
   bỏ bản legacy trong templates/ **chỉ sau khi** fallback digits/battle đã xử lý.
6. **Churn tối thiểu cho update scope:** mọi MOVE phải cập nhật đồng thời engine.py SCOPE
   (nếu file đổi thư mục) + launcher path + shortcut + CI (checklist §1 Ownership).

### 5.2 Việc M3 KHÔNG làm

- Không di chuyển `runtime/run_bot.py`, `launcher/`, root Start scripts (update scope + shortcut
  phụ thuộc path — engine.py:48; bootstrap.ps1:92,103).
- Không đụng `core.control` (stop latch), `BOT_CONFIG_LOCK`, `BotControl` API (Phase 4.1 đã ổn định,
  tests/test_architecture.py khóa 9 shared states).
- Không xoá `templates/` hay `upgrade_templates/` trong M3 (cần verify key-by-key — §3.2 NOT_RUN).
- Không hợp nhất vendor uiautomator2_data với pip (KEEP — VENDOR_DEPENDENCY_AUDIT.md §6).
- Không sửa tool W5 trong M3 (tách phase riêng khi chạm Win32).
- Không thêm dependency (ctypes/uv/stdlib đã đủ).

### 5.3 Điều kiện Quality Gate cho M3

- `validate.bat` xanh (audit không đụng baseline; chỉ `--update-baseline` tường minh khi chấp nhận nợ).
- `validate_runtime.bat` PASS/PASS_WITH_WARNING (mốc teardown đã biết).
- `git diff --check`; commit phân tách: mỗi MOVE kèm update SCOPE/launcher/CI trong cùng commit.
- W5 false PASS đã ghi nhận trong docs (mục 4.3) — sửa riêng, không gộp.

## 6. Đã xác minh vs NOT_RUN (toàn báo cáo)

- **Đã xác minh**: mọi finding launcher/installer/CI (đọc file thật), loaders resource (grep file:line),
  duplicate hash (sha1 thật), W5 (đọc code fixture + module), kiến trúc update (engine.py docstring
  + code).
- **NOT_RUN**: chạy bootstrap thật (cấm), chạy W5 trên máy trong phase audit (tool research,
  cần interactive desktop), verify từng key của 464 file templates/ legacy, kiểm chứng
  uninstall Inno thật, kiểm chứng uninstall giữ templates_860x732 (chỉ đọc script).
- **NOT_RUN (unittest full)**: `python -m unittest discover` không chạy trọn vẹn trong phase này —
  bị giết bởi timeout 30 s của shell tool nhiều lần (bộ suite > 30 s). Log cục bộ
  (`scratch_unittest.log`) cho thấy **tới điểm ngắt chưa có test nào FAIL** (các dòng
  `[audit] ERROR: ...` là stderr kỳ vọng của `test_audit_tool.py`). Bỏ dở theo yêu cầu, không tốn
  thêm token. M3 phải chạy `validate.bat` trọn vẹn trước khi merge.
- **Audit gate lịch sử:** Các số dưới đây thuộc công việc trước M2.5, không phải lần đo HEAD hiện tại.
  Tại `c424627`, báo cáo ban đầu ghi CC `main.main` 121→124, CC `_check_compact_display` 36→37 (156 dòng),
  `vision.py` 1840→1846 dòng, `upgrade_walls` 129 dòng. Xem `QUALITY_GATE_RECOVERY_M2_5.md`
  để biết kết quả đo lại và blocker còn lại trước M3. Không cập nhật baseline để bỏ qua vi phạm.
