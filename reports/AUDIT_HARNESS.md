# Engineering Harness V1.0 — Báo cáo audit

- Thời điểm chạy: 2026-12-09 11:28:38
- Python: 3.12.10  |  Nền tảng: win32
- Thư mục nguồn: `source/` (99 module, 1286 class/hàm, 251 import cấp module, 189 import trong hàm)
- Phạm vi chỉ mục: chỉ `source/`. `tools/` và `tests/` được đọc để kiểm tra hàm có được dùng hay không, nhưng không nằm trong chỉ mục.
- Chế độ: **chỉ đọc**. Không sửa `source/`, không chạy game, không kết nối tài khoản.

## 1. Tổng quan

| Chỉ số | Giá trị |
|---|---|
| Module Python | 99 |
| Class | 55 |
| Hàm / method | 1231 |
| Import nội bộ (cấp module) | 251 |
| Import trong hàm (lazy) | 189 |
| Vòng import | 0 |
| Import ngược tầng | 0 |
| Cặp logic trùng khít | 5 |
| Cặp logic đổi tên | 3 |
| Cặp gần giống | 36 |
| Import không dùng | 59 |
| Hàm không tham chiếu | 32 |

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
| dune.near-duplicate | warn | 36 | 0 |
| dune.lazy-import | info | 183 | 0 |
| dune.dead-code | warn | 32 | 0 |

### dune.long-function — Hàm dài hơn 120 dòng

- source/autoit_ocr.py:140 AutoItOcr.read (159 dòng)
- source/clangames.py:267 ClanGames.run (137 dòng)
- source/clangames.py:977 ClanGames.apply_cg_edit_if_needed (129 dòng)
- source/farming.py:111 run_farming (863 dòng)
- source/main.py:477 _check_compact_display (154 dòng)
- source/main.py:633 main (635 dòng)
- source/profiles/profile_manager.py:341 ProfileManager.calibrate_profiles (132 dòng)

### dune.complexity — Độ phức tạp vòng (cyclomatic) > 25

- source/adb.py:730 prepare_display (CC=32)
- source/attack/lootmax.py:509 _deploy_spells_and_abilities (CC=47)
- source/autoit_ocr.py:140 AutoItOcr.read (CC=28)
- source/clangames.py:267 ClanGames.run (CC=36)
- source/clangames.py:977 ClanGames.apply_cg_edit_if_needed (CC=30)
- source/crb/upgrade_debug.py:75 _UpgradeScanThread.run (CC=38)
- source/crb/widgets.py:498 MultiCheckTree._open (CC=29)
- source/farming.py:111 run_farming (CC=230)
- source/main.py:477 _check_compact_display (CC=36)
- source/main.py:633 main (CC=121)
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
- source/vision.py (1862 dòng)

### dune.near-duplicate — Cặp logic gần giống nhau (ứng viên, chưa hợp nhất)

- source/vision.py:1253 Vision.find_treasure_hunt <-> source/vision.py:1267 Vision.find_treasure_chest (98%)
- source/capital.py:71 _save <-> source/helperhut.py:43 _save (98%)
- source/adb.py:88 _require_adb_path <-> source/startup.py:76 _require_adb_path (97%)
- source/ocr_regions.py:554 read_attackbar_count <-> source/ocr_regions.py:580 read_attackbar_level (97%)
- source/adb.py:614 tap <-> source/adb.py:622 tap_small (96%)
- source/crb/form_window.py:727 FormMainWindow._upg_sub_army <-> source/crb/form_window.py:740 FormMainWindow._upg_sub_equipment (96%)
- source/crb/form_window.py:727 FormMainWindow._upg_sub_army <-> source/crb/form_window.py:753 FormMainWindow._upg_sub_pet (96%)
- source/crb/form_window.py:740 FormMainWindow._upg_sub_equipment <-> source/crb/form_window.py:753 FormMainWindow._upg_sub_pet (96%)
- source/walls.py:104 cost_region_from_gold_button <-> source/walls.py:122 cost_region_from_add_button (96%)
- source/walls.py:113 cost_region_from_elixir_button <-> source/walls.py:122 cost_region_from_add_button (96%)
- source/capital.py:58 due <-> source/collect.py:39 due (96%)
- source/capital.py:58 due <-> source/helperhut.py:39 due (96%)
- source/capital.py:58 due <-> source/obstacles.py:36 due (96%)
- source/capital.py:58 due <-> source/rewards.py:29 due (96%)
- source/collect.py:39 due <-> source/helperhut.py:39 due (96%)
- source/collect.py:39 due <-> source/obstacles.py:36 due (96%)
- source/collect.py:39 due <-> source/rewards.py:29 due (96%)
- source/helperhut.py:39 due <-> source/obstacles.py:36 due (96%)
- source/helperhut.py:39 due <-> source/rewards.py:29 due (96%)
- source/obstacles.py:36 due <-> source/rewards.py:29 due (96%)
- source/smart/events.py:68 load <-> source/smart/learn.py:39 history (94%)
- source/adb.py:74 _get_cached_adb_path <-> source/adb.py:81 _get_cached_target (92%)
- source/builder_base.py:82 due <-> source/capital.py:58 due (92%)
- source/builder_base.py:82 due <-> source/collect.py:39 due (92%)
- source/builder_base.py:82 due <-> source/helperhut.py:39 due (92%)
- source/builder_base.py:82 due <-> source/obstacles.py:36 due (92%)
- source/builder_base.py:82 due <-> source/rewards.py:29 due (92%)
- source/profiles/profile_manager.py:327 ProfileManager.list_profiles <-> source/profiles/profile_manager.py:582 ProfileManager.get_enabled_profiles (92%)
- source/error_popup_watcher.py:25 _imread_unicode_safe <-> source/vision.py:64 Vision._imread_unicode_safe (90%)
- source/capital.py:58 due <-> source/supertroop.py:44 due (88%)
- source/collect.py:39 due <-> source/supertroop.py:44 due (88%)
- source/helperhut.py:39 due <-> source/supertroop.py:44 due (88%)
- source/obstacles.py:36 due <-> source/supertroop.py:44 due (88%)
- source/rewards.py:29 due <-> source/supertroop.py:44 due (88%)
- source/profiles/shared_prefs.py:318 SharedPrefsManager._stop_game <-> source/profiles/shared_prefs.py:321 SharedPrefsManager._launch_game (88%)
- source/donate.py:84 find_donate_buttons <-> source/helperhut.py:58 _green_buttons (87%)

### dune.lazy-import — Import bên trong hàm (late binding; không tính vào vòng import)

- actions -> ui2_zoom (dòng 46)
- actions -> vision (dòng 188)
- adb -> utils.runtime_paths (dòng 42)
- adb -> control (dòng 175)
- adb -> control (dòng 520)
- adb -> startup (dòng 530)
- attack.air_dragon -> smart (dòng 52)
- attack.alltroops -> attack.lootmax (dòng 215)
- attack.attacklogic -> adb (dòng 638)
- attack.attacklogic -> attack (dòng 533)
- attack.attacklogic -> attack.redline (dòng 533)
- attack.attacklogic -> attack.geometry (dòng 534)
- attack.attacklogic -> attack.lootmax (dòng 690)
- attack.lootmax -> fixed_points (dòng 159)
- attack.lootmax -> attack.attacklogic (dòng 294)
- attack.lootmax -> battle_end (dòng 625)
- attack.lootmax -> attack (dòng 340)
- attack.lootmax -> attack.attacklogic (dòng 340)
- attack.lootmax -> attack.geometry (dòng 341)
- attack.lootmax -> attack.attacklogic (dòng 613)
- autoit_ocr -> utils.runtime_paths (dòng 444)
- builder_base -> collect (dòng 338)
- builder_base -> upgrades (dòng 339)
- builder_base -> collect (dòng 351)
- builder_base -> ocr_regions (dòng 375)
- builder_base -> storage_checks (dòng 376)
- builder_base -> attack (dòng 117)
- builder_base -> attack.deploy_zone (dòng 117)
- capital -> ui2_zoom (dòng 115)
- capital -> adb (dòng 179)
- … và 153 mục nữa (đầy đủ trong `reports/audit_findings.json`).

### dune.dead-code — Hàm cấp module không được tham chiếu

- source/actions.py:28 open_home_menu
- source/actions.py:243 click_army_bar
- source/actions.py:261 scroll_down
- source/actions.py:265 scroll_up
- source/adb.py:134 get_device_addr
- source/adb.py:622 tap_small
- source/attack/attacklogic.py:144 adjacent_side
- source/attack/attacklogic.py:227 choose_event_troop_side
- source/attack/attacklogic.py:411 quake_targets
- source/attack/attacklogic.py:429 deploy_quakes
- source/attack/attacklogic.py:443 deploy_event_troops
- source/attack/threeside_coords.py:30 generate_perimeter_coords
- source/crb/theme.py:96 apply_palette
- source/crb/theme.py:114 base_font
- source/crb/theme.py:120 stylesheet
- source/crb/widgets.py:18 set_reduce_motion
- source/ocr_regions.py:605 read_attackbar
- source/pixel_checks.py:34 _rgb
- source/pixel_checks.py:64 pixel_distance
- source/pixel_checks.py:83 check_all
- source/smart/events.py:124 latest_html
- source/smart/farm.py:93 stop_all
- source/storage_checks.py:93 is_loot_full_now
- source/storage_checks.py:128 is_bb_full_now
- source/ui2_zoom.py:186 swipe_ui2
- source/ui2_zoom.py:205 drag_ui2
- source/updates/client.py:378 report_started
- source/utils/runtime_paths.py:91 cleanup_stale_onefile_tempdirs
- source/utils/update_checker.py:12 build_window_title
- source/walls.py:122 cost_region_from_add_button
- source/walls.py:168 _wall_name_visible
- source/walls.py:234 find_wall_adjust_buttons

## 4. Ứng viên trùng lặp logic

Ngưỡng gần giống: **85%**. Chuẩn hoá giữ nguyên hằng số, toán tử, tên API (thuộc tính và hàm được gọi) và tác dụng phụ; chỉ xoá tên biến cục bộ. Đây là **ứng viên để xem xét**, không tự động hợp nhất.

### 4.1 Trùng khít (giống từng byte)

| Cụm | File: dòng | Hàm | Đề xuất |
|---|---|---|---|
| 1 | source/adb.py:38 | _adb_candidates | Hợp nhất vào một chỗ (trùng khít) |
| 1 | source/startup.py:45 | _adb_candidates | Hợp nhất vào một chỗ (trùng khít) |
| 2 | source/adb.py:55 | _resolve_adb_path | Hợp nhất vào một chỗ (trùng khít) |
| 2 | source/startup.py:62 | _resolve_adb_path | Hợp nhất vào một chỗ (trùng khít) |
| 3 | source/builder_base.py:90 | _wait | Hợp nhất vào một chỗ (trùng khít) |
| 3 | source/capital.py:62 | _wait | Hợp nhất vào một chỗ (trùng khít) |
| 3 | source/ranked.py:134 | _wait | Hợp nhất vào một chỗ (trùng khít) |
| 4 | source/crb/widgets.py:175 | Stepper.value | Hợp nhất vào một chỗ (trùng khít) |
| 4 | source/crb/widgets.py:284 | MultiCheck.value | Hợp nhất vào một chỗ (trùng khít) |
| 4 | source/crb/widgets.py:470 | MultiCheckTree.value | Hợp nhất vào một chỗ (trùng khít) |
| 5 | source/crb/widgets.py:287 | MultiCheck.setValue | Hợp nhất vào một chỗ (trùng khít) |
| 5 | source/crb/widgets.py:473 | MultiCheckTree.setValue | Hợp nhất vào một chỗ (trùng khít) |

### 4.2 Cùng logic, khác tên hàm/biến

| Cụm | File: dòng | Hàm | Đề xuất |
|---|---|---|---|
| 1 | source/utils/runtime_paths.py:41 | resolve_writable_path | Hợp nhất nếu cùng mục đích; kiểm tra tham số trước |
| 1 | source/utils/runtime_paths.py:48 | resolve_external_resource_path | Hợp nhất nếu cùng mục đích; kiểm tra tham số trước |
| 2 | source/vision.py:361 | Vision.grab | Hợp nhất nếu cùng mục đích; kiểm tra tham số trước |
| 2 | source/vision.py:364 | Vision.grab_full | Hợp nhất nếu cùng mục đích; kiểm tra tham số trước |
| 3 | source/walls.py:104 | cost_region_from_gold_button | Hợp nhất nếu cùng mục đích; kiểm tra tham số trước |
| 3 | source/walls.py:113 | cost_region_from_elixir_button | Hợp nhất nếu cùng mục đích; kiểm tra tham số trước |

### 4.3 Logic gần giống

| Mức giống | A | B | Đề xuất |
|---|---|---|---|
| 98% | source/vision.py:1253 `Vision.find_treasure_hunt` | source/vision.py:1267 `Vision.find_treasure_chest` | Xem xét hợp nhất |
| 98% | source/capital.py:71 `_save` | source/helperhut.py:43 `_save` | Xem xét hợp nhất |
| 97% | source/adb.py:88 `_require_adb_path` | source/startup.py:76 `_require_adb_path` | Xem xét hợp nhất |
| 97% | source/ocr_regions.py:554 `read_attackbar_count` | source/ocr_regions.py:580 `read_attackbar_level` | Xem xét hợp nhất |
| 96% | source/adb.py:614 `tap` | source/adb.py:622 `tap_small` | Xem xét hợp nhất |
| 96% | source/crb/form_window.py:727 `FormMainWindow._upg_sub_army` | source/crb/form_window.py:740 `FormMainWindow._upg_sub_equipment` | Xem xét hợp nhất |
| 96% | source/crb/form_window.py:727 `FormMainWindow._upg_sub_army` | source/crb/form_window.py:753 `FormMainWindow._upg_sub_pet` | Xem xét hợp nhất |
| 96% | source/crb/form_window.py:740 `FormMainWindow._upg_sub_equipment` | source/crb/form_window.py:753 `FormMainWindow._upg_sub_pet` | Xem xét hợp nhất |
| 96% | source/walls.py:104 `cost_region_from_gold_button` | source/walls.py:122 `cost_region_from_add_button` | Xem xét hợp nhất |
| 96% | source/walls.py:113 `cost_region_from_elixir_button` | source/walls.py:122 `cost_region_from_add_button` | Xem xét hợp nhất |
| 96% | source/capital.py:58 `due` | source/collect.py:39 `due` | Xem xét hợp nhất |
| 96% | source/capital.py:58 `due` | source/helperhut.py:39 `due` | Xem xét hợp nhất |
| 96% | source/capital.py:58 `due` | source/obstacles.py:36 `due` | Xem xét hợp nhất |
| 96% | source/capital.py:58 `due` | source/rewards.py:29 `due` | Xem xét hợp nhất |
| 96% | source/collect.py:39 `due` | source/helperhut.py:39 `due` | Xem xét hợp nhất |
| 96% | source/collect.py:39 `due` | source/obstacles.py:36 `due` | Xem xét hợp nhất |
| 96% | source/collect.py:39 `due` | source/rewards.py:29 `due` | Xem xét hợp nhất |
| 96% | source/helperhut.py:39 `due` | source/obstacles.py:36 `due` | Xem xét hợp nhất |
| 96% | source/helperhut.py:39 `due` | source/rewards.py:29 `due` | Xem xét hợp nhất |
| 96% | source/obstacles.py:36 `due` | source/rewards.py:29 `due` | Xem xét hợp nhất |
| 94% | source/smart/events.py:68 `load` | source/smart/learn.py:39 `history` | Kiểm tra thủ công |
| 92% | source/adb.py:74 `_get_cached_adb_path` | source/adb.py:81 `_get_cached_target` | Kiểm tra thủ công |
| 92% | source/builder_base.py:82 `due` | source/capital.py:58 `due` | Kiểm tra thủ công |
| 92% | source/builder_base.py:82 `due` | source/collect.py:39 `due` | Kiểm tra thủ công |
| 92% | source/builder_base.py:82 `due` | source/helperhut.py:39 `due` | Kiểm tra thủ công |
| 92% | source/builder_base.py:82 `due` | source/obstacles.py:36 `due` | Kiểm tra thủ công |
| 92% | source/builder_base.py:82 `due` | source/rewards.py:29 `due` | Kiểm tra thủ công |
| 92% | source/profiles/profile_manager.py:327 `ProfileManager.list_profiles` | source/profiles/profile_manager.py:582 `ProfileManager.get_enabled_profiles` | Kiểm tra thủ công |
| 90% | source/error_popup_watcher.py:25 `_imread_unicode_safe` | source/vision.py:64 `Vision._imread_unicode_safe` | Kiểm tra thủ công |
| 88% | source/capital.py:58 `due` | source/supertroop.py:44 `due` | Kiểm tra thủ công |
| 88% | source/collect.py:39 `due` | source/supertroop.py:44 `due` | Kiểm tra thủ công |
| 88% | source/helperhut.py:39 `due` | source/supertroop.py:44 `due` | Kiểm tra thủ công |
| 88% | source/obstacles.py:36 `due` | source/supertroop.py:44 `due` | Kiểm tra thủ công |
| 88% | source/rewards.py:29 `due` | source/supertroop.py:44 `due` | Kiểm tra thủ công |
| 88% | source/profiles/shared_prefs.py:318 `SharedPrefsManager._stop_game` | source/profiles/shared_prefs.py:321 `SharedPrefsManager._launch_game` | Kiểm tra thủ công |
| 87% | source/donate.py:84 `find_donate_buttons` | source/helperhut.py:58 `_green_buttons` | Kiểm tra thủ công |

## 5. Code dư thừa

### 5.1 Import không dùng

| File | Dòng | Tên |
|---|---|---|
| source/attack/deploy_zone.py | 61 | onnxruntime |
| source/attack/geometry.py | 5 | FOUR_SIDES |
| source/builder_base.py | 19 | np |
| source/builder_base.py | 26 | BB_BOAT_REGION |
| source/builder_base.py | 26 | BB_CORNER_PANS |
| source/clangames.py | 14 | resolve_resource_path |
| source/collect.py | 17 | BB_CART_SEARCH |
| source/crb/form_window.py | 15 | QColor |
| source/crb/form_window.py | 16 | QApplication |
| source/crb/icons.py | 2 | QSize |
| source/crb/schema.py | 6 | STRATEGY_HELP |
| source/crb/template_tool.py | 9 | os |
| source/crb/template_tool.py | 38 | load_image_gray |
| source/crb/template_tool.py | 39 | resolve_writable_path |
| source/donate.py | 19 | DONATED_STRIP |
| source/farming.py | 12 | random |
| source/helperhut.py | 18 | swipe |
| source/helperhut.py | 19 | zoom_out |
| source/helperhut.py | 22 | LIST_SCROLL |
| source/main.py | 6 | random |
| source/main.py | 17 | click_point |
| source/ocr_regions.py | 30 | GAME_WIDTH |
| source/ocr_regions.py | 30 | GAME_HEIGHT |
| source/ocr_regions.py | 30 | DEFAULT_HEIGHT |
| source/ocr_regions.py | 30 | BOTTOM_OFFSET_Y |
| source/ocr_regions.py | 30 | MID_OFFSET_Y |
| source/ocr_regions.py | 30 | HOME_GEMS_NO_DE |
| source/ocr_regions.py | 30 | REPORT_BONUS |
| source/ocr_regions.py | 30 | ARMY_CAMP_LEFTOVER |
| source/ocr_regions.py | 30 | GOB_BUILDER_REGION |
| source/ocr_regions.py | 30 | CC_TROOP_AREA |
| source/ocr_regions.py | 30 | CC_TROOP_QUANTITY_Y |
| source/ocr_regions.py | 30 | SPELL_LEVEL_CROP |
| source/ocr_regions.py | 30 | PET_LEVEL_CROP |
| source/ocr_regions.py | 30 | TROOP_COUNT_SMALL_CROP |
| source/ocr_regions.py | 30 | TROOP_COUNT_BIG_CROP |
| source/ocr_regions.py | 30 | UPGRADE_TIME |
| source/ocr_regions.py | 30 | CLOUD_SEARCH |
| source/ocr_regions.py | 30 | CLOUD_FAIL |
| source/ocr_regions.py | 30 | BUILDING_NAME |
| source/ocr_regions.py | 30 | BUILDING_NAME_ALT |
| source/pixel_checks.py | 22 | np |
| source/pixel_checks.py | 24 | BOTTOM_OFFSET_Y |
| source/pixel_checks.py | 24 | MID_OFFSET_Y |
| source/smart/basereader.py | 10 | FOUR_SIDES |
| source/supertroop.py | 16 | zoom_out |
| source/supertroop.py | 19 | BARREL_SEARCH |
| source/supertroop.py | 19 | COUNTER_REGION |
| source/supertroop.py | 19 | CLOSE_REGION |
| source/supertroop.py | 19 | CARD_COLUMNS |
| source/supertroop.py | 19 | CARD_ROWS |
| source/test_switch_cases.py | 3 | farming |
| source/walls.py | 3 | math |
| source/walls.py | 14 | WALL_ACTION_REGION |
| source/walls.py | 14 | WALL_NAME_REGION |
| source/walls.py | 14 | WALL_CONFIRM_TITLE_REGION |
| source/walls.py | 14 | WALL_BATCH_TITLE_REGION |
| source/walls.py | 14 | WALL_BATCH_OKAY_REGION |
| source/war.py | 15 | click_point |

### 5.2 Hàm cấp module không được tham chiếu

| File | Dòng | Tên |
|---|---|---|
| source/actions.py | 28 | open_home_menu |
| source/actions.py | 243 | click_army_bar |
| source/actions.py | 261 | scroll_down |
| source/actions.py | 265 | scroll_up |
| source/adb.py | 134 | get_device_addr |
| source/adb.py | 622 | tap_small |
| source/attack/attacklogic.py | 144 | adjacent_side |
| source/attack/attacklogic.py | 227 | choose_event_troop_side |
| source/attack/attacklogic.py | 411 | quake_targets |
| source/attack/attacklogic.py | 429 | deploy_quakes |
| source/attack/attacklogic.py | 443 | deploy_event_troops |
| source/attack/threeside_coords.py | 30 | generate_perimeter_coords |
| source/crb/theme.py | 96 | apply_palette |
| source/crb/theme.py | 114 | base_font |
| source/crb/theme.py | 120 | stylesheet |
| source/crb/widgets.py | 18 | set_reduce_motion |
| source/ocr_regions.py | 605 | read_attackbar |
| source/pixel_checks.py | 34 | _rgb |
| source/pixel_checks.py | 64 | pixel_distance |
| source/pixel_checks.py | 83 | check_all |
| source/smart/events.py | 124 | latest_html |
| source/smart/farm.py | 93 | stop_all |
| source/storage_checks.py | 93 | is_loot_full_now |
| source/storage_checks.py | 128 | is_bb_full_now |
| source/ui2_zoom.py | 186 | swipe_ui2 |
| source/ui2_zoom.py | 205 | drag_ui2 |
| source/updates/client.py | 378 | report_started |
| source/utils/runtime_paths.py | 91 | cleanup_stale_onefile_tempdirs |
| source/utils/update_checker.py | 12 | build_window_title |
| source/walls.py | 122 | cost_region_from_add_button |
| source/walls.py | 168 | _wall_name_visible |
| source/walls.py | 234 | find_wall_adjust_buttons |

## 6. Quyền sở hữu trạng thái và cấu hình

- Số lượt đọc config key: **153**.
- Config key được đọc bởi nhiều module: **22**.

| Config key | Module đọc |
|---|---|
| APP_LAUNCH_DIR | attack.csv_script, ui2_zoom, utils.runtime_paths |
| AUTO_UPGRADE_KEEP_BUILDERS | crb.upgrade_debug, upgrades |
| AUTO_UPGRADE_TYPES | crb.form_window, upgrades |
| BB_ONLY | farming, main |
| CG_SELECTED_CHALLENGES | clangames, crb.form_window |
| CG_TROOP_CHALLENGES | clangames, main |
| COLLECT_RESOURCES | builder_base, collect |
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
| source/farming.py:111 | run_farming | 863 | 230 |
| source/main.py:633 | main | 635 | 121 |
| source/autoit_ocr.py:140 | AutoItOcr.read | 159 | 28 |
| source/main.py:477 | _check_compact_display | 154 | 36 |
| source/clangames.py:267 | ClanGames.run | 137 | 36 |
| source/profiles/profile_manager.py:341 | ProfileManager.calibrate_profiles | 132 | 33 |
| source/clangames.py:977 | ClanGames.apply_cg_edit_if_needed | 129 | 30 |
| source/walls.py:444 | upgrade_walls | 117 | 24 |
| source/clangames.py:558 | ClanGames._handle_cg_troops | 114 | 21 |
| source/attack/lootmax.py:509 | _deploy_spells_and_abilities | 112 | 47 |
| source/crb/theme.py:120 | stylesheet | 104 | 2 |
| source/upgrades.py:700 | _run_tab | 101 | 44 |
| source/crb/form_window.py:1114 | FormMainWindow._tab_system | 100 | 3 |
| source/crb/widgets.py:498 | MultiCheckTree._open | 97 | 29 |
| source/crb/template_tool.py:323 | TemplateToolDialog._build_capture_panel | 95 | 1 |
| source/upgrades.py:584 | _try_card | 93 | 20 |
| source/zoomnorm.py:138 | normalize | 93 | 26 |
| source/vision.py:138 | Vision.__init__ | 92 | 30 |
| source/crb/upgrade_debug.py:75 | _UpgradeScanThread.run | 90 | 38 |
| source/attack/air_dragon.py:30 | run_air_attack | 89 | 13 |

## 8. Đề xuất xử lý (chưa thực hiện)

Ưu tiên theo rủi ro, không theo số lượng:

1. **Vòng import / import ngược tầng** — hiện bằng 0. Từ nay không tạo vòng mới; cần phá vòng thì import trong hàm và chấp nhận nó hiện ở mục `dune.lazy-import`.
2. **Ứng viên trùng lặp** — chỉ hợp nhất khi có test hồi quy cho cả hai nơi gọi; ưu tiên các cặp trùng khít trước.
3. **Hàm dài / độ phức tạp cao** — tách theo trạng thái khi có test; không tách cơ học.
4. **Import không dùng** — xoá từng cái một, chạy `validate.bat` sau mỗi lần.

Cụ thể từ dữ liệu lần này:

- **5 cụm trùng khít** (mục 4.1): cùng một hàm chép nguyên sang module khác. Gom về một chỗ là thay đổi nhỏ, ít rủi ro nhất.
- **`due`** xuất hiện trong 40 cặp gần giống — cùng một khuôn logic lặp ở nhiều module; gom thành một helper nhận tham số.
- **`run_farming` / `main`**: độ phức tạp cao nhất và là trọng tâm của mọi thay đổi. Chỉ tách khi đã có test cho trạng thái được tách.

Thứ tự an toàn: thêm test cho hành vi hiện tại → sửa nhỏ → `validate.bat` → lặp lại. Không gộp nhiều thay đổi kiến trúc trong một lần.

---

*Sinh bởi `tools/audit.py` (Engineering Harness V1.0).*