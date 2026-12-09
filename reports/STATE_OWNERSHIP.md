# Báo cáo quyền sở hữu trạng thái và cấu hình (State & Config Ownership)

Phân vai: `OWNER` (module định nghĩa), `READER` (chỉ đọc), `CONFIRMED_WRITER` (gán/sửa/xoá trực tiếp), `SUSPECTED_WRITER` (sửa qua alias cục bộ hoặc `setattr` động), `SHARED_MUTABLE_STATE` (nhiều writer hoặc ghi ngoài `OWNER`).

## 1. Trạng thái dùng chung (SHARED_MUTABLE_STATE)

| Trạng thái | OWNER | CONFIRMED_WRITER | SUSPECTED_WRITER | READER | Phân loại |
|---|---|---|---|---|---|
| adb.DEBUG_VISION | adb | main | — | — | SHARED_MUTABLE_STATE |
| adb._CACHED_TARGET | adb | adb, main | — | — | SHARED_MUTABLE_STATE |
| attack.deploy_zone.ENABLED | attack.deploy_zone | crb.form_window | — | — | SHARED_MUTABLE_STATE |
| control.BotControl.hold_until | control | main, smart.service | — | recovery | SHARED_MUTABLE_STATE |
| control.BotControl.paused | control | main, ui.bot_worker | — | crb.form_window, smart.service | SHARED_MUTABLE_STATE |
| control.BotControl.running | control | main, ui.bot_worker | — | adb, donate, recovery, scheduler | SHARED_MUTABLE_STATE |
| control.BotControl.stop_requested | control | ui.bot_worker | — | adb | SHARED_MUTABLE_STATE |
| control.BotControl.worker | control | crb.form_window | — | smart.events, smart.service | SHARED_MUTABLE_STATE |
| main.active_config | main | crb.form_window, main | — | smart | SHARED_MUTABLE_STATE |
| main.active_profiles | main | main, test_switch_cases | — | clangames, crb.form_window, farming | SHARED_MUTABLE_STATE |
| main.last_profile_switch | main | main, test_switch_cases | — | farming | SHARED_MUTABLE_STATE |
| main.loot_full_confirmed_profiles | main | farming, main | — | — | SHARED_MUTABLE_STATE |
| main.profile_loot_status | main | ui.bot_worker | — | — | SHARED_MUTABLE_STATE |

## 2. Trọng tâm kiểm tra (GUI / Worker / BotControl / ADB / Config)

| Trạng thái | OWNER | Writers | Readers | Trạng thái |
|---|---|---|---|---|
| adb.ADB_PORT | adb | adb | — | OWNED_STATE |
| adb.DEBUG_VISION | adb | main | — | SHARED_MUTABLE_STATE |
| adb.DISPLAY_MODES | adb | — | main | OWNED_STATE |
| adb.EMULATOR_HOST | adb | adb | — | OWNED_STATE |
| adb.EMULATOR_NAME | adb | adb | — | OWNED_STATE |
| adb.EXPECTED_DPI | adb | — | main | OWNED_STATE |
| adb.EXPECTED_SIZE | adb | — | crb.form_window, main | OWNED_STATE |
| adb._CACHED_ADB_PATH | adb | adb | — | OWNED_STATE |
| adb._CACHED_TARGET | adb | adb, main | — | SHARED_MUTABLE_STATE |
| attack.deploy_zone.ENABLED | attack.deploy_zone | crb.form_window | — | SHARED_MUTABLE_STATE |
| attack.deploy_zone._last_cls | attack.deploy_zone | attack.deploy_zone | — | OWNED_STATE |
| attack.deploy_zone._last_error | attack.deploy_zone | attack.deploy_zone | attack.csv_script | OWNED_STATE |
| attack.deploy_zone._last_mask | attack.deploy_zone | attack.deploy_zone | — | OWNED_STATE |
| attack.deploy_zone._session | attack.deploy_zone | attack.deploy_zone | — | OWNED_STATE |
| attack.deploy_zone._session_path | attack.deploy_zone | attack.deploy_zone | — | OWNED_STATE |
| control.BotControl.enter_pressed | control | control | — | OWNED_STATE |
| control.BotControl.hold_until | control | main, smart.service | recovery | SHARED_MUTABLE_STATE |
| control.BotControl.paused | control | main, ui.bot_worker | crb.form_window, smart.service | SHARED_MUTABLE_STATE |
| control.BotControl.running | control | main, ui.bot_worker | adb, donate, recovery, scheduler | SHARED_MUTABLE_STATE |
| control.BotControl.stop_requested | control | ui.bot_worker | adb | SHARED_MUTABLE_STATE |
| control.BotControl.worker | control | crb.form_window | smart.events, smart.service | SHARED_MUTABLE_STATE |
| main.GLOBAL_VISION | main | main | crb.form_window, ui.bot_worker | OWNED_STATE |
| main.active_config | main | crb.form_window, main | smart | SHARED_MUTABLE_STATE |
| main.loot_full_confirmed_profiles | main | farming, main | — | SHARED_MUTABLE_STATE |
| main.profile_loot_status | main | ui.bot_worker | — | SHARED_MUTABLE_STATE |

## 3. Quyền sở hữu cấu hình & file JSON

- Tổng lượt đọc config key: **147** (21 key có nhiều module đọc — **bình thường, không phải vi phạm**).
- Config key có nhiều module ghi: **4**.
- File JSON/config có nhiều đường ghi: **5**.

### 3.1 Config key bị ghi từ nhiều module

| Config key | Module ghi |
|---|---|
| CSV_ATTACK_SCRIPT | attack.scripted, war |
| EMULATOR_SELECTION | crb.form_window, crb.store |
| SELECTED_ATTACK_STRATEGY | ranked, war |
| START_PROFILE | main, profiles.profile_manager |

### 3.2 File JSON/config có nhiều module ghi

| File | Module ghi | Module có tham chiếu |
|---|---|---|
| bot.config | crb.store, startup, updates.client | crb.store, startup, updates.client |
| config.json | crb.store, profiles.config_manager, smart.farm | crb.store, profiles.config_manager, smart.farm |
| info.json | updates.client, updates.engine | updates.client, updates.engine |
| last_result.json | updates.client, updates.engine | updates.client, updates.engine |
| pending.json | updates.client, updates.engine | updates.client, updates.engine |
