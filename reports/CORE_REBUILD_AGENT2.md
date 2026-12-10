# CORE REBUILD — AGENT 2/3 — MINIMAL NATIVE HOME VILLAGE CORE

Base: `de96fa24eddcd77dcd9b17d963b9dd492b8f24ad` (Agent 1 handoff).
Phạm vi: thay orchestration Home Village cũ bằng **một core tối giản native 860x732**; không
rebuild Builder Base (Agent 3), không sửa Attack Engine V1.4.

## 1. Luồng cũ → luồng mới

| | Cũ (`farming.run_farming`, 978 dòng) | Mới (`home_core.run`, 246 dòng) |
|---|---|---|
| Trạng thái | `HOME, UPGRADE_WALLS, CHOOSE_ARMY, ARMY_DROPDOWN, ARMY_BARS, READY_TO_ATTACK, SEARCHING, ATTACKING, IN_BATTLE, BATTLE_END` (10) | `HOME, PREPARE, SEARCH, ATTACK, BATTLE, RETURN_HOME` (6) |
| Đường đi | mỗi vòng còn chèn chore, upgrade, walls, CG, donate, request, smart gate, ranked, loot-full, switch | một đường thẳng, không nhánh phụ |
| Điểm trả về | `RECOVERY`, `STOP_BOT`, `END_CONDITION`, `PROFILE_SWITCH` | `RECOVERY`, `END_CONDITION` |
| Feature phụ | gọi 14 module trong 1 vòng | **không import** module nào (test khoá) |
| Strategy | 6 strategy + lootmax + scripted, fallback edragon | **AllTroops duy nhất**; strategy khác → log rõ + `END_CONDITION` |

State transitions (mỗi bước: điều kiện vào → hành động → xác nhận → timeout → thất bại):

| State | Vào khi | Hành động | Xác nhận | Timeout | Thất bại |
|---|---|---|---|---|---|
| HOME | đầu mỗi vòng | đọc frame, `is_home_village`, đóng popup login | HUD home | 10 frame | `RECOVERY` (kèm log actual=builder_base nếu sai làng) |
| PREPARE | ở home | `detect_tabs` + `read_loot` | ≥1 card `troop_/event_` | — | không có quân → `END_CONDITION` |
| SEARCH | đủ quân | Find Battle → Confirm → Next theo filter | `is_in_battle()` | 180 s, tối đa 15 lần Next | `RECOVERY`; “Unable to attack” → đóng dialog, chờ 60 s, quay lại HOME |
| ATTACK | có đối thủ đạt | `zoom_out()` → `alltroops.run_attack()` | engine chạy 1 lần | 0.8 s zoom | crash → `RECOVERY` |
| BATTLE | sau deploy | chờ result, nhận thưởng in-battle, đọc loot/star | `is_battle_end()` | 240 s | `tap_return_home` + home → tiếp; không home → `RECOVERY` |
| RETURN_HOME | có kết quả | chest/return home, `dismiss_home_star_bonus` | `is_home_village()` | 60 s | `RECOVERY`; popup card → `END_CONDITION` (BLOCKED) |

Stop/Pause: mọi vòng chờ gọi `pause_if_needed()` (Stop → `BotStopped`, Pause chặn) và
`_wait()` chia nhỏ thời gian chờ để Stop/Pause có hiệu lực ngay.

## 2. File thay đổi / xoá

| File | Việc |
|---|---|
| `source/home_core.py` | **mới**: 246 dòng, 11 hàm, cổng vào duy nhất của vòng Home Village |
| `source/farming.py` | **xoá** (978 dòng orchestration cũ + 4 helper nội bộ) |
| `source/main.py` | gọi `home_core.run(...)`; bỏ nhánh `STOP_BOT` (chờ 30 phút) và `PROFILE_SWITCH`; xoá `_handle_return_bonus` + 3 tap toạ độ 1600; piggy-bank → log BLOCKED; gỡ `loot_full_confirmed_profiles` (dead sau khi bỏ STOP_BOT); multi-village bị chặn tại điểm gọi (log rõ) |
| `tests/test_home_core.py` | **mới**: 16 test toàn luồng |
| `tests/test_attack_engine.py` | thay test dựa vào `farming._finish_deployment` bằng test “core chạy engine 1 lần, không sweep thêm” |
| `tests/test_profile_state.py` | bỏ các assert về `loot_full_confirmed_profiles` (biến đã xoá) |
| `source/crb/form_window.py` | hint trang Attack: nói rõ core chỉ chạy AllTroops, các tính năng khác đang tách |
| `source/crb/translations_vi_smart.py` | bản dịch cho hint mới |
| `tools/ci_smoke.py` | import `home_core` thay `farming` |
| `tools/audit.py` | tier 3 `home_core` thay `farming`; bỏ mục baseline-clone trỏ `farming.py`; thêm `DETACHED_ENTRY_POINTS` (entry point của feature tách, xem mục 6) |
| `tools/live_bb_only.py`, `live_main_handoff.py`, `live_main_ocr_fail.py`, `test_main_handoff.py` | spy đổi từ `farming.run_farming` sang `home_core.run` |
| `tools/test_handoff_bb.py`, `tools/test_startup_flow.py` | **xoá**: chỉ kiểm thử nội bộ `farming.run_farming` (đã xoá). Agent 3 sẽ dựng lại harness cho BB |

## 3. Legacy code đã loại bỏ

- 978 dòng `farming.py` (10 trạng thái, 3 helper lồng `R/s/F/t`, low-gold recovery, cloud/search
  retry chains, smart/CG/ranked/war/capital hooks, profile switch, STOP_BOT).
- 2 nhánh trả về trong `main` (`STOP_BOT` + vòng chờ 30 phút, `PROFILE_SWITCH`).
- `_handle_return_bonus()` và 3 tap toạ độ 1600 (`RETURN_BONUS_OPEN/CLAIM/CLOSE_POINT`).
- `loot_full_confirmed_profiles` (biến toàn cục + 4 chỗ dùng).
- `piggy_bank` tap loop (toạ độ 1600) → thay bằng log BLOCKED.
- 2 script harness chỉ test orchestration cũ.

Giữ nguyên (theo yêu cầu): `adb`, `control.BotControl`, `ui/bot_worker`, `crb/**`, config/profile,
`vision` + templates 860x732, OCR, `attack/deploy_zone.py` + ONNX, `attack/alltroops.py` (V1.4),
ATTACK_DIRECTIONS + arc-length, harness.

## 4. Đo kích thước (LOC / hàm / nhánh)

| | Trước | Sau | Δ |
|---|---|---|---|
| `farming.py` | 978 dòng, 10 hàm, 222 node nhánh | 0 (xoá) | −978 / −10 |
| `home_core.py` | — | 246 dòng, 11 hàm, 45 node nhánh | +246 / +11 |
| `main.py` | 1276 dòng, 26 hàm, 245 nhánh | 1240 dòng, 25 hàm, 238 nhánh | −36 / −1 / −7 |
| Đường Home Village (farming + main) | 2254 dòng, 467 nhánh | 1486 dòng, 283 nhánh | **−768 dòng (−34%), −184 nhánh (−39%)** |

## 5. Tính năng tạm tách (source giữ nguyên, không bị core gọi)

Walls · Upgrades · Collect · Donate · Helper Hut · Obstacles · Rewards · Super Troops · Clan Games ·
Capital Raid · Ranked · Clan War · Smart · Multi-village · mọi strategy ngoài AllTroops · 50% Loot
Maxxing.

Cách thể hiện với người dùng (không để GUI gây hiểu nhầm):
- log một dòng cố định mỗi phiên: `[HOME_CORE] detached from this loop: ...`;
- hint trang **Attack → Strategy fine tuning** đổi thành “Native 860x732 home core: AllTroops only.
  Walls, upgrades, chores, clan war and multi-village are detached while they are rebuilt.” (+ bản VI);
- chọn strategy khác AllTroops → log `strategy=... is not supported ... stopping instead of switching
  strategy silently` và dừng phiên (`END_CONDITION`), không âm thầm đổi sang strategy khác;
- `LOOTMAX_ENABLED` bật → log nói rõ 50% Loot Maxxing đang tách, AllTroops chạy thay;
- `MULTI_VILLAGE_ENABLED` bật → log “switching is detached”, không chuyển account giữa các vòng.

Không dùng monkey patch để tắt feature: chỉ đơn giản là core không import/gọi chúng (test khoá
danh sách import).

## 6. Vấn đề độ phân giải / popup BLOCKED

Agent 1 để lại 4 toạ độ ngoài 860x732; Agent 2 xử lý **không tạo toạ độ giả, không tap thử**:

| Toạ độ | Trạng thái | Cần gì để mở khoá |
|---|---|---|
| `BATTLE_CARD_CONTINUE_POINT` (832, 784) | **BLOCKED**: `home_core._return_home` phát hiện popup card → log BLOCKED + `END_CONDITION` (không tiếp tục vòng) | 1 ảnh 860x732 màn hình “battle card” sau trận (có nút Continue) để đo toạ độ/template |
| `PIGGY_BANK_CONTINUE_POINT` (800, 813) | **BLOCKED**: `main.run_pre_home_village_checks` chỉ log, không tap | 1 ảnh 860x732 popup Piggy Bank |
| `RETURN_BONUS_CLAIM_POINT` (1304, 701) | **xoá khỏi code** cùng `_handle_return_bonus` (không thể dùng) | 1 ảnh 860x732 popup “Return bonus / claim daily” nếu cần khôi phục |
| `RETURN_BONUS_CLOSE_POINT` (1346, 129) | như trên | như trên |

Không có nhánh legacy 1600x900 nào được core sử dụng: `home_core` chỉ dùng toạ độ native
(`fp.HOME_FIND_BATTLE_BUTTON`, `HOME_CONFIRM_ATTACK_BUTTON`, `BATTLE_NEXT_BUTTON`,
`SEARCH_UNABLE_REGION`, `DIALOG_OKAY_POINT`, `PICK_BATTLE_REWARD_*`, `BATTLE_RETURN_HOME_BUTTON`),
tất cả đã nằm trong 860x732 (test `test_resolution_contract` khoá). Các nhánh
`(w,h) != (860,732)` trong `vision.py` **không bị xoá** (chưa có caller/regression chứng minh) —
ghi lại cho Agent 3.

## 7. Regression tests

`tests/test_home_core.py` (16 test, chạy `home_core.run()` thật với màn hình kịch bản + ADB stub):

| Yêu cầu | Test |
|---|---|
| Home nhận diện / không nhận diện / đang ở BB | `test_home_not_recognised...`, `test_builder_base_is_not_the_home_village` |
| Không đủ điều kiện quân | `test_no_troop_cards_stops_safely_in_prepare` |
| Search thành công, skip đối thủ xấu | `test_bad_opponent_is_skipped_then_a_good_one_attacked` |
| Search timeout | `test_search_timeout_returns_recovery` |
| Game từ chối search | `test_unable_to_attack_closes_the_dialog_and_retries_the_cycle` |
| Attack Engine gọi đúng 1 lần/trận | `test_two_complete_cycles_then_hand_back_to_main` (2 trận → 2 lần) |
| Battle kết thúc bình thường | như trên (đọc loot/star, cộng stats) |
| Battle timeout | `test_battle_timeout_forces_return_home` |
| Return Home thành công / thất bại | `test_two_complete_cycles...` / `test_return_home_timeout_returns_recovery` |
| Popup bắt buộc chưa xử lý | `test_battle_card_popup_blocks_the_cycle` (END_CONDITION) |
| Stop ở từng trạng thái | `test_stop_in_every_state_ends_the_loop` (4 mốc pause) |
| Pause/Resume | `test_pause_holds_the_loop_until_resumed` (không đọc frame khi pause) |
| Strategy khác AllTroops | `test_other_strategy_is_reported_and_stops_without_tapping` |
| LootMax tách | `test_lootmax_is_reported_as_detached` |
| Feature phụ không tự chạy | `test_no_detached_feature_is_imported_by_the_core` |
| **Hai vòng liên tiếp hoàn chỉnh** | `test_two_complete_cycles_then_hand_back_to_main` (2 đợt ATTACK→BATTLE→RETURN_HOME, 2 `cycle_finished`, state order HOME→PREPARE→SEARCH→ATTACK→BATTLE→RETURN_HOME) |

Toàn suite: **266 test OK** (trước 251). Không làm yếu test lifecycle/config/attack engine.

## 8. Runtime

| Tầng | Kết quả |
|---|---|
| Unit (`unittest discover`) | 266 OK, exit 0 |
| Simulated full-cycle integration | `tests/test_home_core.py` — real `run()`, 2 vòng liên tiếp, ADB/screen stub, không tap thật |
| Real runtime read-only (`validate_runtime.bat`) | **exit 0**, `PASSED_WITH_WARNING` (teardown `0xC0000005` đã biết); 28/28 scenario GUI+BWorker ok; tier ADB read-only chạy thật trên MEmu `127.0.0.1:21523`, `wm size = 860x732` |
| Real game full cycle | **NOT_RUN** — chưa được ủy quyền thao tác tài khoản thật |

`validate.bat`: exit 0 `ALL CHECKS PASSED` (audit 0 vi phạm blocking mới, 266 test, smoke form).
Lưu ý: runtime validation chứng minh **lifecycle**, không chứng minh vòng Home Village thật.

## 9. Handoff cho Agent 3 (Builder Base)

- **Ai chuyển mode**: `main._ensure_mode_screen()` (đọc `BB_ONLY` sau khi merge profile config) +
  đoạn “settle” trong `main.main()` (thấy `bb_detection` → swipe xuống/trái → tap `bb_home`, hoặc
  giữ nguyên khi `BB_ONLY`). `home_core` **không** biết Builder Base: nếu thấy BB ở state HOME nó
  log `actual=builder_base` và trả `RECOVERY`.
- **Interface**: `home_core.run(adb, vision, cfg, stats, pause_if_needed) -> 'RECOVERY' |
  'END_CONDITION'`; không truyền `profile_manager/global_config/recovery/clan_games` nữa.
  Agent 3 có thể thêm `builder_base.run(...)` theo cùng mẫu (một hàm `run`, log `[BB_CORE] state=...`,
  timeout hữu hạn) và cho `main` chọn nhánh theo `BB_ONLY`.
- **State dùng chung**: chỉ `stats` (gold/elixir/dark/attacks/stars), `vision` (một instance/phiên),
  `cfg`, `pause_if_needed`, `control.BotControl`. Không có biến toàn cục mới.
- **Recovery tái dùng được**: `recovery.run(adb, vision, pause_if_needed)` (relaunch + quay về làng)
  là recovery duy nhất còn lại; core trả `RECOVERY` và `main` gọi nó. Popup watcher
  (`error_popup_watcher`) vẫn chạy trong `pause_if_needed`.
- **Dependency cũ cần bỏ khi làm BB**: `builder_base.on_builder_base` (dead, đã đánh dấu
  `DETACHED_ENTRY_POINTS`), `BB_CORNER_PANS`/`BB_STAGE_LINES` nếu đổi flow, các tham chiếu
  `farming.*` trong tools (đã retarget sang `home_core.run`), `builder_base._FreezeCheck` (core mới
  không dùng; nếu cần freeze detection thì đặt trong BB core).
- **Việc còn lại**: 4 popup BLOCKED (mục 6), migrate `DEPLOY_FOUR_SIDES`/`WAR_*`/`CAPITAL_*`/
  `RANKED_*` nếu muốn bật lại các tính năng đó, dọn nhánh `(w,h) != (860,732)` trong `vision.py`.

## 10. Remaining risks

- `_battle` đọc kết quả ngay khi `is_battle_end()` đúng; game đôi khi hiện bảng “battle card” sau
  đó → BLOCKED (dừng phiên). Chấp nhận được vì không thể tap mù.
- Không còn kiểm tra “freeze” (`builder_base._FreezeCheck`) trong trận: game treo sẽ đi hết
  `BATTLE_TIMEOUT` (240 s) rồi `tap_return_home` → nếu không về home thì `RECOVERY`.
- Không còn low-gold recovery/CG army restore/auto army slot: người dùng phải tự chuẩn bị quân;
  PREPARE chỉ kiểm tra “có card quân” rồi vào trận.
- `search` tối đa 15 lần Next rồi đánh bất kể filter (tránh vòng lặp vô hạn) — khác hành vi cũ
  (không giới hạn, có thể skip mãi).
- `DETACHED_ENTRY_POINTS` trong `tools/audit.py` là danh sách **có chủ ý** (không phải baseline):
  nếu Agent 3 xoá/khôi phục các hàm đó, phải cập nhật danh sách này.
- `PIXEL_CHECKS`/`SELF_HEAL_LABELS` vẫn chưa được kiểm toạ độ (như Agent 1 báo).

## 11. Exit codes

`audit` 0 · `unittest` 0 (266) · `bench` 0 · `ci_smoke` 0 · `validate.bat` 0 ·
`validate_runtime.bat` 0 (`PASSED_WITH_WARNING`) · `git diff --check` 0.
