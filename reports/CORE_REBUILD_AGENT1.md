# CORE REBUILD — AGENT 1/3 — NATIVE 860x732 CLEANUP

Base: `1dac7ac` → tiếp tục trên HEAD `64fd6e9` (user commit "update": chỉ reports + 2 template).
Phạm vi Agent 1: **contract độ phân giải + inventory + handoff**, không rebuild Home Village /
Builder Base (Agent 2/3).

## 1. Phương pháp inventory

Không xóa gì chỉ vì thấy `1600`/`900`. Mỗi kết luận dưới đây dựa trên:

- AST scan toàn bộ `source/**`, `tools/**`, `tests/**`: module nào `import fixed_points`,
  hằng nào được dùng thật (kể cả alias `as FOUR_SIDES`), hằng nào chỉ nằm trong dòng import.
- Phân loại theo **toạ độ**: mọi cặp `(x, y)` / box `(x1, y1, x2, y2)` phải nằm trong 860x732;
  tên kết thúc `_X/_DX/_DY/_OFFSETS/_CROP/_RANGE/_STEP/_PITCH` là range/offset, không phải điểm.
- Đối chiếu với template thật trong `runtime/templates_860x732` (71 mục) trước khi coi một
  feature là "chưa migrate".

Số liệu: **98 module**, **393 hằng** trong `fixed_points` (125 hằng toạ độ), **20 module** nhắc tới
màn hình native (100 chỗ), **24 hằng toạ độ vẫn ngoài 860x732**.

## 2. Contract 860x732

### 2.1 Một định nghĩa duy nhất

`source/fixed_points.py` (tier 1) là nguồn duy nhất:

```python
GAME_WIDTH = 860; GAME_HEIGHT = 732; GAME_DPI = 160; GAME_SIZE = (860, 732)
def is_native(size)          # nhận cả (w, h) của `wm size` và (h, w) của frame.shape[:2]
OCR_GAME_WIDTH/OCR_GAME_HEIGHT = GAME_WIDTH/GAME_HEIGHT   # trước đây là số rời, giờ suy ra
```

`source/adb.py` (tier 2) dùng lại, không tự định nghĩa lần nữa:
`EXPECTED_SIZE = GAME_SIZE`, `EXPECTED_DPI = GAME_DPI`, `DISPLAY_MODES = {'860x732': (860,732,160)}`.

### 2.2 Phát hiện sai và báo lỗi rõ ràng

- `adb.check_screen_size()` trước đây **vẫn đòi 1600x900/300 DPI** (mâu thuẫn với vision/
  templates/fixed_points → bot từ chối chạy trên chính màn hình đúng nếu người dùng không chọn
  display mode). Nay: `is_native()` + in `[ADB] ERROR: ... calibrated for 860x732 at 160 DPI only
  and does not scale coordinates ...`.
- `main.main()` (startup) đã có sẵn guard dừng bot khi frame ≠ kích thước cấu hình; chỉ còn
  **hint** trỏ 1600x900 → nay trỏ `860x732 (160 DPI)`.
- GUI "Test connection" (`crb/form_window.py`) so `fp.is_native` và báo
  `✗ set the emulator to 860 × 732 (160 DPI).`; picker (`crb/devices.py`) chỉ còn
  "dùng màn hình 860 × 732, 160 DPI của giả lập" và "auto set 860 × 732, 160 DPI".
- **Không có scaling ngầm**: đã kiểm tra toàn repo — không tồn tại hàm nào nhân/chia toạ độ giữa
  1600 và 860 cho runtime. `zoomnorm.py` là chuẩn hoá **zoom camera** (không phải resolution),
  `ui2_zoom.py` là gesture pinch/zoom qua uiautomator2 — cả hai KEEP.
  `tools/crop_templates.py: suggest_region(old_w=1600, old_h=900)` chỉ là công cụ dev 1 lần để
  tìm template cũ trên ảnh mới — KEEP (không chạy trong runtime).

### 2.3 Quy ước lưu toạ độ/ROI (giữ nguyên, nay được test khoá)

| Dạng | Ý nghĩa | Truy cập |
|---|---|---|
| `(x, y)` | điểm tap | `adb.tap(*POINT)` |
| `(x1, y1, x2, y2)` | ROI | `fixed_points.crop(screen, box)` → `screen[y1:y2, x1:x2]` |
| `(x1, y1, x2, y2, duration)` | swipe | `adb.swipe(*SWIPE)` |

Giá trị **luôn là pixel trên 860x732**, không có hệ số. ROI nằm ngoài frame phải được hiểu là
"không có mặt" (vision đã làm vậy), không được kéo giãn.

## 3. Inventory: KEEP / MIGRATE / DISABLE / DELETE

### KEEP — đã hoạt động, không rewrite

| Thành phần | Ghi chú |
|---|---|
| `adb.py` transport (ensure_ready, screencap, tap/swipe batch, app control) | chỉ sửa hằng số contract |
| `crb/**` GUI (form_window, store, schema, settings_catalog, i18n, devices) | chỉ sửa text/picker native |
| `control.BotControl` + `ui/bot_worker` (lifecycle, stop latch) | không đụng |
| `profiles/**`, `defaults.py`, `ConfigManager` | không đụng |
| `autoit_ocr.py`, `digit_ocr.py`, `ocr_regions.py`, `pixel_checks.py` | OCR native, giữ |
| `vision.py` + `runtime/templates_860x732` | nhánh `(860,732)` là nhánh chính |
| `attack/deploy_zone.py` + `models/deploy_zone.onnx` | ONNX deploy zone, không đổi |
| `attack/alltroops.py` (V1.4 arc-length) + `attack/attacklogic.py`, `attack/lootmax.py` | attack engine |
| `attack/redline.py`, `attack/geometry.py` | giữ; `geometry` còn dùng hằng legacy (xem MIGRATE) |
| `walls.py`, `upgrades.py`, `battle_end.py`, `actions.py`, `recovery.py`, `error_popup_watcher.py` | toạ độ chính đã 860 |
| `builder_base.py` (BB_* đều trong 860) | entry point Builder Base |
| `scheduler.py`, `smart/**` (off by default), `zoomnorm.py`, `ui2_zoom.py` | giữ |
| Engineering harness: `tools/audit.py`, `benchmarks/bench.py`, `validate*.bat`, `tests/**` | giữ |

### MIGRATE — toạ độ vẫn của 1600x900, cần đo lại trên 860

**24 hằng** (danh sách này được **khoá bằng test**: thêm hằng mới ngoài 860 là fail):

| Hằng | Dùng ở | Ảnh hưởng hiện tại |
|---|---|---|
| `BATTLE_CARD_CONTINUE_POINT` | `farming.py` (battle card) | tap y=784 **ngoài màn hình** → no-op |
| `PIGGY_BANK_CONTINUE_POINT` | `main.py` (login reward) | y=813 ngoài màn hình |
| `RETURN_BONUS_CLAIM_POINT`, `RETURN_BONUS_CLOSE_POINT` | `main.py` (return bonus) | x>860 ngoài màn hình |
| `CAPITAL_*` (8 hằng) | `capital.py` | Capital raid: tap sai chỗ |
| `WAR_ICON_FALLBACK` | `war.py` | fallback nút Clan War |
| `EVENTS_BUTTON`, `EVENTS_CLOSE` | `rewards.py` | chore đã bị tắt |
| `LEGACY_HOME_SAFE_CLOSE_POINT` | `collect/helperhut/obstacles` | chore đã bị tắt |
| `LEGACY_TEMPLATE_CANARY_CLOSE_POINT` | `smart/canary.py` | smart off mặc định |
| `SUPER_TROOP_*` (5 hằng) | `supertroop.py` | chore đã bị tắt |
| `DEPLOY_FOUR_SIDES`, `DEPLOY_FOUR_SIDES_REVERSED` | `attack/geometry.py` → `attacklogic` fallback, `deploy_zone._edge_ring` | chỉ dùng khi **không** có ONNX ring (AllTroops từ chối deploy khi đó) |
| `CLAN_GAMES_ROW_MINUS_OFFSET` | `clangames.py` | offset tương đối, không phải điểm (giữ trong danh sách cho minh bạch) |

Ngoài `fixed_points`, các **nhánh legacy trong `vision.py`** (`(w,h) != (860,732)`: digit battle
1600, loot anchor 1600, star points 1600, HIJO branches) là code chết khi chạy 860 — MIGRATE
(thu gọn) chứ không xóa vội vì chưa có test đo hành vi từng nhánh.

`startup.enforce_ldplayer_config()` / `enforce_bluestacks_config()` đã được **sửa** sang ghi
860x732/160 DPI (trước ghi 1600x900/300 → cấu hình ra một màn hình mà core từ chối).

### DISABLE — đang tắt sẵn, giữ nguyên cơ chế

`main._disable_unmigrated_chores()` đã vô hiệu hoá 6 chore (đặt `due()` → False, `run()` → None):
`collect`, `helperhut`, `supertroop`, `obstacles`, `rewards`, `donate`. Agent 1 **không thêm**
feature nào vào danh sách này: `capital`, `war`, `ranked` có template 860 (dù toạ độ legacy) nên
tắt chúng là quyết định chức năng chưa đủ bằng chứng — chuyển thành task đo lại (mục 6).

### DELETE — chỉ những gì đã kiểm chứng

Đã xóa/loại bỏ thật:

- `adb.DISPLAY_MODES['1600x900']` + option "Auto set 1600 × 900, 300 DPI" trong GUI +
  chuỗi dịch tương ứng: mode này cấu hình một độ phân giải core không đọc được.
- `adb.EXPECTED_SIZE=(1600,900)`, `EXPECTED_DPI=300` (giá trị sai, không phải hằng hợp lệ).
- Việc ghi 1600x900/300 vào LDPlayer/BlueStacks (thay bằng giá trị native).

**Không xóa** 60 hằng `fixed_points` hiện không có caller (`WALL_*`, `OCR_*`, `SUPER_TROOP_*`...):
chúng thuộc feature Agent 2/3 sẽ dựng lại, và Task 4 cấm xóa khi chưa có phương án thay thế. Danh
sách đầy đủ đã có trong inventory (AST) để Agent 2/3 quyết định.

## 4. Dependency map Core Runtime

```
main.main (startup, handoff, watchdog)
 ├─ adb (transport, display contract*)        ← fixed_points GAME_SIZE/is_native
 ├─ startup (launch emulator, ADB, config*)   ← đã ghi 860x732/160
 ├─ vision (template match, loot OCR, stars)  ← fixed_points + autoit_ocr + digit_ocr + templates_860x732
 │    └─ adb.screencap
 ├─ profiles (ConfigManager, ProfileManager, shared_prefs) ← defaults
 ├─ recovery + error_popup_watcher            ← vision
 └─ farming.run_farming (state machine: HOME/SEARCH/ATTACKING/IN_BATTLE)
      ├─ attack: alltroops (V1.4) | edragon | dragon | scripted/csv_script | lootmax
      │    └─ deploy_zone (ONNX) → redline → geometry (legacy fallback*)
      ├─ battle_end, scheduler, smart (off by default)
      ├─ builder_base (Builder Base)
      ├─ walls, upgrades                          (home chores, 860)
      └─ chore/feature modules: collect*, helperhut*, supertroop*, obstacles*, rewards*, donate*
         (+ capital, ranked, war: chưa migrate toạ độ)
* = đã sửa hoặc bị ảnh hưởng bởi Agent 1.
```

Không có vòng import mới; `fixed_points` (tier 1) ← `adb` (tier 2) ← `main/farming` (tier 3) đúng
chiều Dune. Audit xác nhận `cycles=0 upward=0`.

## 5. Entry point cho Agent 2 và Agent 3

**Home Village (Agent 2)**
- `farming.run_farming(adb, vision, config, …)` — state machine chính; các trạng thái `HOME`,
  `SEARCH`, `ATTACKING`, `IN_BATTLE` cùng `_finish_deployment`.
- Chore hooks trong `farming`: `collect.due/run`, `helperhut.due/run`, `supertroop.due/run`,
  `obstacles.due/run`, `rewards.due/run`, `donate.due/run`, `upgrades.due/run`, `walls`,
  `ranked.handle_battle_menu`, `capital.due/run`, `war.due/run`.
- Recovery/handoff: `main._check_compact_display`, `main.run_pre_home_village_checks`,
  `main._ensure_mode_screen`, `recovery.run`, `actions.*`.
- Đo lại toạ độ: bảng MIGRATE ở mục 3 + nhánh legacy `vision.py`; sau khi đo, **xóa tên khỏi
  `LEGACY_COORDINATES`** trong `tests/test_resolution_contract.py`.

**Builder Base (Agent 3)**
- `builder_base.run(adb, vision, cfg, …)` (`due`, `on_builder_base`, `go_to_builder_base`,
  `attack_once`, `_bb_chores`, `read_report`, `go_home`).
- Toạ độ `BB_*` đã nằm trong 860x732 (không có trong danh sách legacy) → Agent 3 không phải
  re-cut, chỉ cần kiểm chứng flow/template.
- Template: `runtime/templates_860x732/bb`.

## 6. Vấn đề còn lại cho Agent 2 / Agent 3

1. **Tap ngoài màn hình đang tồn tại** (đo được, không sửa vội vì cần ảnh thật):
   `BATTLE_CARD_CONTINUE_POINT` (y=784), `PIGGY_BANK_CONTINUE_POINT` (y=813),
   `RETURN_BONUS_CLAIM/CLOSE_POINT` (x>860) — các popup này sẽ không được bấm trên 860.
   Khuyến nghị Agent 2: đo lại bằng ảnh chụp read-only hoặc tạm tắt nhánh popup.
2. `attack/geometry.FOUR_SIDES/THREE_SIDES` là toạ độ 1600 → mọi fallback deploy của
   `attacklogic.redeploy_missing` / `deploy_hidden_cards` / `deploy_zone._edge_ring` là no-op
   trên 860. AllTroops không bị ảnh hưởng (chỉ dùng ONNX ring), nhưng CSV/dragon fallback thì có.
3. `capital`, `ranked`, `war` chưa migrate toạ độ: hoặc đo lại, hoặc thêm vào
   `_disable_unmigrated_chores` (Agent 2 quyết định, cần ủy quyền vì là thay đổi chức năng).
4. `vision.py` còn ~5 nhánh `(w,h) != (860,732)` chết — dọn sau khi Agent 2/3 xác nhận không
   còn đường chạy màn hình khác.
5. `UPGRADE_*`, `WALL_*` đã trong 860 nhưng ~30 hằng không có caller (inventory AST) — Agent 2
   dọn cùng lúc với việc dựng lại Home Village.
6. Trạng thái recovery chồng chéo (`farming` state machine ↔ `recovery.run` ↔ `main` handoff ↔
   `error_popup_watcher`): Agent 1 chỉ lập bản đồ, **không gộp** (rủi ro cao, cần ủy quyền riêng).

## 7. File đã sửa

| File | Thay đổi |
|---|---|
| `source/fixed_points.py` | `GAME_WIDTH/HEIGHT/DPI/GAME_SIZE` + `is_native()`; `OCR_GAME_*` suy ra từ đó; comment contract |
| `source/adb.py` | import hằng native; `EXPECTED_SIZE/DPI` theo native; `check_screen_size()` dùng `is_native` + ERROR rõ ràng; `DISPLAY_MODES` chỉ còn `860x732` |
| `source/main.py` | hint startup: 860x732/160 thay 1600x900/300 |
| `source/startup.py` | LDPlayer/BlueStacks ghi 860x732/160 DPI (trước 1600x900/300) |
| `source/crb/devices.py` | picker: bỏ mode 1600, text native |
| `source/crb/form_window.py` | thông báo "Test connection" dùng `fp.is_native` + text native |
| `source/crb/translations_vi_window.py` | 3 chuỗi VI theo text mới |
| `tests/test_resolution_contract.py` | **mới**: 5 test khoá contract + danh sách legacy |

Không xóa file, không xóa template/model/profile/dữ liệu người dùng, không đổi baseline.

## 8. Test results

| Lệnh | Kết quả |
|---|---|
| `tests.test_resolution_contract` (mới) | **5 test OK** |
| `python -m unittest discover -s tests -t .` | **251 test OK** (246 → 251) |
| `tools/audit.py` | exit 0, `no new or worsened blocking violations vs baseline`, cycles=0, upward=0 |
| `benchmarks/bench.py` | exit 0 (`NO_BASELINE`/`INCONCLUSIVE`, không tuyên bố nhanh/chậm) |
| `tools/ci_smoke.py` | exit 0, form dựng được (picker 2 mục), 21 module import |
| `validate.bat` | **exit 0**, `ALL CHECKS PASSED` |
| `validate_runtime.bat` | **exit 0**, `RUNTIME VALIDATION PASSED_WITH_WARNING` — teardown native đã biết `0xC0000409` sau `app.quit()`, report đạt |
| `git diff --check` | 0 (`-c core.whitespace=cr-at-eol`; 0 dòng trailing space thật) |

Test mới khoá: một định nghĩa native duy nhất; `adb` dùng lại; `is_native` nhận cả `(w,h)`/`(h,w)`;
`check_screen_size` im lặng trên 860x732 và **ERROR có nội dung** trên 1600x900; và **không hằng
toạ độ nào mới được rơi ra ngoài 860x732** ngoài danh sách 24 legacy đã liệt kê.

Không chạy farm thật, không tap tài khoản thật; runtime chỉ dùng ADB stub + read-only đã được phép.

## 9. Risks

- `startup` ghi 860x732/160 vào LDPlayer/BlueStacks nhưng **chưa kiểm chứng trên phần cứng thật**
  (Agent 1 không có 2 emulator đó). Nếu key config sai, người dùng vẫn tự đặt tay được.
- Bỏ mode 1600x900 khỏi GUI: ai đang lưu `EMULATOR_DISPLAYS = 1600x900` sẽ về "dùng màn hình của
  giả lập" và bot dừng với lỗi rõ ràng nếu màn hình vẫn 1600 (đúng chủ ý, không còn tap sai im lặng).
- Danh sách `LEGACY_COORDINATES` là nợ **đã biết**; test chỉ chặn nợ **mới**, không sửa nợ cũ.
- `PIXEL_CHECKS`/`SELF_HEAL_LABELS` được miễn kiểm toạ độ (chứa offset tương đối + hằng tính toán),
  nên một điểm sai trong đó chưa bị test bắt.

## 10. Exit codes

`audit` 0 · `unittest` 0 (251) · `bench` 0 · `ci_smoke` 0 · `validate.bat` 0 ·
`validate_runtime.bat` 0 (`PASSED_WITH_WARNING`) · `git diff --check` 0.
