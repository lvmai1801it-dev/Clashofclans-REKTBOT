# Báo cáo quyền sở hữu trạng thái và cấu hình (State & Config Ownership)

Phân vai: `OWNER` (module định nghĩa), `READER` (chỉ đọc), `CONFIRMED_WRITER` (gán/sửa/xoá trực tiếp), `SUSPECTED_WRITER` (sửa qua alias cục bộ hoặc `setattr` động), `SHARED_MUTABLE_STATE` (nhiều writer hoặc ghi ngoài `OWNER`).

## 1. Trạng thái dùng chung (SHARED_MUTABLE_STATE)

| Trạng thái | OWNER | CONFIRMED_WRITER | SUSPECTED_WRITER | READER | Phân loại |
|---|---|---|---|---|---|
| attack.deploy_zone.ENABLED | attack.deploy_zone | crb.form_window | — | — | SHARED_MUTABLE_STATE |
| core.control.BotControl.paused | core.control | core.control, ui.bot_worker | — | crb.form_window, main, smart.service | SHARED_MUTABLE_STATE |
| emulator.adb.DEBUG_VISION | emulator.adb | main | — | — | SHARED_MUTABLE_STATE |
| main.active_config | main | crb.form_window, main | — | smart | SHARED_MUTABLE_STATE |
| main.active_profiles | main | main, test_switch_cases | — | clangames, crb.form_window | SHARED_MUTABLE_STATE |
| main.last_profile_switch | main | main, test_switch_cases | — | — | SHARED_MUTABLE_STATE |
| main.profile_loot_status | main | ui.bot_worker | — | — | SHARED_MUTABLE_STATE |

## 2. Trọng tâm kiểm tra (GUI / Worker / BotControl / ADB / Config)

| Trạng thái | OWNER | Writers | Readers | Trạng thái |
|---|---|---|---|---|
| attack.deploy_zone.ENABLED | attack.deploy_zone | crb.form_window | — | SHARED_MUTABLE_STATE |
| attack.deploy_zone._last_cls | attack.deploy_zone | attack.deploy_zone | — | OWNED_STATE |
| attack.deploy_zone._last_error | attack.deploy_zone | attack.deploy_zone | attack.csv_script | OWNED_STATE |
| attack.deploy_zone._last_mask | attack.deploy_zone | attack.deploy_zone | — | OWNED_STATE |
| attack.deploy_zone._last_stats | attack.deploy_zone | attack.deploy_zone | — | OWNED_STATE |
| attack.deploy_zone._session | attack.deploy_zone | attack.deploy_zone | — | OWNED_STATE |
| attack.deploy_zone._session_path | attack.deploy_zone | attack.deploy_zone | — | OWNED_STATE |
| main.GLOBAL_VISION | main | main | crb.form_window | OWNED_STATE |
| main.active_config | main | crb.form_window, main | smart | SHARED_MUTABLE_STATE |
| main.profile_loot_status | main | ui.bot_worker | — | SHARED_MUTABLE_STATE |

## 3. Quyền sở hữu cấu hình & file JSON

- Tổng lượt đọc config key: **136** (17 key có nhiều module đọc — **bình thường, không phải vi phạm**).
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
| bot.config | crb.store, emulator.startup, updates.client | crb.store, emulator.startup, updates.client |
| config.json | crb.store, profiles.config_manager, smart.farm | crb.store, profiles.config_manager, smart.farm |
| info.json | updates.client, updates.engine | updates.client, updates.engine |
| last_result.json | updates.client, updates.engine | updates.client, updates.engine |
| pending.json | updates.client, updates.engine | updates.client, updates.engine |
