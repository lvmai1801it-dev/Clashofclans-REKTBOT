# Checklist toạ độ cho màn 860x732

> Các giá trị **đã đo trực tiếp trên MEmu** nằm ở `docs/860_MEASURED.md`.
> Tài liệu này là danh sách đầy đủ để đối chiếu / đo nốt những mục còn lại.

Tài liệu này liệt kê **toàn bộ** hằng số toạ độ đang dùng cho 1600x900 cần đo lại cho 860x732.
Cột **Mới** để trống để bạn điền giá trị 860 (hoặc sửa trực tiếp trong code theo file:dòng).

## Quy ước

- `tap (x, y)` — điểm chạm, tính bằng pixel trên khung **860x732**.
- `region (x1, y1, x2, y2)` — vùng cắt, `x2 > x1`, `y2 > y1`, phải nằm trong 860x732.
- `swipe (x1, y1, x2, y2, duration_ms)` — kéo từ điểm 1 đến điểm 2.
- `polygon [(x,y), ...]` — đa giác vùng cho phép.
- `offset / size` — khoảng lệch / kích thước tính bằng pixel, thường phải nhân ~0.53 khi UI co lại.
- Những hằng số trùng nghĩa chỉ cần đo **một lần**, dùng chung (ghi chú có ghi rõ).
- Các cặp `_860` đã có sẵn: **không cần đo lại**, chỉ cần nối vào code (xem mục E).

## Cách đo nhanh bằng Template Tool

1. Mở form → tab **Hệ thống** → nút **Cắt Template 860x732**.
2. Bấm **Chụp từ ADB** (hoặc mở ảnh chụp 860x732).
3. Kéo khung quanh nút cần đo → đọc `X`, `Y`, `W`, `H` ở ô nhập tay.
4. Với `tap`: lấy tâm `X + W/2`, `Y + H/2`.
5. Với `region`: lấy `X, Y, X+W, Y+H` (cộng thêm 2–4 px viền nếu cần).
6. Với `swipe`: kéo đúng hướng, ghi điểm đầu/cuối.

---

# A. Vòng tấn công (bắt buộc để loop chạy)

## A1. `fixed_points.py` — chưa có bản `_860`

| # | Hằng số (file:dòng) | Kiểu | Cũ (1600x900) | Dùng ở / ghi chú | Mới |
|---|---|---|---|---|---|
| 1 | `HOME_ATTACK_BUTTON_REGION` (fp:21) | region | (10, 703, 197, 888) | `farming.t()`, `main` settle; phải bao trọn nút Battle | |
| 2 | `HOME_CONFIRM_ATTACK_BUTTON` (fp:22) | tap | (1421, 799) | `farming` READY_TO_ATTACK; **trùng vai trò** với `BATTLE_ATTACK_CONFIRM_860` (717, 536) → dùng lại | |
| 3 | `BATTLE_RETURN_HOME_BUTTON` (fp:43) | tap | (807, 770) | `actions.tap_return_home` fallback | |
| 4 | `LEAGUE_OVERVIEW_CLOSE` (fp:39) | tap | (1548, 89) | `farming.t()` đóng bảng league | |
| 5 | `SAFE_CLOSE_POINT` (fp:30) | tap | (1544, 578) | 10 chỗ: đóng cửa sổ / deselect | |
| 6 | `HOME_ARMY_TAB_CLOSE` (fp:23) | tap | (1547, 81) | 6 chỗ: nút X đóng cửa sổ army | |
| 7 | `HOME_ATTACK_TIMEOUT_REGION` (fp:20) | region | (77, 595, 471, 732) | `farming` phát hiện "Attack unavailable" | |
| 8 | `COLLECTOR_SEARCH_REGION` (fp:32) | region | (112, 111, 1488, 877) | `farming` low-gold + `vision.collect_collectors` | |
| 9 | `ERROR_POPUP_CHECK_REGION` (fp:31) | region | (380, 234, 1215, 672) | error popup watcher | |
| 10 | `TROOP_BAR_REGION` (fp:63) | region | (17, 733, 1584, 884) | `csv_script`, `lootmax`, `vision` (non-compact) | |
| 11 | `TROOP_COUNT_X_OFFSET` (fp:97) | offset | 45 | đọc số lượng quân trên card | |
| 12 | `TROOP_COUNT_Y_OFFSET` (fp:96) | offset | 35 | đọc số lượng quân | |
| 13 | `TROOP_COUNT_BOX_WIDTH` (fp:94) | size | 55 | khung đọc số | |
| 14 | `TROOP_COUNT_BOX_HEIGHT` (fp:95) | size | 34 | khung đọc số | |
| 15 | `TROOP_COUNT_X_OFFSET_SMALL` (fp:101) | offset | 45 | bản small | |
| 16 | `TROOP_COUNT_Y_OFFSET_SMALL` (fp:100) | offset | 25 | bản small | |
| 17 | `TROOP_COUNT_BOX_WIDTH_SMALL` (fp:98) | size | 55 | bản small | |
| 18 | `TROOP_COUNT_BOX_HEIGHT_SMALL` (fp:99) | size | 34 | bản small | |
| 19 | `BATTLE_STAR_POINTS` (fp:102) | polygon | [(685,190), (835,190), (955,175)] | đếm sao cuối trận | |
| 20 | `BATTLE_GOLD_TOP_REGION` (fp:88) | region | (630, 393, 838, 433) | đọc loot cuối trận | |
| 21 | `BATTLE_ELIXIR_TOP_REGION` (fp:89) | region | (630, 453, 838, 493) | đọc loot cuối trận | |
| 22 | `BATTLE_DARK_TOP_REGION` (fp:90) | region | (655, 512, 838, 552) | đọc loot cuối trận | |
| 23 | `BATTLE_GOLD_BOTTOM_REGION` (fp:91) | region | (1130, 440, 1255, 468) | đọc loot cuối trận | |
| 24 | `BATTLE_ELIXIR_BOTTOM_REGION` (fp:92) | region | (1130, 486, 1255, 514) | đọc loot cuối trận | |
| 25 | `BATTLE_DARK_BOTTOM_REGION` (fp:93) | region | (1130, 531, 1255, 559) | đọc loot cuối trận | |
| 26 | `TH_ZONE_POLY` (fp:104) | polygon | [(504,720), (96,416), (644,13), (933,8), (1475,418), (1084,712)] | lọc Town Hall hợp lệ | |
| 27 | `PICK_BATTLE_REWARD_REGION` (fp:46) | region | (503, 120, 1101, 272) | thưởng trong trận | |
| 28 | `PICK_BATTLE_REWARD_TAP` (fp:48) | tap | (1122, 428) | tap nhận thưởng | |
| 29 | `PICK_END_BATTLE_REWARD_TAP` (fp:49) | tap | (466, 464) | tap nhận thưởng cuối trận | |
| 30 | `EVENT_CHEST_CONTINUE_BUTTON` (fp:60) | tap | (813, 815) | nút Continue của chest | |
| 31 | `HOME_STAR_BONUS_OKAY` (fp:73) | tap | (808, 765) | Okay của Star Bonus | |
| 32 | `BATTLE_FASTFORWARD_REGION` (fp:44) | region | (0, 0, 1600, 900) | **có thể để nguyên** — crop tự cắt theo khung | |
| 33 | `CHEST_CONTINUE_SEARCH_REGION` (fp:61) | region | (0, 0, 1600, 900) | **có thể để nguyên** | |
| 34 | `HOME_BUTTONS_LEFT_REGION` (fp:64) | region | (3, 3, 551, 893) | chỉ cần nếu chọn army ≠ slot 8 | |

> Ghi chú: `BATTLE_END_BUTTON` (fp:41, 117, 673) và `BATTLE_END_CONFIRM_BUTTON` (fp:42, 982, 583) hiện **không được dùng** — `battle_end.py` dùng hằng số riêng. Đừng đo trùng.

## A2. `fixed_points.py` — đã có `_860`, chỉ cần nối vào code

| # | Hằng số (file:dòng) | Kiểu | Giá trị 860 đã có | Trạng thái |
|---|---|---|---|---|
| 1 | `HOME_ATTACK_BUTTON_860` (fp:192) | tap | (64, 669) | **chưa dùng** — nối `farming.t()` |
| 2 | `HOME_FIND_BATTLE_BUTTON_860` (fp:193) | tap | (141, 490) | **chưa dùng** — nối `farming` |
| 3 | `BATTLE_ATTACK_CONFIRM_860` (fp:194) | tap | (717, 536) | **chưa dùng** — thay `HOME_CONFIRM_ATTACK_BUTTON` |
| 4 | `BATTLE_NEXT_BUTTON_860` (fp:195) | tap | (776, 577) | **chưa dùng** — nối `farming` + form |
| 5 | `BATTLE_END_BUTTON_860` (fp:196) | tap | (65, 595) | **chưa dùng** — dùng cho `battle_end.END_BUTTON` |
| 6 | `TROOP_SLOT_CENTRES_860` (fp:198) | list | (56,132,212,286,366,436,508,580,650,726,797) | **chưa dùng** — kiểm tra |
| 7 | `LOOT_BAR_GOLD_REGION_860` (fp:199) | region | (650, 22, 825, 28) | **chưa dùng** — nối `get_loot_bar_fill_ratios` |
| 8 | `LOOT_BAR_ELIXIR_REGION_860` (fp:200) | region | (650, 70, 825, 76) | **chưa dùng** |
| 9 | `LOOT_BAR_DARK_REGION_860` (fp:201) | region | (705, 118, 828, 124) | **chưa dùng** |
| 10 | `HOME_GOLD_REGION_860` (fp:186) | region | (690, 19, 815, 39) | đã dùng |
| 11 | `HOME_ELIXIR_REGION_860` (fp:187) | region | (690, 55, 815, 77) | đã dùng |
| 12 | `BATTLE_MENU_HEADER_REGION_860` (fp:188) | region | (0, 0, 185, 72) | đã dùng |
| 13 | `INACTIVITY_DIALOG_REGION_860` (fp:189) | region | (155, 270, 705, 460) | đã dùng |
| 14 | `LOADING_LABEL_REGION_860` (fp:190) | region | (355, 629, 507, 672) | đã dùng |
| 15 | `TROOP_BAR_Y_860` (fp:197) | y | 630 | đã dùng |
| 16 | `ENEMY_GOLD_REGION_860` (fp:204) | region | (45, 85, 160, 112) | đã dùng |
| 17 | `ENEMY_ELIXIR_REGION_860` (fp:205) | region | (45, 122, 160, 149) | đã dùng |
| 18 | `ENEMY_DARK_REGION_860` (fp:206) | region | (45, 159, 160, 186) | đã dùng |
| 19 | `ENEMY_LOOT_ANCHOR_SEARCH_REGION_860` (fp:207) | region | (0, 30, 220, 160) | đã dùng |

## A3. Module / inline — vòng tấn công

| # | Hằng số (file:dòng) | Kiểu | Cũ (1600x900) | Ghi chú | Mới |
|---|---|---|---|---|---|
| 1 | `actions.RETURN_HOME_REGION` (actions:59) | region | (300, 560, 1300, 900) | vùng tìm template `return_home` | |
| 2 | `actions.WINDOW_CLOSE_REGION` (actions:60) | region | (900, 0, 1600, 320) | đóng cửa sổ bằng X | |
| 3 | `actions.WELCOME_BACK_TITLE_REGION` (actions:75) | region | (300, 40, 1300, 190) | nhận diện Welcome Back | |
| 4 | `actions.WELCOME_BACK_OKAY_REGION` (actions:76) | region | (500, 600, 1100, 880) | nút Okay | |
| 5 | `actions.WELCOME_BACK_OKAY_POINT` (actions:77) | tap | (818, 750) | fallback Okay | |
| 6 | `actions.REWARD_HIT_AREA` (actions:122) | region | (730, 400, 870, 500) | vùng tap mở Snack Pack | |
| 7 | `actions.REWARD_TEXT_REGION` (actions:125) | region | (450, 540, 1150, 880) | vùng tìm Continue | |
| 8 | `actions.scroll_down` (actions:225) | swipe | (815, 550, 813, 0, 150) | | |
| 9 | `actions.scroll_up` (actions:229) | swipe | (813, 295, 815, 576, 600) | | |
| 10 | `battle_end.DAMAGE_REGION` (battle_end:17) | region | (1400, 648, 1590, 702) | đọc % damage | |
| 11 | `battle_end.STAR_REGION` (battle_end:18) | region | (1180, 630, 1460, 710) | đếm sao | |
| 12 | `battle_end.END_BUTTON_REGION` (battle_end:20) | region | (0, 600, 260, 740) | vùng tìm nút End | |
| 13 | `battle_end.END_BUTTON` (battle_end:21) | tap | (115, 668) | ⚠️ trên 860 rơi vào troop bar | |
| 14 | `battle_end.CONFIRM_REGION` (battle_end:22) | region | (500, 450, 1200, 800) | vùng nút Okay xác nhận | |
| 15 | `farming.SEARCH_UNABLE_REGION` (farming:40) | region | (420, 440, 1180, 550) | popup "Unable to attack" | |
| 16 | `farming.SEARCH_UNABLE_RETURN_HOME` (farming:41) | tap | (105, 800) | Return Home của popup | |
| 17 | `farming.SEARCH_CLOUD_REGION` (farming:43) | region | (0, 700, 300, 900) | Return Home khi search treo | |
| 18 | `farming` card tap 1 (farming:837) | tap | (832, 584) | chuỗi card reward | |
| 19 | `farming` card tap 2 (farming:840) | tap | (832, 784) | chuỗi card reward | |
| 20 | `main._handle_return_bonus` region (main:132) | region | (1200, 620, 1360, 740) | nhận diện claim daily | |
| 21 | `main._handle_return_bonus` tap 1 (main:137) | tap | (224, 333) | | |
| 22 | `main._handle_return_bonus` tap 2 (main:139) | tap | (1304, 701) | | |
| 23 | `main._handle_return_bonus` tap 3 (main:141) | tap | (1346, 129) | | |
| 24 | `main` piggy tap (main:190) | tap | (800, 813) | | |
| 25 | `vision.find_army_bars` region (vision:443) | region | (665, 127, 1268, 894) | chỉ cần nếu chọn army ≠ slot 8 | |
| 26 | `vision.is_in_battle` (860) (vision:559) | region | (0, 565, 135, 635) | đã có — chỉ kiểm tra | |
| 27 | `crb/form_window` nút Next (form:134) | tap | dùng `fp.BATTLE_NEXT_BUTTON` | nối sang bản 860 | |

---

# B. Làng, thợ, nâng cấp

## B1. `fixed_points.py` — làng/thợ

| # | Hằng số (file:dòng) | Kiểu | Cũ (1600x900) | Ghi chú | Mới |
|---|---|---|---|---|---|
| 1 | `HOME_BUILD_BUTTON` (fp:67) | tap | (1495, 800) | mở menu Build | |
| 2 | `HOME_MENU_BUILDERS_TAB` (fp:68) | tap | (1222, 850) | tab Builders | |
| 3 | `HOME_MENU_CLOSE` (fp:69) | tap | (1572, 28) | đóng menu Build | |
| 4 | `HOME_MENU_OPEN_CHECK_REGION` (fp:70) | region | (1556, 12, 1590, 46) | kiểm tra menu mở | |
| 5 | `HOME_LIST_SCROLL_UP_SHORTEN_PX` (fp:72) | offset | 30 | giảm quãng kéo khi scroll | |
| 6 | `HOME_BUILDER_COUNT_REGION` (fp:36) | region | (1418, 671, 1493, 714) | đọc free/total builder | |
| 7 | `UPGRADE_ZONE_REGION` (fp:35) | region | (1420, 635, 1488, 683) | kiểm tra goblin helper | |
| 8 | `UPGRADE_LIST_REGION` (fp:66) | region | (1175, 60, 1597, 800) | danh sách nâng cấp | |
| 9 | `WALL_LEVEL_CHECK_REGION` (fp:58) | region | (367, 624, 1237, 780) | đọc level tường | |
| 10 | `WALL_BUTTON_REGION` (fp:59) | region | (207, 614, 1407, 791) | vùng nút tường | |
| 11 | `HOME_UPGRADE_LIST_TOP_REGION` (fp:105) | region | (1218, 126, 1558, 211) | scroll danh sách | |
| 12 | `HOME_UPGRADE_LIST_BOTTOM_REGION` (fp:106) | region | (1221, 580, 1550, 722) | scroll danh sách | |
| 13 | `HOME_UPGRADE_LIST_UP_START_REGION` (fp:107) | region | (1218, 126, 1558, 211) | scroll lên | |
| 14 | `BUILDER_SWIPE_DOWN` (fp:37) | swipe | (900, 300, 800, 300, 250) | thoát Builder Base | |
| 15 | `BUILDER_SWIPE_LEFT` (fp:38) | swipe | (600, 300, 600, 450, 150) | thoát Builder Base | |
| 16 | `BUILDER_SWIPE_UP` (fp:108) | swipe | (800, 300, 800, 400, 300) | vision dùng | |

## B2. Module — làng/thợ/nâng cấp

| # | Hằng số (file:dòng) | Kiểu | Cũ (1600x900) | Ghi chú | Mới |
|---|---|---|---|---|---|
| 1 | `walls.WALL_ACTION_REGION` (walls:28) | region | (207, 550, 1407, 880) | | |
| 2 | `walls.WALL_NAME_REGION` (walls:29) | region | (250, 440, 1150, 690) | | |
| 3 | `walls.WALL_CONFIRM_TITLE_REGION` (walls:30) | region | (450, 30, 1150, 95) | | |
| 4 | `walls.WALL_BATCH_TITLE_REGION` (walls:31) | region | (590, 240, 1010, 310) | | |
| 5 | `walls.WALL_BATCH_OKAY_REGION` (walls:32) | region | (805, 500, 1140, 660) | | |
| 6 | `walls._wall_frame` mẫu (walls:38) | region | 200..1400 x 100..700 | chỉ lấy mẫu độ tương phản, có thể giữ | |
| 7 | `walls.COST_CHECK_Y_OFFSET` (walls:15) | offset | -38 | offset tương đối, đo lại theo nút | |
| 8 | `walls.COST_CHECK_WIDTH/HEIGHT` (walls:16-17) | size | 38 / 15 | | |
| 9 | `walls.COST_CHECK_X_OFFSET` (walls:18) | offset | 30 | | |
| 10 | `walls.ADD1_CHECK_Y_OFFSET` (walls:20) | offset | 52 | | |
| 11 | `upgrades.BUILD_BUTTON` (upgrades:23) | tap | (1495, 800) | = `fp.HOME_BUILD_BUTTON` | |
| 12 | `upgrades.MENU_CLOSE` (upgrades:24) | tap | (1572, 28) | = `fp.HOME_MENU_CLOSE` | |
| 13 | `upgrades.TABS['builders']` (upgrades:25) | tap | (1222, 850) | | |
| 14 | `upgrades.TABS['lab']` (upgrades:25) | tap | (1330, 850) | | |
| 15 | `upgrades.TABS['equipment']` (upgrades:25) | tap | (1440, 850) | | |
| 16 | `upgrades.TABS['pets']` (upgrades:25) | tap | (1547, 850) | | |
| 17 | `upgrades.TABS['bb_builders']` (upgrades:27) | tap | (1275, 850) | | |
| 18 | `upgrades.TABS['bb_lab']` (upgrades:27) | tap | (1493, 850) | | |
| 19 | `upgrades.COUNTER_BOX` (upgrades:28) | size | 45 | nửa chiều rộng khung đếm | |
| 20 | `upgrades.COUNTER_Y` (upgrades:29) | range | (846, 880) | y của counter | |
| 21 | `upgrades.LIST_X` (upgrades:32) | range | (1175, 1598) | | |
| 22 | `upgrades.LIST_Y` (upgrades:33) | range | (60, 800) | | |
| 23 | `upgrades.CARD_PROBE_X` (upgrades:34) | x | 1183 | | |
| 24 | `upgrades.COST_X` (upgrades:36) | range | (1400, 1570) | vùng đọc giá | |
| 25 | `upgrades.SAFE_TAP` (upgrades:37) | tap | (1544, 578) | = `fp.SAFE_CLOSE_POINT` | |
| 26 | `upgrades.WINDOW_CLOSE_REGION` (upgrades:39) | region | (1240, 0, 1480, 130) | | |
| 27 | `upgrades.CONFIRM_REGION` (upgrades:40) | region | (950, 700, 1460, 860) | | |
| 28 | `upgrades.SCROLL` (upgrades:41) | swipe | (1385, 700, 1385, 380) | | |
| 29 | `upgrades.TEMPLATE_X` (upgrades:107) | range | (1235, 1500) | | |
| 30 | `upgrades.TEMPLATE_TOP_PADDING` (upgrades:108) | offset | 4 | | |
| 31 | `upgrades.GREEN_BUTTON_REGION` (upgrades:382) | region | (100, 330, 1500, 900) | | |
| 32 | `upgrades.CRAFTED_REGION` (upgrades:443) | region | (750, 140, 1460, 860) | | |
| 33 | `upgrades._menu_open` (upgrades:266) | region | (1540, 5, 1600, 55) | inline | |
| 34 | `collect.HUD` (collect:19) | 6 regions | (0,0,360,320),(1230,0,1600,330),(0,380,160,660),(0,700,340,900),(340,780,820,900),(1270,380,1600,900) | vùng che khi tìm bubble | |
| 35 | `collect.CART_WINDOW_REGION` (collect:22) | region | (500, 500, 1100, 800) | | |
| 36 | `collect.SAFE_TAP` (collect:24) | tap | (1544, 578) | = `fp.SAFE_CLOSE_POINT` | |
| 37 | `collect.BB_CART_SEARCH` (collect:113) | region | (300, 60, 1300, 500) | | |
| 38 | `collect.BB_CART_BUTTON_REGION` (collect:114) | region | (300, 600, 1300, 800) | | |
| 39 | `helperhut.WINDOW_CLOSE_REGION` (helperhut:21) | region | (1300, 20, 1480, 130) | | |
| 40 | `helperhut.BAR_REGION` (helperhut:22) | region | (300, 600, 1300, 800) | | |
| 41 | `helperhut.ASSIGN_REGION` (helperhut:23) | region | (900, 150, 1500, 800) | | |
| 42 | `helperhut.CONFIRM_REGION` (helperhut:24) | region | (500, 500, 1100, 800) | | |
| 43 | `helperhut.SAFE_TAP` (helperhut:25) | tap | (1544, 578) | | |
| 44 | `helperhut.LIST_SCROLL` (helperhut:26) | swipe | (1100, 700, 1100, 300) | | |
| 45 | `obstacles.HUD` (obstacles:19) | 6 regions | giống `collect.HUD` | | |
| 46 | `obstacles.REMOVE_REGION` (obstacles:21) | region | (300, 600, 1300, 800) | | |
| 47 | `obstacles.SAFE_TAP` (obstacles:22) | tap | (1544, 578) | | |
| 48 | `supertroop.BARREL_SEARCH` (supertroop:18) | region | (100, 100, 700, 450) | | |
| 49 | `supertroop.WINDOW_BADGE_REGION` (supertroop:20) | region | (650, 20, 950, 200) | | |
| 50 | `supertroop.COUNTER_REGION` (supertroop:21) | region | (200, 55, 360, 115) | | |
| 51 | `supertroop.CLOSE_REGION` (supertroop:22) | region | (1300, 30, 1450, 140) | | |
| 52 | `supertroop.CARD_COLUMNS` (supertroop:23) | list | (345, 645, 945, 1245) | | |
| 53 | `supertroop.CARD_ROWS` (supertroop:24) | list | (370, 745) | | |
| 54 | `supertroop.CARD_TAP_DY` (supertroop:25) | offset | 160 | | |
| 55 | `supertroop.SCROLL` (supertroop:26) | swipe | (800, 800, 800, 420) | | |
| 56 | `supertroop.DIALOG_CLOSE_REGION` (supertroop:27) | region | (1350, 20, 1470, 120) | | |
| 57 | `supertroop.ACTIVATE_REGION` (supertroop:28) | region | (980, 700, 1260, 850) | | |
| 58 | `supertroop.POTION_REGION` (supertroop:29) | region | (740, 740, 1000, 850) | | |
| 59 | `rewards.EVENTS_BUTTON` (rewards:11) | tap | (395, 838) | | |
| 60 | `rewards.EVENTS_TITLE_REGION` (rewards:12) | region | (650, 30, 950, 105) | | |
| 61 | `rewards.EVENTS_CLOSE` (rewards:13) | tap | (1318, 66) | | |
| 62 | `builder_base.BB_BOAT_REGION` (builder_base:24) | region | (1350, 120, 1600, 320) | | |
| 63 | `builder_base.BB_BATTLE_REGION` (builder_base:25) | region | (0, 700, 220, 900) | | |
| 64 | `builder_base.BB_BATTLE_BUTTON` (builder_base:26) | tap | (104, 800) | | |
| 65 | `builder_base.BB_FIND_NOW_REGION` (builder_base:27) | region | (1000, 520, 1380, 660) | | |
| 66 | `builder_base.BB_TIMER_REGION` (builder_base:28) | region | (650, 10, 950, 55) | | |
| 67 | `builder_base.BB_END_REGION` (builder_base:29) | region | (600, 700, 1000, 820) | | |
| 68 | `builder_base.BB_BONUS_REGION` (builder_base:30) | region | (600, 130, 1000, 230) | | |
| 69 | `builder_base.BB_OKAY_REGION` (builder_base:31) | region | (650, 640, 950, 760) | | |
| 70 | `builder_base.MACHINE_CARD` (builder_base:32) | tap | (160, 795) | | |
| 71 | `builder_base.CARD_Y` (builder_base:34) | y | 795 | | |
| 72 | `builder_base.CARD_XS` (builder_base:33) | list | 304 + 126.4*i (10) | công thức, phải đổi pitch | |
| 73 | `builder_base.HOME_BOAT_PANS` (builder_base:116) | pans | ((400,450,800,150)) x2 | | |
| 74 | `builder_base.BB_BOAT_PANS` (builder_base:118) | pans | ((1000,350,750,600),(600,600,1100,250)) | | |
| 75 | `builder_base.BB_CORNER_PANS` (builder_base:122) | pans | ((1400,150,500,750),) x3 | | |
| 76 | `builder_base.SAFE_TAP` (builder_base:123) | tap | (1544, 578) | | |
| 77 | `builder_base.HOME_UI_ZONES` (builder_base:125) | 6 regions | (0,0,400,320),(1230,0,1600,330),(0,380,160,660),(0,700,340,900),(340,780,820,900),(1270,380,1600,900) | | |
| 78 | `smart.planner.WAR_BUTTON_REGION` (smart/planner:10) | region | (0, 500, 220, 660) | | |
| 79 | `smart.planner.WINDOW_TITLE_REGION` (smart/planner:11) | region | (300, 20, 1300, 200) | | |
| 80 | `smart.planner.COST_X` (smart/planner:12) | range | (1400, 1570) | | |
| 81 | `zoomnorm.SEARCH_BOX` (zoomnorm:55) | region | (120, 50, 1480, 760) | đo lại để chuẩn hoá zoom | |

---

# C. Hình học chiến lược

Chỉ cần nếu dùng **edragon / dragon / csv / lootmax / redline**. Riêng **AllTroops + deploy_zone** đã chạy theo kích thước khung, không cần mục này (trừ `BASE_CENTRE`).

| # | Hằng số (file:dòng) | Kiểu | Cũ (1600x900) | Ghi chú | Mới |
|---|---|---|---|---|---|
| 1 | `geometry.FOUR_SIDES` (geometry:5) | 4 cạnh | ((385,624),(160,456)), ((163,414),(690,24)), ((913,17),(1399,381)), ((1415,466),(1112,711)) | 4 cạnh của làng khi zoom out | |
| 2 | `geometry.FOUR_SIDES_REVERSED` (geometry:12) | 4 cạnh | ((1123,711),(1451,460)), ((1444,398),(949,26)), ((658,22),(167,392)), ((168,465),(476,701)) | | |
| 3 | `geometry.THREE_SIDES` (geometry:21) | 3 cạnh | lấy `REVERSED[0..2]` | không có giá trị riêng; cập nhật theo REVERSED | |
| 4 | `attacklogic.BASE_CENTRE` (attacklogic:489) | tap | (800, 430) | fallback tâm làng — AllTroops dùng | |
| 5 | `attacklogic.HUD_BOXES` (attacklogic:491) | 7 regions | (0,0,340,255),(690,0,910,100),(1225,0,1600,215),(0,600,235,720),(215,625,485,720),(1320,560,1600,720),(0,712,1600,900) | vùng cấm tap | |
| 6 | `attacklogic.SCREEN_MARGIN` (attacklogic:490) | margin | 12 | | |
| 7 | `attacklogic.BAR_FULL_X` (attacklogic:622) | x | 1400 | bar đầy → có card ẩn | |
| 8 | `attacklogic.BAR_SCROLL_LEFT` (attacklogic:623) | swipe | (1300, 812, 300, 812, 500) | | |
| 9 | `attacklogic.BAR_SCROLL_BACK` (attacklogic:624) | swipe | (300, 812, 1300, 812, 500) | | |
| 10 | `attacklogic.SMALL_SHIFT` (attacklogic:500) | px | 30 | | |
| 11 | `attacklogic.MIN_TH_DISTANCE` (attacklogic:501) | px | 140 | | |
| 12 | `attacklogic.RAGE_SPACING_SIDE` (attacklogic:68) | px | 140 | | |
| 13 | `attacklogic.RAGE_FORWARD_1` (attacklogic:69) | px | 160 | | |
| 14 | `attacklogic.RAGE_FORWARD_2` (attacklogic:70) | px | 300 | | |
| 15 | `attacklogic.RAGE_RIGHT_SHIFT` (attacklogic:71) | px | 50 | | |
| 16 | `attacklogic.QUAKE_NEAR/FAR` (attacklogic:72-73) | px | 130 / 250 | | |
| 17 | `attacklogic.FREEZE_FORWARD_1/2` (attacklogic:74-75) | px | 300 / 420 | suy ra từ RAGE_FORWARD_2 | |
| 18 | `attacklogic.FREEZE_SIDE` (attacklogic:76) | px | 60 | | |
| 19 | `attacklogic.EVENT_TROOP_WIDTH` (attacklogic:86) | px | 280 | | |
| 20 | `lootmax.FIELD` (lootmax:28) | region | (40, 30, 1560, 690) | vùng thả quân | |
| 21 | `lootmax.MAP_CENTRE` (lootmax:228) | tap | (800, 430) | | |
| 22 | `lootmax.RAGE_DEPTH` (lootmax:229) | px | 125 | | |
| 23 | `lootmax.SUPPORT_DEPTH` (lootmax:230) | px | 215 | | |
| 24 | `lootmax.RUN_GAP` (lootmax:231) | px | 300 | | |
| 25 | `redline.UI_REGIONS` (redline:31) | 6 regions | (0,0,380,250),(680,0,920,95),(1230,0,1600,210),(0,630,230,720),(1320,570,1600,720),(0,725,1600,900) | | |
| 26 | `redline.TILE_PX` (redline:18) | px | 17 | | |
| 27 | `redline.BUILDING_RUN_PX` (redline:20) | px | 24 | | |
| 28 | `redline.LINE_KERNEL_PX` (redline:22) | px | 31 | | |
| 29 | `redline.MIN_BORDER_EXTENT_PX` (redline:24) | px | 60 | | |
| 30 | `redline.ENTER_GROUND_PX` (redline:25) | px | 24 | | |
| 31 | `redline.STEP_PX` (redline:26) | px | 3 | | |
| 32 | `redline.EDGE_MARGIN_PX` (redline:30) | px | 10 | | |
| 33 | `redline.BAND_FROM/TO_PX` (redline:42) | px | 10 / 60 | | |
| 34 | `csv_script.SIEGE_BAR_REGION` (csv:36) | region | (17, 733, 1584, 884) | = `fp.TROOP_BAR_REGION` | |
| 35 | `csv_script.SAFE_X_MIN/MAX` (csv:34) | px | 5 / 1595 | | |
| 36 | `csv_script.SAFE_Y_MIN/MAX` (csv:33,35) | px | 30 / 725 | | |
| 37 | `csv_script.TILE_PX` (csv:30) | px | 12 | | |
| 38 | `csv_script.NO_DROP_ZONES` (csv:38) | 2 regions | (0,40,240,250), (0,620,240,900) | | |

> `deploy_zone._ui_mask` đã có nhánh 860 (dòng 120-128) — không cần đổi. `alltroops` dùng toạ độ tương đối theo khung + zone mask — không cần đổi (trừ `BASE_CENTRE` ở trên).

---

# D. Tính năng phụ (làm sau)

## D1. Xếp hạng / Hội chiến / Thủ đô

| # | Hằng số (file:dòng) | Kiểu | Cũ | Mới |
|---|---|---|---|---|
| 1 | `ranked.RANKED_CARD_REGION` (ranked:23) | region | (500, 590, 920, 780) | |
| 2 | `ranked.RANKED_TITLE_REGION` (ranked:24) | region | (500, 520, 920, 620) | |
| 3 | `ranked.SIGNUP_DIALOG_REGION` (ranked:25) | region | (380, 90, 1220, 180) | |
| 4 | `ranked.SIGNUP_CONFIRM_REGION` (ranked:26) | region | (880, 640, 1300, 780) | |
| 5 | `ranked.COUNTER_REGION` (ranked:27) | region | (660, 670, 800, 720) | |
| 6 | `ranked.ARMY_TITLE_REGION` (ranked:28) | region | (20, 140, 300, 195) | |
| 7 | `ranked.ARMY_ATTACK_REGION` (ranked:29) | region | (1250, 750, 1580, 850) | |
| 8 | `ranked.CONFIRM_TITLE_REGION` (ranked:30) | region | (580, 195, 1020, 270) | |
| 9 | `ranked.CONFIRM_ATTACK_REGION` (ranked:31) | region | (820, 540, 1090, 650) | |
| 10 | `war.WAR_ICON_REGION` (war:20) | region | (0, 500, 220, 660) | |
| 11 | `war.WAR_HEADER_REGION` (war:21) | region | (600, 100, 1000, 200) | |
| 12 | `war.WAR_ATTACKS_LEFT_REGION` (war:22) | region | (550, 180, 1050, 280) | |
| 13 | `war.WAR_MAP_REGION` (war:23) | region | (180, 230, 1420, 890) | |
| 14 | `war.WAR_POPUP_ATTACK_REGION` (war:24) | region | (880, 600, 1150, 760) | |
| 15 | `war.WAR_RETURN_HOME_REGION` (war:25) | region | (0, 700, 260, 900) | |
| 16 | `capital.TITLE_REGION` (capital:20) | region | (640, 25, 960, 100) | |
| 17 | `capital.RAID_MAP_BUTTON` (capital:21) | tap | (1495, 815) | |
| 18 | `capital.RETURN_HOME_BUTTON` (capital:22) | tap | (105, 800) | |
| 19 | `capital.MAP_BUTTON` (capital:23) | tap | (105, 800) | |
| 20 | `capital.ATTACK_REGION` (capital:24) | region | (840, 740, 1050, 860) | |
| 21 | `capital.DISTRICTS` (capital:26) | 7 taps | (905,840),(580,830),(1130,790),(770,650),(975,565),(410,870),(760,380) | |
| 22 | `capital.CARD_XS` (capital:27) | list | 178 + 126.4*i (11) | |
| 23 | `capital.CARD_Y` (capital:28) | y | 815 | |
| 24 | `capital.AIRSHIP_PANS` (capital:19) | pan | (400, 600, 1100, 300) | |
| 25 | `capital.CONFIRM_TITLE_REGION` (capital:188) | region | (500, 80, 1100, 180) | |
| 26 | `capital.CONFIRM_ATTACK_REGION` (capital:189) | region | (1150, 440, 1500, 580) | |
| 27 | `capital.NEXT_RAID_REGION` (capital:190) | region | (600, 740, 1000, 860) | |

## D2. Clan Games / Donate / Profile

| # | Hằng số (file:dòng) | Kiểu | Cũ | Mới |
|---|---|---|---|---|
| 1 | `CLAN_GAMES_CLOSE` (fp:109) | tap | (1421, 59) | |
| 2 | `CLAN_GAMES_REGION` (fp:110) | region | (503, 141, 1443, 683) | |
| 3 | `CLAN_GAMES_FINISHED_REGION` (fp:111) | region | (161, 765, 468, 847) | |
| 4 | `CLAN_GAMES_SWIPE` (fp:112) | swipe | (975, 638, 974, 287, 300) | |
| 5 | `CLAN_GAMES_ACTIVE_REGION` (fp:113) | region | (587, 157, 781, 390) | |
| 6 | `CLAN_GAMES_COLOR_TEST` (fp:114) | tap | (620, 327) | |
| 7 | `CC_TRASH` (fp:115) | tap | (1225, 672) | |
| 8 | `CC_EDIT` (fp:117) | tap | (1111, 170) | |
| 9 | `CC_CONFIRM` (fp:118) | tap | (1174, 774) | |
| 10 | `CC_SWIPE` (fp:119) | swipe | (1206, 494, 660, 500, 700) | |
| 11 | `CC_SWIPE_BACK` (fp:120) | swipe | (660, 500, 1206, 494, 700) | |
| 12 | `CC_REQUEST_REGION` (fp:121) | region | (277, 318, 1330, 678) | |
| 13 | `EDIT_ARMY_TROOP` (fp:122) | tap | (757, 301) | |
| 14 | `EDIT_ARMY_TROOP_SWIPE_BACK` (fp:124) | swipe | (528, 700, 1180, 700, 200) | |
| 15 | `EDIT_ARMY_TROOP_STEP_SWIPE` (fp:125) | swipe | (1100, 700, 600, 700, 600) | |
| 16 | `EDIT_ARMY_TROOP_REMOVE1` (fp:127) | tap | (797, 265) | |
| 17 | `EDIT_ARMY_SPELL` (fp:129) | tap | (764, 526) | |
| 18 | `EDIT_ARMY_SPELL_REMOVE1` (fp:130) | tap | (797, 379) | |
| 19 | `EDIT_ARMY_SPELL_REMOVE2` (fp:131) | tap | (925, 380) | |
| 20 | `EDIT_ARMY_DONE` (fp:132) | tap | (322, 91) | |
| 21 | `EDIT_ARMY_REGION` (fp:133) | region | (25, 519, 1581, 885) | |
| 22 | `clangames.TROOP_ROW_REGION` (clangames:77) | region | (690, 230, 1570, 370) | |
| 23 | `clangames.SPELL_ROW_REGION` (clangames:78) | region | (690, 345, 1570, 485) | |
| 24 | `clangames.ROW_MINUS_OFFSET` (clangames:76) | offset | (37, -36) | |
| 25 | `donate.CHAT_BUTTON` (donate:18) | tap | (85, 450) | |
| 26 | `donate.CHAT_PANEL` (donate:19) | region | (0, 90, 610, 800) | |
| 27 | `donate.CHAT_CLOSE` (donate:20) | tap | (655, 410) | |
| 28 | `donate.CHAT_SCROLL_DOWN` (donate:21) | swipe | (300, 650, 300, 250) | |
| 29 | `donate.WINDOW_REGION` (donate:23) | region | (600, 60, 1600, 860) | |
| 30 | `donate.CARD_AREA` (donate:117) | region | (620, 170, 1480, 740) | |
| 31 | `donate.DONATED_STRIP` (donate:118) | region | (640, 770, 1460, 860) | |
| 32 | `donate.CARD_PITCH` (donate:119) | offset | (114, 143) | |
| 33 | `donate.REQUEST_LABEL_ABOVE` (donate:122) | offset | (230, 110) | |
| 34 | `donate.WINDOW_BODY` (donate:169) | region | (620, 170, 1480, 870) | |
| 35 | `profile_manager.SCROLL_UP` (profiles:51) | swipe | (1133, 187, 1152, 773) | |
| 36 | `profile_manager.SCROLL_DOWN` (profiles:52) | swipe | (1152, 773, 1133, 187) | |
| 37 | `HOME_OPEN_SETTINGS` (fp:25) | tap | (85, 100) | chỉ cần nếu không dùng shared_prefs |
| 38 | `HOME_SETTINGS_TAB` (fp:26) | tap | (1265, 75) | |
| 39 | `HOME_OPEN_PROFILES` (fp:27) | tap | (1054, 172) | |
| 40 | `HOME_CLOSE_SETTINGS` (fp:28) | tap | (1398, 70) | |
| 41 | `HOME_CLOSE_PROFILES` (fp:29) | tap | (54, 60) | |

## D3. Smart / New UI (hiếm dùng)

| # | Hằng số (file:dòng) | Kiểu | Cũ | Mới |
|---|---|---|---|---|
| 1 | `smart/selfheal.LABELS['army_button']` (selfheal:78) | region | (0, 780, 420, 900) | |
| 2 | `smart/selfheal.LABELS['attack_button']` (selfheal:79) | region | (0, 700, 220, 900) | |
| 3 | `smart/selfheal.LABELS['build_button']` (selfheal:80) | region | (1380, 700, 1600, 900) | |
| 4 | `smart/selfheal.LABELS['shop_button_home']` (selfheal:81) | region | (1420, 380, 1600, 540) | |
| 5 | `smart/selfheal.LABELS['return_home']` (selfheal:82) | region | (600, 680, 1000, 860) | |
| 6 | `smart/selfheal.LABELS['end_battle']` (selfheal:83) | region | (0, 610, 260, 730) | |
| 7 | `smart/selfheal.LABELS['surrender_battle']` (selfheal:84) | region | (0, 610, 260, 730) | |
| 8 | `smart/selfheal.LABELS['next_button']` (selfheal:85) | region | (1340, 560, 1600, 720) | |
| 9 | `smart/selfheal.LABELS['okay_button']` (selfheal:86) | region | (380, 380, 1220, 760) | |
| 10 | `NEW_UI_INTRO_STEPS` (fp:143–175) | 31 tap/swipe | chỉ dùng khi tài khoản mới / intro | |

---

# E. Không cần đổi (giữ nguyên)

Các nhóm sau **không phải toạ độ màn hình** hoặc đã xử lý theo kích thước khung:

- Ngưỡng, màu HSV, thời gian (`THRESHOLD`, `SECONDS`, `INTERVAL`, `TIMEOUT`, `COLOR`, `HSV`, `TOL…`).
- `adb.EXPECTED_SIZE`, `EXPECTED_DPI`, `DISPLAY_MODES` — đã có cơ chế mode.
- `BATTLE_FASTFORWARD_REGION`, `CHEST_CONTINUE_SEARCH_REGION` — full-screen, crop tự cắt.
- `vision.is_battle_end`, `find_army_dropdown`, `is_home_village` (non-compact), `find_okay_button`, `find_townhall` — dùng toạ độ tương đối/theo template.
- `deploy_zone` UI mask — đã có nhánh 860.
- `alltroops`, `lootmax._inside`, `csv_script` phần lớn — dùng toạ độ tương đối theo khung/vùng thả.
- `ui2_zoom` — lấy bounds thiết bị tại runtime, không hard-code.
- `zoomnorm.TRAVEL_RANGE` — khoảng tìm kiếm gesture, hiệu chuẩn động.
- Các hằng số có **usage = 0** (không dùng ở đâu): `HOME_UPGRADES_BUTTON`, `HOME_ACTIVATE_SUPER_REGION`, `HOME_ACTIVATE_SUPER_DARK`, `WALL_UPGRADE_*`, `WALL_CHAIN_CONFIRM_BUTTON`, `WALL_ADD_BUTTON`, `WALL_REMOVE_BUTTON`, `WALL_COST_*`, `BATTLE_END_CONFIRM_BUTTON`, `CC_REQUEST`, `EDIT_ARMY_TROOP_SWIPE`, `EDIT_ARMY_TROOP_REMOVE2`, `HOME_BUTTONS_RIGHT_REGION`.

---

# F. Thứ tự làm đề xuất

1. **A1 + A2 + A3** — vòng tấn công (bắt buộc).
2. **B1 + B2 (walls/upgrades trước)** — làng & thợ.
3. **C** — chỉ khi chuyển sang edragon/dragon/csv/lootmax.
4. **B2 (collect/helper/obstacles/supertroop/rewards)** — tính năng làng.
5. **D** — xếp hạng/hội chiến/thủ đô/clan games/donate/profile.
6. **E** — kiểm tra lại, không đo.

## Tổng số mục

| Nhóm | Số mục | Ghi chú |
|---|---:|---|
| A1 — fp vòng tấn công | 34 | phải đo mới |
| A2 — fp đã có `_860` | 19 | chỉ nối code, không đo |
| A3 — module/inline vòng tấn công | 27 | phải đo mới |
| B1 — fp làng/thợ | 16 | phải đo mới |
| B2 — module làng/thợ | 81 | phải đo mới |
| C — hình học chiến lược | 38 | chỉ khi dùng edragon/dragon/csv/lootmax/redline |
| D1 — ranked/war/capital | 27 | làm sau |
| D2 — clan games/donate/profile | 41 | làm sau |
| D3 — smart/new UI | 10 | hiếm dùng |
| **Tổng cần đo mới** | **274** | gồm cả mục "có thể giữ" và trùng nghĩa |

Sau khi gộp các hằng số trùng nghĩa (SAFE_TAP ×5, BUILD_BUTTON ×2, MENU_CLOSE ×2,
SIEGE_BAR = TROOP_BAR, HOME_CONFIRM = BATTLE_ATTACK_CONFIRM), số giá trị thực cần đo
còn khoảng **260**. Riêng để loop tấn công chạy được chỉ cần **A1 + A3 ≈ 61 mục**.

---

# G. Danh mục theo file (để làm 1 lượt)

| File | Nhóm | Việc cần làm |
|---|---|---|
| `source/fixed_points.py` | A1, A2, B1, D2 | thêm/điền các hằng số `_860`; nối các hằng số đã có |
| `source/actions.py` | A3 | 7 vùng + 2 swipe |
| `source/battle_end.py` | A3 | 5 hằng số (nếu bật END_BATTLE) |
| `source/farming.py` | A3 | 3 vùng + 2 tap card |
| `source/main.py` | A3 | 1 vùng + 4 tap |
| `source/vision.py` | A3 | 1 vùng `find_army_bars`; kiểm tra nhánh 860 |
| `source/walls.py` | B2 | 5 vùng + offset |
| `source/upgrades.py` | B2 | ~20 hằng số (tab, counter, list) |
| `source/collect.py` | B2 | 5 mục (HUD 6 vùng) |
| `source/helperhut.py` | B2 | 6 mục |
| `source/obstacles.py` | B2 | 3 mục (HUD 6 vùng) |
| `source/supertroop.py` | B2 | 11 mục |
| `source/rewards.py` | B2 | 3 mục |
| `source/builder_base.py` | B2 | 15 mục (BB + pan + HUD) |
| `source/smart/planner.py` | B2 | 3 mục |
| `source/smart/selfheal.py` | D3 | 9 vùng (chỉ khi bật Smart self-heal) |
| `source/zoomnorm.py` | B2 | `SEARCH_BOX` |
| `source/ranked.py` | D1 | 9 mục |
| `source/war.py` | D1 | 6 mục |
| `source/capital.py` | D1 | 12 mục + 7 điểm district |
| `source/clangames.py` | D2 | 3 mục + các `fp.*` trong A1/D2 |
| `source/donate.py` | D2 | 12 mục |
| `source/profiles/profile_manager.py` | D2 | 2 swipe (+ 5 tap settings nếu không dùng shared_prefs) |
| `source/attack/geometry.py` | C | 8 điểm (4 cạnh ×2) |
| `source/attack/attacklogic.py` | C | `BASE_CENTRE`, `HUD_BOXES` + các khoảng px |
| `source/attack/lootmax.py` | C | `FIELD`, `MAP_CENTRE` + 3 depth |
| `source/attack/redline.py` | C | `UI_REGIONS` + 8 hằng số px |
| `source/attack/csv_script.py` | C | `SIEGE_BAR_REGION`, `NO_DROP_ZONES`, giới hạn an toàn |
