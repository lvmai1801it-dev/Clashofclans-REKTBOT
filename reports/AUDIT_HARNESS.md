# Engineering Harness V1.0 — Báo cáo audit

- Thời điểm chạy: 2026-12-09 12:05:09
- Python: 3.12.10  |  Nền tảng: win32
- Thư mục nguồn: `source/` (98 module, 1256 class/hàm, 254 import cấp module, 187 import trong hàm)
- Phạm vi chỉ mục: chỉ `source/`. `tools/` và `tests/` được đọc để kiểm tra hàm có được dùng hay không, nhưng không nằm trong chỉ mục.
- Chế độ: **chỉ đọc**. Không sửa `source/`, không chạy game, không kết nối tài khoản.

## 1. Tổng quan

| Chỉ số | Giá trị |
|---|---|
| Module Python | 98 |
| Class | 55 |
| Hàm / method | 1201 |
| Import nội bộ (cấp module) | 254 |
| Import trong hàm (lazy) | 187 |
| Vòng import | 0 |
| Import ngược tầng | 0 |
| Cặp logic trùng khít | 2 |
| Cặp logic đổi tên | 3 |
| Cặp gần giống | 12 |
| Import không dùng | 4 |
| Hàm không tham chiếu | 7 |

## 2. Kiến trúc tầng (Dune)

Quy ước: module chỉ được import cùng tầng hoặc tầng thấp hơn.

| Tầng | Package/Module |
|---|---|
| 0 | utils |
| 1 | autoit_ocr, cg_tree_gen, control, debug_dump, defaults, digit_ocr, fixed_points, ocr_regions, pixel_checks, stats, storage_checks |
| 2 | actions, adb, error_popup_watcher, scheduler, ui2_zoom, vision, zoomnorm |
| 3 | attack, battle_end, builder_base, capital, clangames, collect, donate, farming, gen_tree, helperhut, new_ui_intro, obstacles, profiles, ranked, recovery, rewards, smart, startup, supertroop, updates, upgrades, walls, war |
| 4 | crb, main, test_switch_cases, ui |

**Không có vòng import.**

**Không có import ngược tầng.**

## 3. Quy tắc và vi phạm

| Rule | Mức | Số vi phạm | Mới so với baseline |
|---|---|---|---|
| dune.import-cycle | error | 0 | 0 |
| dune.upward-dependency | error | 0 | 0 |
| dune.long-function | warn | 7 | 0 |
| dune.complexity | warn | 18 | 0 |
| dune.large-file | warn | 2 | 0 |
| dune.near-duplicate | warn | 12 | 0 |
| dune.lazy-import | info | 181 | 0 |
| dune.dead-code | warn | 7 | 0 |

### dune.long-function — Hàm dài hơn 120 dòng

- source/autoit_ocr.py:140 AutoItOcr.read (159 dòng)
- source/clangames.py:267 ClanGames.run (137 dòng)
- source/clangames.py:977 ClanGames.apply_cg_edit_if_needed (129 dòng)
- source/farming.py:110 run_farming (863 dòng)
- source/main.py:476 _check_compact_display (154 dòng)
- source/main.py:632 main (635 dòng)
- source/profiles/profile_manager.py:341 ProfileManager.calibrate_profiles (132 dòng)

### dune.complexity — Độ phức tạp vòng (cyclomatic) > 25

- source/adb.py:679 prepare_display (CC=32)
- source/attack/lootmax.py:509 _deploy_spells_and_abilities (CC=47)
- source/autoit_ocr.py:140 AutoItOcr.read (CC=28)
- source/clangames.py:267 ClanGames.run (CC=36)
- source/clangames.py:977 ClanGames.apply_cg_edit_if_needed (CC=30)
- source/crb/upgrade_debug.py:75 _UpgradeScanThread.run (CC=38)
- source/crb/widgets.py:498 MultiCheckTree._open (CC=29)
- source/farming.py:110 run_farming (CC=230)
- source/main.py:476 _check_compact_display (CC=36)
- source/main.py:632 main (CC=121)
- source/profiles/profile_manager.py:341 ProfileManager.calibrate_profiles (CC=33)
- source/updates/engine.py:869 _startup_hook (CC=26)
- source/upgrades.py:700 _run_tab (CC=44)
- source/vision.py:138 Vision.__init__ (CC=30)
- source/vision.py:236 Vision._detect_tabs_for_scale (CC=31)
- source/vision.py:944 Vision.detect_loot (CC=30)
- source/vision.py:1190 Vision.read_builders_free (CC=26)
- source/zoomnorm.py:138 normalize (CC=26)

### dune.large-file — File nguồn dài hơn 1500 dòng

- source/crb/form_window.py (1942 dòng)
- source/vision.py (1840 dòng)

### dune.near-duplicate — Cặp logic gần giống nhau (ứng viên, chưa hợp nhất)

- source/capital.py:63 _save <-> source/helperhut.py:43 _save (98%)
- source/adb.py:60 _require_adb_path <-> source/startup.py:48 _require_adb_path (97%)
- source/ocr_regions.py:534 read_attackbar_count <-> source/ocr_regions.py:560 read_attackbar_level (97%)
- source/crb/form_window.py:727 FormMainWindow._upg_sub_army <-> source/crb/form_window.py:740 FormMainWindow._upg_sub_equipment (96%)
- source/crb/form_window.py:727 FormMainWindow._upg_sub_army <-> source/crb/form_window.py:753 FormMainWindow._upg_sub_pet (96%)
- source/crb/form_window.py:740 FormMainWindow._upg_sub_equipment <-> source/crb/form_window.py:753 FormMainWindow._upg_sub_pet (96%)
- source/smart/events.py:68 load <-> source/smart/learn.py:39 history (94%)
- source/adb.py:46 _get_cached_adb_path <-> source/adb.py:53 _get_cached_target (92%)
- source/profiles/profile_manager.py:327 ProfileManager.list_profiles <-> source/profiles/profile_manager.py:582 ProfileManager.get_enabled_profiles (92%)
- source/error_popup_watcher.py:25 _imread_unicode_safe <-> source/vision.py:64 Vision._imread_unicode_safe (90%)
- source/profiles/shared_prefs.py:318 SharedPrefsManager._stop_game <-> source/profiles/shared_prefs.py:321 SharedPrefsManager._launch_game (88%)
- source/donate.py:83 find_donate_buttons <-> source/helperhut.py:58 _green_buttons (87%)

### dune.lazy-import — Import bên trong hàm (late binding; không tính vào vòng import)

- actions -> ui2_zoom (dòng 37)
- actions -> vision (dòng 179)
- adb -> control (dòng 132)
- adb -> control (dòng 477)
- adb -> startup (dòng 487)
- attack.air_dragon -> smart (dòng 52)
- attack.alltroops -> attack.lootmax (dòng 215)
- attack.attacklogic -> adb (dòng 566)
- attack.attacklogic -> attack (dòng 461)
- attack.attacklogic -> attack.redline (dòng 461)
- attack.attacklogic -> attack.geometry (dòng 462)
- attack.attacklogic -> attack.lootmax (dòng 618)
- attack.lootmax -> fixed_points (dòng 159)
- attack.lootmax -> attack.attacklogic (dòng 294)
- attack.lootmax -> battle_end (dòng 625)
- attack.lootmax -> attack (dòng 340)
- attack.lootmax -> attack.attacklogic (dòng 340)
- attack.lootmax -> attack.geometry (dòng 341)
- attack.lootmax -> attack.attacklogic (dòng 613)
- autoit_ocr -> utils.runtime_paths (dòng 444)
- builder_base -> collect (dòng 327)
- builder_base -> upgrades (dòng 328)
- builder_base -> collect (dòng 340)
- builder_base -> ocr_regions (dòng 364)
- builder_base -> storage_checks (dòng 365)
- builder_base -> attack (dòng 106)
- builder_base -> attack.deploy_zone (dòng 106)
- capital -> ui2_zoom (dòng 107)
- capital -> adb (dòng 171)
- clangames -> main (dòng 849)
- … và 151 mục nữa (đầy đủ trong `reports/audit_findings.json`).

### dune.dead-code — Hàm cấp module không được tham chiếu

- source/actions.py:244 scroll_down
- source/actions.py:248 scroll_up
- source/crb/widgets.py:18 set_reduce_motion
- source/ocr_regions.py:585 read_attackbar
- source/pixel_checks.py:52 pixel_distance
- source/pixel_checks.py:71 check_all
- source/storage_checks.py:93 is_loot_full_now

## 4. Ứng viên trùng lặp logic

Ngưỡng gần giống: **85%**. Chuẩn hoá giữ nguyên hằng số, toán tử, tên API (thuộc tính và hàm được gọi) và tác dụng phụ; chỉ xoá tên biến cục bộ. Đây là **ứng viên để xem xét**, không tự động hợp nhất.

### 4.1 Trùng khít (giống từng byte)

| Cụm | File: dòng | Hàm | Đề xuất |
|---|---|---|---|
| 1 | source/crb/widgets.py:175 | Stepper.value | Hợp nhất vào một chỗ (trùng khít) |
| 1 | source/crb/widgets.py:284 | MultiCheck.value | Hợp nhất vào một chỗ (trùng khít) |
| 1 | source/crb/widgets.py:470 | MultiCheckTree.value | Hợp nhất vào một chỗ (trùng khít) |
| 2 | source/crb/widgets.py:287 | MultiCheck.setValue | Hợp nhất vào một chỗ (trùng khít) |
| 2 | source/crb/widgets.py:473 | MultiCheckTree.setValue | Hợp nhất vào một chỗ (trùng khít) |

### 4.2 Cùng logic, khác tên hàm/biến

| Cụm | File: dòng | Hàm | Đề xuất |
|---|---|---|---|
| 1 | source/utils/runtime_paths.py:41 | resolve_writable_path | Hợp nhất nếu cùng mục đích; kiểm tra tham số trước |
| 1 | source/utils/runtime_paths.py:77 | resolve_external_resource_path | Hợp nhất nếu cùng mục đích; kiểm tra tham số trước |
| 2 | source/vision.py:361 | Vision.grab | Hợp nhất nếu cùng mục đích; kiểm tra tham số trước |
| 2 | source/vision.py:364 | Vision.grab_full | Hợp nhất nếu cùng mục đích; kiểm tra tham số trước |
| 3 | source/walls.py:103 | cost_region_from_gold_button | Hợp nhất nếu cùng mục đích; kiểm tra tham số trước |
| 3 | source/walls.py:107 | cost_region_from_elixir_button | Hợp nhất nếu cùng mục đích; kiểm tra tham số trước |

### 4.3 Logic gần giống

| Mức giống | A | B | Đề xuất |
|---|---|---|---|
| 98% | source/capital.py:63 `_save` | source/helperhut.py:43 `_save` | Xem xét hợp nhất |
| 97% | source/adb.py:60 `_require_adb_path` | source/startup.py:48 `_require_adb_path` | Xem xét hợp nhất |
| 97% | source/ocr_regions.py:534 `read_attackbar_count` | source/ocr_regions.py:560 `read_attackbar_level` | Xem xét hợp nhất |
| 96% | source/crb/form_window.py:727 `FormMainWindow._upg_sub_army` | source/crb/form_window.py:740 `FormMainWindow._upg_sub_equipment` | Xem xét hợp nhất |
| 96% | source/crb/form_window.py:727 `FormMainWindow._upg_sub_army` | source/crb/form_window.py:753 `FormMainWindow._upg_sub_pet` | Xem xét hợp nhất |
| 96% | source/crb/form_window.py:740 `FormMainWindow._upg_sub_equipment` | source/crb/form_window.py:753 `FormMainWindow._upg_sub_pet` | Xem xét hợp nhất |
| 94% | source/smart/events.py:68 `load` | source/smart/learn.py:39 `history` | Kiểm tra thủ công |
| 92% | source/adb.py:46 `_get_cached_adb_path` | source/adb.py:53 `_get_cached_target` | Kiểm tra thủ công |
| 92% | source/profiles/profile_manager.py:327 `ProfileManager.list_profiles` | source/profiles/profile_manager.py:582 `ProfileManager.get_enabled_profiles` | Kiểm tra thủ công |
| 90% | source/error_popup_watcher.py:25 `_imread_unicode_safe` | source/vision.py:64 `Vision._imread_unicode_safe` | Kiểm tra thủ công |
| 88% | source/profiles/shared_prefs.py:318 `SharedPrefsManager._stop_game` | source/profiles/shared_prefs.py:321 `SharedPrefsManager._launch_game` | Kiểm tra thủ công |
| 87% | source/donate.py:83 `find_donate_buttons` | source/helperhut.py:58 `_green_buttons` | Kiểm tra thủ công |

*Giới hạn đã kiểm: phép dò chỉ so khớp **toàn hàm**. Hai hàm lớn dùng chung một khối câu lệnh giống nhau bên trong thì không bị bắt — kiểm tra thủ công thấy phần lớn ở các hàm dựng UI trong `crb/form_window.py` (cùng khuôn "tạo tab + row"), nên đọc thêm khi sửa các file đó.*

## 5. Code dư thừa

### 5.1 Import không dùng

| File | Dòng | Tên |
|---|---|---|
| source/attack/deploy_zone.py | 61 | onnxruntime |
| source/attack/geometry.py | 5 | FOUR_SIDES |
| source/crb/icons.py | 2 | QSize |
| source/crb/schema.py | 6 | STRATEGY_HELP |

### 5.2 Hàm cấp module không được tham chiếu

`confirmed` = không xuất hiện ở bất kỳ file .py nào (source/tools/tests/benchmarks/runtime); `documented` = còn được nhắc trong docs/CHANGELOG nên có thể là API gọi tay.

| File | Dòng | Tên | Mức |
|---|---|---|---|
| source/actions.py | 244 | scroll_down | documented |
| source/actions.py | 248 | scroll_up | documented |
| source/crb/widgets.py | 18 | set_reduce_motion | confirmed |
| source/ocr_regions.py | 585 | read_attackbar | documented |
| source/pixel_checks.py | 52 | pixel_distance | documented |
| source/pixel_checks.py | 71 | check_all | documented |
| source/storage_checks.py | 93 | is_loot_full_now | documented |

## 6. Quyền sở hữu trạng thái và cấu hình

- Số lượt đọc config key: **147**.
- Config key được đọc bởi nhiều module: **21**.

| Config key | Module đọc |
|---|---|
| APP_LAUNCH_DIR | attack.csv_script, ui2_zoom, utils.runtime_paths |
| AUTO_UPGRADE_KEEP_BUILDERS | crb.upgrade_debug, upgrades |
| AUTO_UPGRADE_TYPES | crb.form_window, upgrades |
| BB_ONLY | farming, main |
| CG_SELECTED_CHALLENGES | clangames, crb.form_window |
| CG_TROOP_CHALLENGES | clangames, main |
| CSV_ATTACK_SCRIPT | attack.csv_script, crb.form_window, war |
| EMULATOR_DISPLAYS | adb, crb.store |
| EMULATOR_IP | crb.form_window, crb.store, main |
| EMULATOR_PORT | crb.form_window, crb.store, main |
| EMULATOR_SELECTION | crb.form_window, crb.store |
| MULTI_VILLAGE_ENABLED | clangames, crb.form_window, farming, main, scheduler, smart.economy |
| SCHED_BREAKS_ENABLED | crb.form_window, scheduler |
| SELECTED_ARMY_SLOT | clangames, farming |
| SELECTED_ATTACK_STRATEGY | clangames, crb.form_window, farming, ranked, war |
| START_PROFILE | main, profiles.profile_manager |
| SWITCH_ON_BUILDERS_BUSY | farming, test_switch_cases |
| SWITCH_ON_LOOT_FULL | farming, smart.economy, test_switch_cases |
| UPGRADE_WALLS | farming, smart.economy |
| VILLAGE_COUNT | main, profiles.profile_manager |
| VILLAGE_SWITCH_MINUTES | farming, main, test_switch_cases |

### 6.1 Trạng thái cấp module bị ghi từ nhiều module

Không có biến cấp module nào bị ghi từ nhiều module.

*Giới hạn: phép dò này chỉ thấy biến được ghi qua câu lệnh `global X` trong chính module sở hữu. Việc sửa nội dung một dict/list của module khác (ví dụ `main.some_set.clear()`) không bị tính là "ghi" — cần đọc code khi nghi ngờ.*

## 7. Chỉ mục symbol (đầy đủ trong `reports/audit_index.json`)

| File: dòng | Hàm | Dòng | CC |
|---|---|---|---|
| source/farming.py:110 | run_farming | 863 | 230 |
| source/main.py:632 | main | 635 | 121 |
| source/autoit_ocr.py:140 | AutoItOcr.read | 159 | 28 |
| source/main.py:476 | _check_compact_display | 154 | 36 |
| source/clangames.py:267 | ClanGames.run | 137 | 36 |
| source/profiles/profile_manager.py:341 | ProfileManager.calibrate_profiles | 132 | 33 |
| source/clangames.py:977 | ClanGames.apply_cg_edit_if_needed | 129 | 30 |
| source/walls.py:401 | upgrade_walls | 117 | 24 |
| source/clangames.py:558 | ClanGames._handle_cg_troops | 114 | 21 |
| source/attack/lootmax.py:509 | _deploy_spells_and_abilities | 112 | 47 |
| source/upgrades.py:700 | _run_tab | 101 | 44 |
| source/crb/form_window.py:1114 | FormMainWindow._tab_system | 100 | 3 |
| source/crb/widgets.py:498 | MultiCheckTree._open | 97 | 29 |
| source/crb/template_tool.py:322 | TemplateToolDialog._build_capture_panel | 95 | 1 |
| source/upgrades.py:584 | _try_card | 93 | 20 |
| source/zoomnorm.py:138 | normalize | 93 | 26 |
| source/vision.py:138 | Vision.__init__ | 92 | 30 |
| source/crb/upgrade_debug.py:75 | _UpgradeScanThread.run | 90 | 38 |
| source/attack/air_dragon.py:30 | run_air_attack | 89 | 13 |
| source/profiles/profile_manager.py:493 | ProfileManager.switch_to_profile | 88 | 20 |

## 8. Đề xuất xử lý (chưa thực hiện)

Ưu tiên theo rủi ro, không theo số lượng:

1. **Vòng import / import ngược tầng** — hiện bằng 0. Từ nay không tạo vòng mới; cần phá vòng thì import trong hàm và chấp nhận nó hiện ở mục `dune.lazy-import`.
2. **Ứng viên trùng lặp** — chỉ hợp nhất khi có test hồi quy cho cả hai nơi gọi; ưu tiên các cặp trùng khít trước.
3. **Hàm dài / độ phức tạp cao** — tách theo trạng thái khi có test; không tách cơ học.
4. **Import không dùng** — xoá từng cái một, chạy `validate.bat` sau mỗi lần.

Cụ thể từ dữ liệu lần này:

- **2 cụm trùng khít** (mục 4.1): cùng một hàm chép nguyên sang module khác. Gom về một chỗ là thay đổi nhỏ, ít rủi ro nhất.
- **`run_farming` / `main`**: độ phức tạp cao nhất và là trọng tâm của mọi thay đổi. Chỉ tách khi đã có test cho trạng thái được tách.

Thứ tự an toàn: thêm test cho hành vi hiện tại → sửa nhỏ → `validate.bat` → lặp lại. Không gộp nhiều thay đổi kiến trúc trong một lần.

---

*Sinh bởi `tools/audit.py` (Engineering Harness V1.0).*