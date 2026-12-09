# Engineering Harness V1.0 — Báo cáo audit

- Thời điểm chạy: 2026-12-09 23:50:58
- Python: 3.12.10  |  Nền tảng: win32
- Thư mục nguồn: `source/` (98 module, 1256 class/hàm, 255 import cấp module, 186 import trong hàm)
- Phạm vi chỉ mục: chỉ `source/`. `tools/` và `tests/` được đọc để kiểm tra hàm có được dùng hay không, nhưng không nằm trong chỉ mục.
- Chế độ: **chỉ đọc**. Không sửa `source/`, không chạy game, không kết nối tài khoản.

## 1. Tổng quan

| Chỉ số | Giá trị |
|---|---|
| Module Python | 98 |
| Class | 55 |
| Hàm / method | 1201 |
| Import nội bộ (cấp module) | 255 |
| Import trong hàm (lazy) | 186 |
| Vòng import | 0 |
| Import ngược tầng | 0 |
| Cặp logic trùng khít | 2 |
| Cặp logic đổi tên | 3 |
| Cặp gần giống | 18 |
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

| Rule | Mức | Số vi phạm | Mới/Xấu đi (block) |
|---|---|---|---|
| dune.import-cycle | error | 0 | 0 |
| dune.upward-dependency | error | 0 | 0 |
| dune.long-function | warn | 7 | 0 |
| dune.complexity | warn | 18 | 0 |
| dune.large-file | warn | 2 | 0 |
| dune.exact-duplicate | warn | 2 | 0 |
| dune.renamed-duplicate | warn | 3 | 0 |
| dune.near-duplicate | warn | 18 | 0 |
| dune.lazy-import | info | 180 | 0 |
| dune.dead-code | warn | 7 | 0 |
| dune.block-duplicate | info | 428 | 0 |
| dune.state-ownership | warn | 13 | 0 |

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

### dune.exact-duplicate — Nhóm hàm trùng khít (độ tin cậy cao)

- source/crb/widgets.py:175 Stepper.value, source/crb/widgets.py:284 MultiCheck.value, source/crb/widgets.py:470 MultiCheckTree.value
- source/crb/widgets.py:287 MultiCheck.setValue, source/crb/widgets.py:473 MultiCheckTree.setValue

### dune.renamed-duplicate — Nhóm hàm cùng cấu trúc, khác tên (độ tin cậy cao)

- source/utils/runtime_paths.py:41 resolve_writable_path, source/utils/runtime_paths.py:77 resolve_external_resource_path
- source/vision.py:361 Vision.grab, source/vision.py:364 Vision.grab_full
- source/walls.py:103 cost_region_from_gold_button, source/walls.py:107 cost_region_from_elixir_button

### dune.near-duplicate — Cặp logic gần giống nhau (ứng viên, chưa hợp nhất)

- source/capital.py:63 _save <-> source/helperhut.py:43 _save (97%)
- source/adb.py:60 _require_adb_path <-> source/startup.py:48 _require_adb_path (97%)
- source/crb/form_window.py:727 FormMainWindow._upg_sub_army <-> source/crb/form_window.py:740 FormMainWindow._upg_sub_equipment (95%)
- source/crb/form_window.py:727 FormMainWindow._upg_sub_army <-> source/crb/form_window.py:753 FormMainWindow._upg_sub_pet (95%)
- source/crb/form_window.py:740 FormMainWindow._upg_sub_equipment <-> source/crb/form_window.py:753 FormMainWindow._upg_sub_pet (95%)
- source/ocr_regions.py:534 read_attackbar_count <-> source/ocr_regions.py:560 read_attackbar_level (95%)
- source/startup.py:375 start_adb <-> source/startup.py:380 kill_adb_server (94%)
- source/vision.py:1103 Vision.read_builders <-> source/vision.py:1118 Vision.read_lab_builder (92%)
- source/crb/form_window.py:680 FormMainWindow._sync_type_cbs_from_cfg <-> source/crb/form_window.py:903 FormMainWindow._sync_cg_cbs_from_cfg (92%)
- source/attack/air_dragon.py:17 _build_dynamic_hero_lists <-> source/attack/alltroops.py:140 _hero_lists (92%)
- source/crb/widgets.py:268 MultiCheck.__init__ <-> source/crb/widgets.py:454 MultiCheckTree.__init__ (92%)
- source/startup.py:199 get_default_adb_port <-> source/startup.py:208 get_emulator_display_name (92%)
- source/crb/form_window.py:306 FormMainWindow._tab_attack <-> source/crb/form_window.py:1009 FormMainWindow._tab_smart (90%)
- source/vision.py:530 Vision.find_army_button <-> source/vision.py:547 Vision.find_army_dropdown (90%)
- source/profiles/profile_manager.py:327 ProfileManager.list_profiles <-> source/profiles/profile_manager.py:582 ProfileManager.get_enabled_profiles (89%)
- source/crb/upgrade_crop.py:137 UpgradeCropDialog._open_image <-> source/crb/upgrade_debug.py:229 UpgradeDebugDialog._open_image (88%)
- source/error_popup_watcher.py:25 _imread_unicode_safe <-> source/vision.py:64 Vision._imread_unicode_safe (86%)
- source/profiles/config_manager.py:57 ConfigManager._ensure_global_defaults <-> source/profiles/config_manager.py:70 ConfigManager._ensure_profile_defaults (86%)

### dune.lazy-import — Import bên trong hàm (late binding; không tính vào vòng import)

- actions -> ui2_zoom (dòng 37)
- actions -> vision (dòng 179)
- adb -> control (dòng 132)
- adb -> control (dòng 477)
- adb -> startup (dòng 487)
- attack.air_dragon -> smart (dòng 52)
- attack.alltroops -> attack.lootmax (dòng 215)
- attack.attacklogic -> attack (dòng 461)
- attack.attacklogic -> attack.redline (dòng 461)
- attack.attacklogic -> attack.geometry (dòng 462)
- attack.attacklogic -> adb (dòng 566)
- attack.attacklogic -> attack.lootmax (dòng 618)
- attack.lootmax -> fixed_points (dòng 159)
- attack.lootmax -> attack.attacklogic (dòng 294)
- attack.lootmax -> attack (dòng 340)
- attack.lootmax -> attack.attacklogic (dòng 340)
- attack.lootmax -> attack.geometry (dòng 341)
- attack.lootmax -> attack.attacklogic (dòng 613)
- attack.lootmax -> battle_end (dòng 625)
- autoit_ocr -> utils.runtime_paths (dòng 444)
- builder_base -> attack (dòng 106)
- builder_base -> attack.deploy_zone (dòng 106)
- builder_base -> collect (dòng 327)
- builder_base -> upgrades (dòng 328)
- builder_base -> collect (dòng 340)
- builder_base -> ocr_regions (dòng 364)
- builder_base -> storage_checks (dòng 365)
- capital -> ui2_zoom (dòng 107)
- capital -> adb (dòng 171)
- clangames -> main (dòng 849)
- … và 150 mục nữa (đầy đủ trong `reports/audit_findings.json`).

### dune.dead-code — Hàm cấp module không được tham chiếu

- source/actions.py:244 scroll_down
- source/actions.py:248 scroll_up
- source/crb/widgets.py:18 set_reduce_motion
- source/ocr_regions.py:585 read_attackbar
- source/pixel_checks.py:52 pixel_distance
- source/pixel_checks.py:71 check_all
- source/storage_checks.py:93 is_loot_full_now

### dune.block-duplicate — Ứng viên trùng khối câu lệnh trong hàm (info; chi tiết ở BLOCK_DUPLICATES.md)

- [EXACT_BLOCK/GUI_BOILERPLATE] source/crb/form_window.py:643-658 FormMainWindow._build_tree_cat_page, source/crb/form_window.py:866-881 FormMainWindow._build_cg_cat_page (13 stmts, 100 nodes, 100%)
- [EXACT_BLOCK/GUI_BOILERPLATE] source/crb/widgets.py:323-330 MultiCheck._open, source/crb/widgets.py:557-564 MultiCheckTree._open (8 stmts, 98 nodes, 100%)
- [RENAMED_BLOCK/NEEDS_REVIEW] source/vision.py:390-400 Vision.match_template_region, source/vision.py:428-438 Vision.match_template_region_multiscale (8 stmts, 94 nodes, 100%)
- [EXACT_BLOCK/GUI_BOILERPLATE] source/crb/icons.py:59-66 pixmap, source/crb/icons.py:77-84 logo_pixmap (8 stmts, 63 nodes, 100%)
- [INTRA_FUNCTION_CLONE/GUI_BOILERPLATE] source/crb/form_window.py:978-984 FormMainWindow._tab_stats, source/crb/form_window.py:988-994 FormMainWindow._tab_stats (7 stmts, 68 nodes, 100%)
- [INTRA_FUNCTION_CLONE/TRUE_CLONE] source/clangames.py:590-611 ClanGames._handle_cg_troops, source/clangames.py:622-643 ClanGames._handle_cg_troops (6 stmts, 208 nodes, 100%)
- [EXACT_BLOCK/TRUE_CLONE] source/clangames.py:436-441 ClanGames._busy, source/clangames.py:453-458 ClanGames._failed (6 stmts, 108 nodes, 100%)
- [EXACT_BLOCK/NEEDS_REVIEW] source/crb/form_window.py:1415-1420 FormMainWindow._build_deck, source/crb/form_window.py:1765-1770 FormMainWindow._refresh_stats (6 stmts, 69 nodes, 100%)
- [EXACT_BLOCK/TRUE_CLONE] source/farming.py:315-321 run_farming, source/main.py:1164-1170 main (6 stmts, 60 nodes, 100%)
- [EXACT_BLOCK/GUI_BOILERPLATE] source/crb/widgets.py:277-282 MultiCheck.__init__, source/crb/widgets.py:463-468 MultiCheckTree.__init__ (6 stmts, 58 nodes, 100%)
- [RENAMED_BLOCK/NEEDS_REVIEW] source/main.py:414-419 check_and_switch_profile_if_needed, source/main.py:1090-1095 main (6 stmts, 45 nodes, 100%)
- [EXACT_BLOCK/GUI_BOILERPLATE] source/crb/form_window.py:566-571 FormMainWindow._tab_village, source/crb/form_window.py:596-601 FormMainWindow._village_sub_upgrades (6 stmts, 44 nodes, 100%)
- [INTRA_FUNCTION_CLONE/TRUE_CLONE] source/autoit_ocr.py:385-396 normalize_yellow_loot, source/autoit_ocr.py:399-409 normalize_yellow_loot (5 stmts, 114 nodes, 100%)
- [RENAMED_BLOCK/NEEDS_REVIEW] source/clangames.py:706-711 ClanGames._find_best_edit_match, source/error_popup_watcher.py:69-74 _match_center (5 stmts, 81 nodes, 100%)
- [RENAMED_BLOCK/NEEDS_REVIEW] source/clangames.py:465-469 ClanGames._failed, source/vision.py:1647-1651 Vision.is_cost_red (5 stmts, 72 nodes, 100%)
- [INTRA_FUNCTION_CLONE/NEEDS_REVIEW] source/clangames.py:1047-1053 ClanGames.apply_cg_edit_if_needed, source/clangames.py:1091-1097 ClanGames.apply_cg_edit_if_needed (5 stmts, 45 nodes, 100%)
- [EXACT_BLOCK/GUI_BOILERPLATE] source/crb/widgets.py:271-275 MultiCheck.__init__, source/crb/widgets.py:457-461 MultiCheckTree.__init__ (5 stmts, 44 nodes, 100%)
- [EXACT_BLOCK/NEEDS_REVIEW] source/profiles/profile_manager.py:350-354 ProfileManager.calibrate_profiles, source/profiles/profile_manager.py:534-538 ProfileManager.switch_to_profile (5 stmts, 44 nodes, 100%)
- [EXACT_BLOCK/GUI_BOILERPLATE] source/crb/icons.py:59-63 pixmap, source/crb/icons.py:77-81 logo_pixmap, source/crb/icons.py:95-99 write_app_icons (5 stmts, 42 nodes, 100%)
- [EXACT_BLOCK/GUI_BOILERPLATE] source/crb/form_window.py:439-443 FormMainWindow._attack_sub_loot_filter, source/crb/form_window.py:475-479 FormMainWindow._attack_sub_strategy_tuning, source/crb/form_window.py:507-511 FormMainWindow._attack_sub_ranked_war, source/crb/form_window.py:580-584 FormMainWindow._village_sub_collect (+11) (5 stmts, 41 nodes, 100%)
- [EXACT_BLOCK/NEEDS_REVIEW] source/farming.py:314-318 run_farming, source/main.py:1195-1199 main (5 stmts, 39 nodes, 100%)
- [INTRA_FUNCTION_CLONE/NEEDS_REVIEW] source/zoomnorm.py:220-221 normalize, source/zoomnorm.py:224-225 normalize (5 stmts, 38 nodes, 100%)
- [EXACT_BLOCK/GUI_BOILERPLATE] source/crb/form_window.py:307-311 FormMainWindow._tab_attack, source/crb/form_window.py:566-570 FormMainWindow._tab_village, source/crb/form_window.py:596-600 FormMainWindow._village_sub_upgrades, source/crb/form_window.py:813-817 FormMainWindow._tab_clan (+1) (5 stmts, 37 nodes, 100%)
- [RENAMED_BLOCK/NEEDS_REVIEW] source/clangames.py:54-58 ClanGames.__init__, source/farming.py:675-679 run_farming, source/main.py:423-427 check_and_switch_profile_if_needed (5 stmts, 30 nodes, 100%)
- [EXACT_BLOCK/NEEDS_REVIEW] source/clangames.py:696-707 ClanGames._find_best_edit_match, source/clangames.py:737-748 ClanGames._match_edit_region_with_reason (4 stmts, 141 nodes, 100%)
- [EXACT_BLOCK/NEEDS_REVIEW] source/pixel_checks.py:45-48 check_pixel, source/pixel_checks.py:64-67 pixel_distance (4 stmts, 83 nodes, 100%)
- [EXACT_BLOCK/NEEDS_REVIEW] source/attack/air_dragon.py:21-24 _build_dynamic_hero_lists, source/attack/alltroops.py:142-145 _hero_lists (4 stmts, 77 nodes, 100%)
- [RENAMED_BLOCK/NEEDS_REVIEW] source/ocr_regions.py:545-549 read_attackbar_count, source/ocr_regions.py:570-574 read_attackbar_level (4 stmts, 64 nodes, 100%)
- [RENAMED_BLOCK/NEEDS_REVIEW] source/ranked.py:168-175 run_match, source/war.py:112-119 run (4 stmts, 54 nodes, 100%)
- [EXACT_BLOCK/NEEDS_REVIEW] source/smart/events.py:70-78 load, source/smart/learn.py:41-49 history (4 stmts, 50 nodes, 100%)
- [RENAMED_BLOCK/NEEDS_REVIEW] source/vision.py:389-392 Vision.match_template_region, source/vision.py:1767-1770 Vision.match_clangames (4 stmts, 45 nodes, 100%)
- [EXACT_BLOCK/NEEDS_REVIEW] source/profiles/shared_prefs.py:164-168 SharedPrefsManager.pull_profile, source/profiles/shared_prefs.py:228-232 SharedPrefsManager._pull_without_launch (4 stmts, 44 nodes, 100%)
- [EXACT_BLOCK/GUI_BOILERPLATE] source/crb/form_window.py:715-718 FormMainWindow._on_type_changed, source/crb/form_window.py:923-926 FormMainWindow._sync_cg_cbs_from_cfg, source/crb/form_window.py:931-934 FormMainWindow._on_cg_changed (4 stmts, 43 nodes, 100%)
- [RENAMED_BLOCK/NEEDS_REVIEW] source/profiles/profile_manager.py:328-332 ProfileManager.list_profiles, source/profiles/profile_manager.py:583-587 ProfileManager.get_enabled_profiles (4 stmts, 36 nodes, 100%)
- [EXACT_BLOCK/GUI_BOILERPLATE] source/crb/widgets.py:102-105 Stepper.__init__, source/crb/widgets.py:194-197 Segmented.__init__ (4 stmts, 34 nodes, 100%)
- [INTRA_FUNCTION_CLONE/NEEDS_REVIEW] source/main.py:1164-1167 main, source/main.py:1196-1199 main (4 stmts, 34 nodes, 100%)
- [INTRA_FUNCTION_CLONE/NEEDS_REVIEW] source/clangames.py:654-657 ClanGames._handle_cg_troops, source/clangames.py:662-665 ClanGames._handle_cg_troops (4 stmts, 32 nodes, 100%)
- [NEAR_BLOCK/NEEDS_REVIEW] source/clangames.py:440-444 ClanGames._busy, source/clangames.py:457-461 ClanGames._failed (4 stmts, 82 nodes, 98%)
- [NEAR_BLOCK/NEEDS_REVIEW] source/collect.py:63-67 _find_all, source/obstacles.py:64-68 find_obstacles (4 stmts, 114 nodes, 97%)
- [NEAR_BLOCK/NEEDS_REVIEW] source/capital.py:64-67 _save, source/helperhut.py:44-47 _save (4 stmts, 50 nodes, 97%)
- [NEAR_BLOCK/NEEDS_REVIEW] source/ocr_regions.py:550-557 read_attackbar_count, source/ocr_regions.py:575-582 read_attackbar_level (4 stmts, 55 nodes, 97%)
- [NEAR_BLOCK/NEEDS_REVIEW] source/pixel_checks.py:38-42 check_pixel, source/pixel_checks.py:57-61 pixel_distance (4 stmts, 53 nodes, 97%)
- [NEAR_BLOCK/NEEDS_REVIEW] source/vision.py:535-538 Vision.find_army_button, source/vision.py:552-555 Vision.find_army_dropdown (4 stmts, 61 nodes, 97%)
- [NEAR_BLOCK/NEEDS_REVIEW] source/vision.py:376-380 Vision.match_any_template, source/vision.py:1580-1584 Vision.find_request_available (4 stmts, 55 nodes, 97%)
- [NEAR_BLOCK/NEEDS_REVIEW] source/vision.py:657-661 Vision.is_battle_end, source/vision.py:1580-1584 Vision.find_request_available (4 stmts, 55 nodes, 97%)
- [NEAR_BLOCK/GUI_BOILERPLATE] source/crb/form_window.py:660-663 FormMainWindow._build_tree_cat_page, source/crb/form_window.py:883-886 FormMainWindow._build_cg_cat_page (4 stmts, 49 nodes, 97%)
- [NEAR_BLOCK/NEEDS_REVIEW] source/adb.py:61-65 _require_adb_path, source/startup.py:49-53 _require_adb_path (4 stmts, 41 nodes, 97%)
- [NEAR_BLOCK/GUI_BOILERPLATE] source/crb/form_window.py:260-263 FormMainWindow._tab_log, source/crb/form_window.py:643-646 FormMainWindow._build_tree_cat_page (4 stmts, 31 nodes, 95%)
- [NEAR_BLOCK/GUI_BOILERPLATE] source/crb/form_window.py:260-263 FormMainWindow._tab_log, source/crb/form_window.py:866-869 FormMainWindow._build_cg_cat_page (4 stmts, 31 nodes, 95%)
- [NEAR_BLOCK/GUI_BOILERPLATE] source/crb/form_window.py:260-263 FormMainWindow._tab_log, source/crb/form_window.py:1818-1821 FormMainWindow._tab_debug (4 stmts, 31 nodes, 95%)
- [NEAR_BLOCK/GUI_BOILERPLATE] source/crb/form_window.py:439-442 FormMainWindow._attack_sub_loot_filter, source/crb/form_window.py:610-613 FormMainWindow._upg_sub_building_hero (4 stmts, 31 nodes, 95%)
- [NEAR_BLOCK/GUI_BOILERPLATE] source/crb/form_window.py:475-478 FormMainWindow._attack_sub_strategy_tuning, source/crb/form_window.py:610-613 FormMainWindow._upg_sub_building_hero (4 stmts, 31 nodes, 95%)
- [NEAR_BLOCK/GUI_BOILERPLATE] source/crb/form_window.py:507-510 FormMainWindow._attack_sub_ranked_war, source/crb/form_window.py:610-613 FormMainWindow._upg_sub_building_hero (4 stmts, 31 nodes, 95%)
- [NEAR_BLOCK/GUI_BOILERPLATE] source/crb/form_window.py:580-583 FormMainWindow._village_sub_collect, source/crb/form_window.py:610-613 FormMainWindow._upg_sub_building_hero (4 stmts, 31 nodes, 95%)
- [NEAR_BLOCK/GUI_BOILERPLATE] source/crb/form_window.py:610-613 FormMainWindow._upg_sub_building_hero, source/crb/form_window.py:728-731 FormMainWindow._upg_sub_army (4 stmts, 31 nodes, 95%)
- [NEAR_BLOCK/GUI_BOILERPLATE] source/crb/form_window.py:610-613 FormMainWindow._upg_sub_building_hero, source/crb/form_window.py:741-744 FormMainWindow._upg_sub_equipment (4 stmts, 31 nodes, 95%)
- [NEAR_BLOCK/GUI_BOILERPLATE] source/crb/form_window.py:610-613 FormMainWindow._upg_sub_building_hero, source/crb/form_window.py:754-757 FormMainWindow._upg_sub_pet (4 stmts, 31 nodes, 95%)
- [NEAR_BLOCK/GUI_BOILERPLATE] source/crb/form_window.py:610-613 FormMainWindow._upg_sub_building_hero, source/crb/form_window.py:767-770 FormMainWindow._village_sub_builder (4 stmts, 31 nodes, 95%)
- [NEAR_BLOCK/GUI_BOILERPLATE] source/crb/form_window.py:610-613 FormMainWindow._upg_sub_building_hero, source/crb/form_window.py:789-792 FormMainWindow._village_sub_helpers (4 stmts, 31 nodes, 95%)
- [NEAR_BLOCK/GUI_BOILERPLATE] source/crb/form_window.py:610-613 FormMainWindow._upg_sub_building_hero, source/crb/form_window.py:824-827 FormMainWindow._clan_sub_clan (4 stmts, 31 nodes, 95%)
- … và 368 mục nữa (đầy đủ trong `reports/audit_findings.json`).

### dune.state-ownership — Trạng thái dùng chung bị ghi từ nhiều module hoặc ngoài module sở hữu

- adb.DEBUG_VISION (owner=adb, writers=main)
- adb._CACHED_TARGET (owner=adb, writers=adb, main)
- attack.deploy_zone.ENABLED (owner=attack.deploy_zone, writers=crb.form_window)
- control.BotControl.hold_until (owner=control, writers=main, smart.service)
- control.BotControl.paused (owner=control, writers=main, ui.bot_worker)
- control.BotControl.running (owner=control, writers=main, ui.bot_worker)
- control.BotControl.stop_requested (owner=control, writers=ui.bot_worker)
- control.BotControl.worker (owner=control, writers=crb.form_window)
- main.active_config (owner=main, writers=crb.form_window, main)
- main.active_profiles (owner=main, writers=main, test_switch_cases)
- main.last_profile_switch (owner=main, writers=main, test_switch_cases)
- main.loot_full_confirmed_profiles (owner=main, writers=farming, main)
- main.profile_loot_status (owner=main, writers=ui.bot_worker)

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
| 97% | source/capital.py:63 `_save` | source/helperhut.py:43 `_save` | Xem xét hợp nhất |
| 97% | source/adb.py:60 `_require_adb_path` | source/startup.py:48 `_require_adb_path` | Xem xét hợp nhất |
| 95% | source/crb/form_window.py:727 `FormMainWindow._upg_sub_army` | source/crb/form_window.py:740 `FormMainWindow._upg_sub_equipment` | Kiểm tra thủ công |
| 95% | source/crb/form_window.py:727 `FormMainWindow._upg_sub_army` | source/crb/form_window.py:753 `FormMainWindow._upg_sub_pet` | Kiểm tra thủ công |
| 95% | source/crb/form_window.py:740 `FormMainWindow._upg_sub_equipment` | source/crb/form_window.py:753 `FormMainWindow._upg_sub_pet` | Kiểm tra thủ công |
| 95% | source/ocr_regions.py:534 `read_attackbar_count` | source/ocr_regions.py:560 `read_attackbar_level` | Kiểm tra thủ công |
| 94% | source/startup.py:375 `start_adb` | source/startup.py:380 `kill_adb_server` | Kiểm tra thủ công |
| 92% | source/vision.py:1103 `Vision.read_builders` | source/vision.py:1118 `Vision.read_lab_builder` | Kiểm tra thủ công |
| 92% | source/crb/form_window.py:680 `FormMainWindow._sync_type_cbs_from_cfg` | source/crb/form_window.py:903 `FormMainWindow._sync_cg_cbs_from_cfg` | Kiểm tra thủ công |
| 92% | source/attack/air_dragon.py:17 `_build_dynamic_hero_lists` | source/attack/alltroops.py:140 `_hero_lists` | Kiểm tra thủ công |
| 92% | source/crb/widgets.py:268 `MultiCheck.__init__` | source/crb/widgets.py:454 `MultiCheckTree.__init__` | Kiểm tra thủ công |
| 92% | source/startup.py:199 `get_default_adb_port` | source/startup.py:208 `get_emulator_display_name` | Kiểm tra thủ công |
| 90% | source/crb/form_window.py:306 `FormMainWindow._tab_attack` | source/crb/form_window.py:1009 `FormMainWindow._tab_smart` | Kiểm tra thủ công |
| 90% | source/vision.py:530 `Vision.find_army_button` | source/vision.py:547 `Vision.find_army_dropdown` | Kiểm tra thủ công |
| 89% | source/profiles/profile_manager.py:327 `ProfileManager.list_profiles` | source/profiles/profile_manager.py:582 `ProfileManager.get_enabled_profiles` | Kiểm tra thủ công |
| 88% | source/crb/upgrade_crop.py:137 `UpgradeCropDialog._open_image` | source/crb/upgrade_debug.py:229 `UpgradeDebugDialog._open_image` | Kiểm tra thủ công |
| 86% | source/error_popup_watcher.py:25 `_imread_unicode_safe` | source/vision.py:64 `Vision._imread_unicode_safe` | Kiểm tra thủ công |
| 86% | source/profiles/config_manager.py:57 `ConfigManager._ensure_global_defaults` | source/profiles/config_manager.py:70 `ConfigManager._ensure_profile_defaults` | Kiểm tra thủ công |

*Giới hạn đã kiểm: mục này chỉ so khớp **toàn hàm**. Khối lệnh trùng bên trong hàm được quét riêng bởi `dune.block-duplicate`; xem `reports/BLOCK_DUPLICATES.md` (kèm đối chiếu với phép quét 124 cửa sổ của Phase 2) và `reports/block_duplicates.json` để lấy đầy đủ 428 nhóm, không bị cắt ở 60 cặp.*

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

### 6.1 Trạng thái cấp module / class bị ghi từ nhiều module hoặc ngoài chủ sở hữu

| Trạng thái | Chủ sở hữu | Module ghi | Module đọc |
|---|---|---|---|
| adb.DEBUG_VISION | adb | main |  |
| adb._CACHED_TARGET | adb | adb, main |  |
| attack.deploy_zone.ENABLED | attack.deploy_zone | crb.form_window |  |
| control.BotControl.hold_until | control | main, smart.service | recovery |
| control.BotControl.paused | control | main, ui.bot_worker | crb.form_window, smart.service |
| control.BotControl.running | control | main, ui.bot_worker | adb, donate, recovery, scheduler |
| control.BotControl.stop_requested | control | ui.bot_worker | adb |
| control.BotControl.worker | control | crb.form_window | smart.events, smart.service |
| main.active_config | main | crb.form_window, main | smart |
| main.active_profiles | main | main, test_switch_cases | clangames, crb.form_window, farming |
| main.last_profile_switch | main | main, test_switch_cases | farming |
| main.loot_full_confirmed_profiles | main | farming, main |  |
| main.profile_loot_status | main | ui.bot_worker |  |

Đây là các trạng thái dùng chung có nhiều nơi ghi hoặc bị ghi ngoài module sở hữu (chi tiết phân vai OWNER/READER/CONFIRMED_WRITER/SUSPECTED_WRITER và config JSON nằm trong `reports/STATE_OWNERSHIP.md`).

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

*Sinh bởi `tools/audit.py` (Engineering Harness).*