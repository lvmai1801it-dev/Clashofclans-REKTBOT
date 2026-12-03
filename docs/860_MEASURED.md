# Toạ độ 860x732 đo trực tiếp trên MEmu (127.0.0.1:21523)

Đo ngày 02/12/2026, màn hình **860x732, density 160**.
Ảnh gốc lưu tại `runtime/logs/calib_860/`:

| Ảnh | Nội dung |
|---|---|
| `01_home.png` | Làng chính |
| `02_battle_menu.png` | Menu Multiplayer / Ranked |
| `03_my_army.png` | My Army (sau Find a Match) |
| `04_scouting.png` | Màn do thám đối thủ (đang đếm ngược) |
| `05_build_menu.png` | Build → Buildings & Heroes |
| `06_league_overview.png` | League Overview |
| `07_wall_selected.png` | Chọn tường (thanh Info/Upgrade) |
| `08_wall_info.png` | Thông tin tường |
| `09_confirm_dialog.png` | Dialog Confirm Exit (mẫu dialog xác nhận) |

> Các giá trị dưới đây đo bằng template matching / phân tích màu trên ảnh thật.
> Độ tin cậy: **★ = đo chính xác**, **☆ = ước lượng từ ảnh, cần xác nhận**.

---

## 1. Làng chính — đã đo

| Hằng số | Giá trị 860 | Nguồn | Tin cậy |
|---|---|---|---|
| `HOME_ATTACK_BUTTON` | (63, 661) | tâm nút Battle, bbox (14,601,112,721) | ★ |
| `HOME_ATTACK_BUTTON_REGION` | (10, 595, 120, 730) | bao trọn nút Battle | ★ |
| `HOME_BUILD_BUTTON` | (797, 674) | tâm nút Build | ★ |
| `HOME_BUILDER_COUNT_REGION` | (748, 590, 800, 622) | "1/5" ở (760..789, 602..615) | ★ |
| `SAFE_CLOSE_POINT` | (250, 120) | vùng cỏ/không UI, đã test deselected | ★ |
| `HOME_ARMY_TAB_CLOSE` | (790, 187) | nút X của cửa sổ My Army | ★ |
| `LEAGUE_OVERVIEW_CLOSE` | (792, 192) | X đỏ của League Overview | ★ |
| `HOME_STAR_BONUS_OKAY` | — | chưa gặp popup | — |
| `COLLECTOR_SEARCH_REGION` | (60, 80, 800, 630) | ước lượng vùng làng, tránh HUD | ☆ |

## 2. Menu tấn công — đã đo

| Hằng số | Giá trị 860 | Nguồn | Tin cậy |
|---|---|---|---|
| `HOME_FIND_BATTLE_BUTTON` | (147, 495) | nút Find a Match, bbox (39,464,255,527) | ★ |
| `HOME_CONFIRM_ATTACK_BUTTON` | (717, 536) | nút Attack! trong My Army | ★ |
| `BATTLE_ATTACK_CONFIRM_860` | (717, 536) | trùng giá trị trên | ★ |
| `HOME_BUTTONS_LEFT_REGION` | (0, 650, 200, 732) | chứa nút Edit Army (72,701) | ★ |
| `HOME_MENU_BUILDERS_TAB` | (545, 685) | tab builders trong Build menu | ★ |
| `HOME_MENU_CLOSE` | (837, 25) | X đỏ của Build menu, bbox (822,10,853,40) | ★ |
| `HOME_MENU_OPEN_CHECK_REGION` | (820, 8, 855, 42) | vùng X của Build menu | ★ |

## 3. Màn do thám / trong trận — đã đo

| Hằng số | Giá trị 860 | Nguồn | Tin cậy |
|---|---|---|---|
| `BATTLE_END_BUTTON` / `BATTLE_END_BUTTON_860` | (70, 596) | template End Battle khớp 1.000 | ★ |
| `BATTLE_NEXT_BUTTON` / `BATTLE_NEXT_BUTTON_860` | (775, 577) | nút Next, bbox (698,542,852,613) | ★ |
| `END_BUTTON_REGION` (battle_end) | (10, 570, 130, 625) | bao nút End Battle | ★ |
| `ENEMY_GOLD_REGION_860` | (42, 64, 180, 88) | số vàng ở y 70..81 | ★ |
| `ENEMY_ELIXIR_REGION_860` | (42, 94, 180, 118) | số elixir ở y 100..111 | ★ |
| `ENEMY_DARK_REGION_860` | (42, 126, 180, 150) | số dark ở y 132..143 | ★ |
| `LOOT_BAR_DARK_REGION_860` | (705, 95, 828, 102) | thanh dark ở y ~96..100 | ★ |
| `LOOT_BAR_GOLD_REGION_860` | (650, 22, 825, 28) | giữ nguyên — đúng | ★ |
| `LOOT_BAR_ELIXIR_REGION_860` | (650, 70, 825, 76) | giữ nguyên — đúng | ★ |
| `TROOP_BAR_Y_860` | 632 | mép trên thanh quân | ★ |
| `TROOP_BAR_REGION` | (0, 632, 860, 732) | thanh quân đầy đủ | ★ |
| `TROOP_COUNT_X_OFFSET` | 17 | nhãn "xN" lệch phải tâm card | ★ |
| `TROOP_COUNT_Y_OFFSET` | 22 | nếu tab template là art slice (tâm y=680) | ★ |
| `TROOP_COUNT_BOX_WIDTH` | 30 | vừa "xN" | ★ |
| `TROOP_COUNT_BOX_HEIGHT` | 18 | vừa "xN" | ★ |
| `TROOP_SLOT_CENTRES_860` | 60,132,204,276,366,436,508,580,650,726,797 | 5 card đầu đo trực tiếp, phần còn lại theo quy luật | ☆ |

**Tab quân đã cắt và kiểm tra** (lưu tại `runtime/templates_860x732/tabs/`):

| File | Card | Kích thước | Score khi detect scale 1.0 |
|---|---|---|---|
| `troop_edragon.png` | Electro Dragon | 59x40 | 1.000 |
| `troop_balloon.png` | Balloon | 59x40 | 1.000 |
| `hero_warden.png` | Grand Warden | 60x40 | 1.000 |
| `hero_duke.png` | Duke | 60x40 | 1.000 |
| `spell_freeze.png` | Freeze | 59x40 | 1.000 |

Tâm card detect được: (60,680), (132,680), (204,680), (276,680), (369,680).

## 4. Dialog xác nhận (mẫu cho End Battle)

| Hằng số | Giá trị 860 | Ghi chú |
|---|---|---|
| `battle_end.CONFIRM_REGION` | (400, 390, 660, 500) | bao nút Okay |
| Nút Okay xanh | tâm (534, 445), bbox (445,408,623,482) | khớp `battle_end_okay.png` score 0.9998 |
| Nút Cancel cam | tâm (325, 444) | |

## 5. Build menu / thợ / nâng cấp — đã đo

| Hằng số | Giá trị 860 | Tin cậy |
|---|---|---|
| `upgrades.BUILD_BUTTON` | (797, 674) | ★ |
| `upgrades.MENU_CLOSE` | (837, 25) | ★ |
| `upgrades.TABS['builders']` | (545, 685) | ★ |
| `upgrades.TABS['lab']` | (635, 685) | ★ |
| `upgrades.TABS['equipment']` | (725, 685) | ★ |
| `upgrades.TABS['pets']` | (815, 685) | ★ |
| `upgrades.COUNTER_BOX` | 22 | ★ |
| `upgrades.COUNTER_Y` | (690, 712) | ★ |
| `upgrades.BUILDERS_TAB_COUNTER` | (523, 688, 567, 712) | ★ |
| `upgrades.LIST_X` | (510, 850) | ★ |
| `upgrades.LIST_Y` | (55, 660) | ★ |
| `upgrades.CARD_PROBE_X` | 520 | ★ |
| `upgrades.COST_X` | (720, 850) | ☆ |
| `upgrades.TEMPLATE_X` | (515, 845) | ☆ |
| `upgrades.TEMPLATE_TOP_PADDING` | 2 | ☆ |
| `upgrades.SCROLL` | (840, 640, 840, 100) | ☆ |
| `upgrades.WINDOW_CLOSE_REGION` | (780, 100, 840, 160) | ★ (X của cửa sổ Wall Info) |
| `upgrades.CONFIRM_REGION` | (400, 390, 660, 500) | ★ (dialog mẫu) |
| `upgrades.GREEN_BUTTON_REGION` | (510, 300, 850, 680) | ☆ |
| `upgrades.CRAFTED_REGION` | (400, 100, 850, 680) | ☆ |
| `upgrades._menu_open` | (820, 5, 860, 45) | ★ |
| `UPGRADE_LIST_REGION` | (510, 50, 850, 680) | ★ |
| `HOME_UPGRADE_LIST_TOP_REGION` | (520, 60, 840, 140) | ☆ |
| `HOME_UPGRADE_LIST_BOTTOM_REGION` | (520, 590, 840, 660) | ☆ |
| `HOME_UPGRADE_LIST_UP_START_REGION` | (520, 60, 840, 140) | ☆ |
| `HOME_LIST_SCROLL_UP_SHORTEN_PX` | 15 | ☆ |

## 6. Tường — đã đo

| Hằng số | Giá trị 860 | Tin cậy |
|---|---|---|
| `WALL_ACTION_REGION` / `walls.WALL_ACTION_REGION` | (150, 555, 710, 635) | ★ |
| `WALL_NAME_REGION` / `walls.WALL_NAME_REGION` | (330, 535, 520, 560) | ★ |
| `WALL_UPGRADE_GOLD_BUTTON` | (475, 597) | ★ |
| `WALL_UPGRADE_ELIXIR_BUTTON` | (566, 597) | ★ |
| `WALL_UPGRADE_MORE_BUTTON` | (382, 597) | ★ |
| `WALL_COST_GOLD_REGION` | (435, 555, 515, 580) | ★ |
| `WALL_COST_ELIXIR_REGION` | (525, 555, 605, 580) | ★ |
| `WALL_LEVEL_CHECK_REGION` | (150, 545, 710, 640) | ★ |
| `WALL_BUTTON_REGION` | (150, 555, 710, 640) | ★ |
| `walls.WALL_CONFIRM_TITLE_REGION` | (300, 200, 560, 260) | ☆ (chưa mở dialog chain) |
| `walls.WALL_BATCH_TITLE_REGION` | (300, 220, 560, 280) | ☆ |
| `walls.WALL_BATCH_OKAY_REGION` | (450, 380, 650, 500) | ☆ |

---

## 7. Còn phải đo (cần 1 trận thật)

| Hằng số | Lý do |
|---|---|
| `BATTLE_RETURN_HOME_BUTTON` | nút Return Home trên màn kết quả |
| `actions.RETURN_HOME_REGION` | vùng tìm template return_home |
| `BATTLE_GOLD/ELIXIR/DARK_TOP_REGION` | 3 vùng loot hàng trên |
| `BATTLE_GOLD/ELIXIR/DARK_BOTTOM_REGION` | 3 vùng loot hàng dưới |
| `BATTLE_STAR_POINTS` | 3 điểm đếm sao |
| `battle_end.DAMAGE_REGION` | % damage trong trận |
| `battle_end.STAR_REGION` | sao trong trận |
| `fastforward` | nút tua nhanh (chỉ hiện khi trận bắt đầu) |
| `SEARCH_CLOUD_REGION` | màn "Searching for opponents..." |
| `SEARCH_UNABLE_REGION` / `SEARCH_UNABLE_RETURN_HOME` | popup "Unable to attack" |
| `HOME_ATTACK_TIMEOUT_REGION` | popup Attack unavailable |
| `PICK_BATTLE_REWARD_REGION` / tap | thưởng trong trận |
| `HOME_STAR_BONUS_OKAY` | popup Star Bonus |
| `WELCOME_BACK_*` | popup Welcome Back |
| `ERROR_POPUP_CHECK_REGION` | vùng popup lỗi |
| `UPGRADE_ZONE_REGION` | icon goblin helper |

---

## 8. Lỗi code phát hiện khi đo (quan trọng)

1. **Digit 860 bị bỏ qua**: `vision.match_digit` bỏ mọi template có `shape[0] < 35`; digit 860 chỉ cao 14–22 px → **tất cả bị skip**, nên đọc loot đối thủ ra 0.
2. **Vùng loot đối thủ bị dịch sai**: `_enemy_loot_regions` (compact) dịch vùng theo anchor `available_loot`, làm vùng vàng từ (42,64) thành (48,78) → cắt trượt số. Nên bỏ dịch anchor ở 860 hoặc đo `ref` đúng.
3. **Vùng ENEMY cũ sai Y**: 85/122/159 → thực tế 64/94/126.
4. **Dark loot bar sai Y**: 118 → thực tế 95–102.
5. **Tab 1600 không dùng được cho 860**: template cũ là art slice 109x69, card 860 là 65x66; scale 0.5/0.42/0.35 chỉ khớp 2 card sai. Cần template 860 + scale 1.0.
6. **Đọc số quân sẽ ra "x9"**: box chứa cả chữ "x"; `int('x9')` sẽ lỗi. Cần bỏ glyph "x" đầu tiên (hoặc chỉ đọc phần số).
7. **`read_builders_free` trả None**: `DIGIT_BATTLE` rỗng + glyph quá nhỏ; cần digit battle 860 hoặc dùng home digits.
8. **`battle_end.END_BUTTON = (115,668)`** rơi vào thanh quân trên 860 → dùng (70,596).
9. **Các hằng số `_860` đã có nhưng chưa dùng**: `HOME_ATTACK_BUTTON_860`, `HOME_FIND_BATTLE_BUTTON_860`, `BATTLE_ATTACK_CONFIRM_860`, `BATTLE_NEXT_BUTTON_860`, `BATTLE_END_BUTTON_860`, `LOOT_BAR_*_860`, `TROOP_SLOT_CENTRES_860`.

## 9. Đề xuất bước tiếp theo

1. Áp các giá trị đã đo vào `fixed_points.py` / `actions.py` / `battle_end.py` / `upgrades.py` / `walls.py`.
2. Sửa 6 lỗi code ở mục 8.
3. Chạy 1 trận hiệu chuẩn **0 quân** để đo màn trong trận + màn kết quả (mục 7).
4. Cập nhật `docs/860_COORDINATES.md` và chạy thử 3–5 trận.

---

## 10. Trạng thái áp dụng (02/12/2026)

Đã áp dụng:

| Hạng mục | Trạng thái |
|---|---|
| `fixed_points.py`: các giá trị 860 ở mục 1–6 | ✅ đã cập nhật |
| `HOME_CONFIRM_ATTACK_BUTTON_860`, `SAFE_CLOSE_POINT_860`, `HOME_BUILD_BUTTON_860`… | ✅ đã thêm |
| `display_profile.apply(860,732)` gọi trong `main.py` | ✅ đã thêm |
| Tabs 860 (5 card army hiện tại) | ✅ đã lưu + detect scale 1.0 |
| `match_digit` (bỏ floor 35px, chỉ nhận 0–9) | ✅ đã sửa |
| `_enemy_loot_regions` (bỏ dịch anchor khi 860) | ✅ đã sửa |
| Vùng ENEMY + dark loot bar | ✅ đã sửa |
| `read_troop_count` (bỏ glyph "x") | ✅ đã sửa |
| `battle_end`: END_BUTTON/REGION/CONFIRM, placeholder damage/star | ✅ đã sửa |
| `upgrades`: TABS, LIST, COUNTER, MENU_OPEN_REGION | ✅ đã sửa |
| `walls`: WALL_ACTION_REGION, WALL_NAME_REGION | ✅ đã sửa |
| `attacklogic.BASE_CENTRE` + fallback TH (430,366) | ✅ đã sửa |
| `farming`: chờ 1.0s sau Find a Match (860) | ✅ đã sửa |
| `upgrade_menu_close.png` / `upgrade_window_close.png` (860) | ✅ đã cắt |

Chưa áp dụng (chờ ảnh từ người dùng):

- Màn kết quả: `BATTLE_RETURN_HOME_BUTTON`, `RETURN_HOME_REGION`, 6 vùng loot, `BATTLE_STAR_POINTS`.
- Trong trận: `DAMAGE_REGION`, `STAR_REGION` (đang dùng placeholder trong khung), fast-forward.
- Search cloud / Unable to attack / Attack timeout.
- Popup Star Bonus / Welcome Back / lỗi.
- Các module làng/thợ còn lại (helper hut, collector, supertroop, ranked, war, capital, clan games, donate, profiles).

### Kiểm tra tự động sau khi áp dụng (trên ảnh thật)

```
home village: True
home loot: (14965001, 10373276)
detect loot: (1693771, 197752, 3350)
detect_tabs: 5 card
  troop_edragon count=9
  troop_balloon count=2
  hero_warden/hero_duke count=None   (hero không có nhãn xN)
  spell_freeze count=1
battle_end END_BUTTON: (70,596)
upgrades._menu_open: True
```

### Trước khi bấm Start

`display_profile.apply()` đã tự động **tạm dừng** `upgrades.due` và `walls.upgrade_walls`
trên 860 (in log `[860x732] Auto-upgrade paused...`) để không tiêu tài nguyên vào sai hàng.
Bạn vẫn nên tắt thêm trong UI:

- `HELPER_HUT_ENABLED = false` (module chưa chuyển toạ độ)
- `UPGRADE_WALLS = false` (đã tự tạm dừng, nhưng tắt cho sạch log)
- `AUTO_UPGRADE_* = false` (đã tự tạm dừng)

Các mục nên giữ:

- `SELECTED_ATTACK_STRATEGY = alltroops`
- `SELECTED_ARMY_SLOT = 8` (Current Army)
- `END_BATTLE_ENABLED = true` (vùng End/Okay đã đúng; damage/sao tạm thời là placeholder)
- `LOOTMAX_ENABLED = false`
- `MULTI_VILLAGE_ENABLED = true` (đang dùng shared_prefs, không cần toạ độ màn hình)

### Sau khi chạy thử

Nếu bot đi được: Home → Battle → Find a Match → My Army → Attack! → tìm trận → đọc loot →
AllTroops thả quân → End Battle → màn kết quả, hãy gửi ảnh:

1. Màn **trong trận** (lúc đang đánh, thấy damage/sao/nút End).
2. Màn **kết quả** (Victory/Defeat, loot, 3 sao, nút Return Home).

Mình sẽ đo nốt 6 vùng loot, 3 điểm sao, `RETURN_HOME_REGION`, `BATTLE_RETURN_HOME_BUTTON`,
`DAMAGE_REGION`, `STAR_REGION`, fast-forward và cập nhật trong một lượt.

---

## 11. Live test trực tiếp trên emulator (02/12/2026)

Đã chạy **một trận thật** bằng chính code của bot (không dùng ảnh):

```
countdown wait -> Battle countdown finished, deploying
tabs before: edragon=9, balloon=2, hero_warden, hero_duke, spell_freeze=1
AllTroops: 9x edragon, 2x balloon, heroes warden+duke
tabs after:  edragon=None, balloon=None  (đã thả hết)
damage đọc được: 34%
result loot đọc được: (16258, 387041, 8705)
Return Home -> home: True
```

Kết quả:
- **Deploy thành công** — số quân trên card giảm về 0; ảnh `runtime/logs/calib_860/live/`.
- **Countdown 25s**: trước đây bot thả quân ngay khi thấy màn do thám → game bỏ qua mọi tap;
  giờ bot chờ label "Battle starts in:" biến mất rồi mới thả.
- **Loot cuối trận** đọc đúng từng đồng (16 258 / 387 041 / 8 705).
- **Damage** đọc đúng 34% (glyph `%` bị bỏ qua, không còn đọc thành `341`).
- Trận bị **Surrender sau 8 giây** để test nên chỉ đạt 39%; muốn 50% thì đặt
  `END_BATTLE_DAMAGE = 50`, `END_BATTLE_NO_CHANGE_SECONDS = 0` (hoặc 45).

### Zoom-out bị kéo khung hình

`ui2_zoom.zoom_out_multi` cũ giữ một ngón ở tâm và chỉ kéo ngón còn lại từ `tâm+400`
về tâm → **trung điểm gesture dịch sang trái 200 px**, game pan camera theo. Trên 860
(23% chiều ngang) nên rất rõ. Đã sửa thành pinch đối xứng:
`(cx-400,cy)+(cx+400,cy) -> (cx,cy)+(cx,cy)` → trung điểm đứng yên, chỉ zoom.

### Pinch phải bơm thẳng vào evdev (02/12/2026)

Trên MEmu 860x732, `stage.gesture` của uiautomator2 **bị Clash bỏ qua hoàn toàn**
cùng một cử chỉ pinch: ảnh trước/sau giống nhau (ORB scale 1.000) trong khi
`input tap`/`input swipe` (một ngón) vẫn ăn. `sendevent` một ngón thiếu
`BTN_TOOL_FINGER` cũng bị bỏ; thêm `BTN_TOOL_FINGER` là tap ăn ngay.

Vì vậy `ui2_zoom` giờ:
1. `_find_touch_device()` đọc `getevent -pl`, lấy `/dev/input/eventN` có
   `ABS_MT_POSITION_X/Y` (bỏ mouse/tablet) và giới hạn trục.
2. `_sendevent_pinch()` ghi protocol B (`ABS_MT_SLOT`/`TRACKING_ID`/`POSITION`/
   `TOUCH_MAJOR`/`PRESSURE`) cho 2 ngón đối xứng, gộp toàn bộ vào **một** lệnh
   `adb shell` (mỗi sự kiện một round-trip adb thì quá chậm, game không đọc ra pinch).
3. Chỉ khi `sendevent` thất bại mới rơi về `stage.gesture`.

Đo lại: pinch 120/740 → 413/447 làm cảnh vật zoom-out thật; gọi 2 lần liên tiếp
đều zoom tiếp. Log: `[ZOOM_MULTI] center=(430,366) pinch (120,366)/(740,366) -> (413,366)/(447,366)`.

## 12. Vòng lặp đầy đủ + các điểm còn lại (02/12/2026)

Sau khi sửa pinch, chạy bot thật (`runtime\run_bot.py --autostart`) liên tục:

```
[HOME] -> [ZOOM] -> [SEARCH] -> [ATTACK] countdown -> AllTroops deploy
-> [END BATTLE] no change 15s -> [BATTLE] Result -> [HOME] -> search tiếp...
```

Nhiều trận liên tiếp OK (damage 17–44%, loot 160k–980k/trận) — bot **không còn dừng**
sau bước zoom.

Đã sửa thêm trong lần này:

| Hạng mục | Thay đổi |
|---|---|
| `BATTLE_STAR_POINTS_860` | đổi sang 3 ô sao thật trên panel kết quả: `(334,134)`, `(424,116)`, `(526,134)` |
| `vision.detect_battle_end_stars` | trên 860 đếm tỉ lệ pixel >190 trong ô 36x36 (>12% = sao sáng); ô rỗng tối đa 171 nên không dương tính giả. Test: frame 0 sao → 0; tô 2 ô → 2 |
| `vision.find_townhall` | trên 860 nâng ngưỡng lên 0.6 (template TH 860 toàn crop rác 18x20, khớp nhiễu 0.41–0.48) → không còn `TH accepted: th13` sai; dùng fallback tâm bản đồ `(430,366)` |
| `vision._save_unknown_th` | bỏ lưu ảnh "unknown TH" trên 860 (mỗi trận đều in "new TH19?" gây nhiễu) |
| `display_profile.apply` | tạm tắt `collect`, `helperhut`, `supertroop`, `obstacles`, `rewards`, `donate` trên 860 (các module còn toạ độ/template 1600, tap có thể trúng building/gem) |

Còn lại (chưa làm, không chặn vòng lặp):
- Template TH thật cho 860 (hiện fallback tâm bản đồ là đủ cho AllTroops).
- `fastforward`, popup search-cloud / "Unable to attack", Welcome Back / Star Bonus
  trên 860 (cần frame thật khi gặp).
- Các module đã tạm tắt ở trên cần đo lại toạ độ/template rồi bật lại.
- `battle_end.STAR_REGION` (sao *trong trận*) vẫn là placeholder; bot dùng damage +
  no-change để kết thúc trận nên chưa ảnh hưởng.



