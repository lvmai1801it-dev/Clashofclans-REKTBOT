# MYBOT vs REKTBOT — SOURCE STRUCTURE REVIEW

Nghiên cứu cấu trúc, **không sửa source**. Base: `dcd3efa` (branch `lvmai/custom-ui-fixes`).
MyBot: `github.com/MyBotRun/MyBot@develop` (đọc qua GitHub tree API, `COCBot/`).

Kèm theo: `reports/REKTBOT_SOURCE_MIGRATION_PLAN.md` (kế hoạch di chuyển theo bước).

---

## 1. Cây MyBot thực tế (đo được)

`COCBot/`: **344 file** `.au3`/`.txt`, **5.2 MB** source.

```
MyBot/
├─ MyBot.run.au3                 (58 KB, entry point + include list)
├─ MyBot.run.MiniGui.au3 / .exe
├─ MyBot.run.Watchdog.au3        (process watchdog)
├─ MyBot.run.Wmi.au3             (WMI helper)
├─ COCBot/
│  ├─ MBR Global Variables.au3   (175 KB global vars)
│  ├─ MBR GUI Control.au3 / MBR GUI Design.au3 / MBR References.au3
│  ├─ GUI/                       63 file  1.30 MB   (Design + Control, mỗi tab một file)
│  └─ functions/                 273 file 3.56 MB
│     ├─ Android/                 15 file  401 KB   (Android.au3 228 KB, MEmu, Nox, BlueStacks5, Embed, ZoomOut, Close/OpenCoC, getBSPos)
│     ├─ Village/                 53 file  766 KB   (Collect, UpgradeBuilding, UpgradeWall, DonateCC, ClanCapital,
│     │   │                                          HelperHut, Laboratory, PetHouse, Blacksmith, SwitchAccount,
│     │   │                                          VillageReport, ProfileReport, chkShieldStatus, StarBonus, TreasuryCollect…)
│     │   ├─ BuilderBase/         10 file  162 KB   (LocateBuilderHall, StarLaboratory, BOBBuildingUpgrades, Collect, CleanBBYard…)
│     │   ├─ Clan Games/           1 file  126 KB
│     │   └─ Personal Challenges/  1 file  8.8 KB
│     ├─ Other/                   60 file  560 KB   (Click, SetLog, _Sleep, MakeScreenshot, TogglePause, RestartBot,
│     │                                              ApiClient, _Memory, Json, TcpTable, FindPos, ClickOkay…)
│     ├─ Config/                   8 file  365 KB   (applyConfig 145 KB, readConfig 99 KB, saveConfig 69 KB,
│     │                                              ScreenCoordinates, ImageDirectories, DelayTimes, profileFunctions)
│     ├─ CreateArmy/              10 file  139 KB   (TrainSystem 62 KB, QuickTrain, DoubleTrain, TrainSiege, checkArmyCamp,
│     │   │                                          getArmyTroops/ Spells/ Heroes/ SiegeMachines/ CCTroops/ CCSpells/)
│     ├─ Search/                  11 file  124 KB   (VillageSearch, WeakBase, CompareResources, GetResources,
│     │                                              CheckZoomOut, FindTownHall, WaitForClouds, multiSearch)
│     ├─ Attack/                   9 file  112 KB   (GetAttackBar, PrepareAttack, ReturnHome, AttackReport, AttackStats,
│     │   │                                          BuildingSide, GoldElixirChangeEBO/ThSnipes, unbreakable)
│     │   ├─ Attack Algorithms/    3 file  102 KB   (algorithm_AllTroops 27 KB, SmartFarm 39 KB, AttackFromCSV 40 KB)
│     │   ├─ AttackCSV/           15 file  121 KB   (ParseAttackCSV 43 KB, MakeDropPoints, MakeDropLine, IsInsideDiamondRedArea…)
│     │   ├─ RedArea/             13 file   91 KB   (GetLocation 23 KB, _GetRedArea 22 KB, PointInPoly 17 KB, DropTroop,
│     │   │                                          DropOnPixel, GetPixelDropTroop, GetVectorPixelOnEachSide…)
│     │   ├─ Attack/ Troops/      12 file   59 KB   (LaunchTroop, DropOrderTroops, dropHeroes, dropCC, ReadTroopQuantity…)
│     │   ├─ Attack/ BuilderBase/  3 file   38 KB   (AttackBB, GetAttackBarBB, PrepareAttackBB)
│     │   └─ Attack/ SmartZap/     3 file   39 KB   (smartZap, drillSearch, easyPreySearch)
│     ├─ Image Search/             7 file   94 KB   (imglocAuxiliary 35 KB, imglocTHSearch, checkDeadBase, QuickMIS, CheckTombs)
│     ├─ Main Screen/              9 file   86 KB   (checkMainScreen, waitMainScreen, isOnBuilderBase, isProblemAffect,
│     │                                              isGemOpen, checkObstacles, GetDPI_Ratio…)
│     ├─ Pixels/                   8 file   58 KB   (_CaptureRegion, _PixelSearch, _MultiPixelSearch, _ColorCheck,
│     │                                              _GetPixelColor, isInsideDiamond, GetListPixel)
│     ├─ Read Text/                4 file   43 KB   (getOcr, getBuilderCount, BuildingInfo, getShieldInfo)
│     └─ GUI/                      3 file  5.7 KB
├─ CSV/            attack scripts (.csv)
├─ Strategies/     attack strategies (.csv)
├─ imgxml/         template XML (imgloc)
├─ images/         templates
├─ Languages/      localization .ini
└─ lib/            third-party
```

## 2. Trách nhiệm từng nhóm MyBot

| Nhóm | Trách nhiệm | Điều đáng học / không nên copy |
|---|---|---|
| **Android** | Vòng đời emulator: tìm/khởi động/đóng, ADB, screencap, zoom-out, xử lý treo/reboot, mỗi hãng emulator một file | Tách hẳn "điều khiển thiết bị" khỏi "nghiệp vụ game" — REKTBOT đã có (`adb.py`) |
| **Attack** | Chuẩn bị trận (chuẩn hoá zoom, đọc thanh quân), chọn side, thả quân, về nhà, báo cáo trận, thống kê | Đọc `GetAttackBar` tách khỏi `LaunchTroop` là hợp lý |
| **Attack/BuilderBase** | Biến thể attack cho Builder Base | — |
| **Attack/RedArea** | Vùng đỏ + hình học thả quân (polygon, pixel gần nhất, vector ra ngoài) | REKTBOT thay bằng ONNX (`deploy_zone.py`) — hiện đại hơn, giữ |
| **Attack/Troops** | Thứ tự thả, drop hero/CC, delay | — |
| **Attack/SmartZap** | Chiến thuật zap riêng | Không cần |
| **CreateArmy** | Train/quicksave army, đọc capacity troop/spell/hero/siege/CC | REKTBOT **chưa có** (MISSING) |
| **Config** | read/save/apply `.ini`, ScreenCoordinates, ImageDirectories, profile | `applyConfig` 145 KB = một file khổng lồ → không copy |
| **Image Search** | Tìm template (imgloc/QuickMIS), dead-base detection, TH search | REKTBOT dùng `vision.match_template` + templates 860 |
| **Main Screen** | "Đang ở màn hình nào": home, Builder Base, gem window, problem, DPI ratio | Nên là **một** chỗ nhận diện màn hình |
| **Pixels** | Đọc pixel, color check, capture region | REKTBOT: `pixel_checks.py` + `vision` |
| **Read Text** | OCR (glyph AutoIt), builder count, building info | REKTBOT: `autoit_ocr.py`, `digit_ocr.py`, `ocr_regions.py` |
| **Search** | Tìm đối thủ, so loot, Next, cloud/timeout, zoom check, tìm TH | REKTBOT: `home_core._search` + `vision.stable_loot_read` |
| **Village** | Mọi chore làng chính: collect, upgrade, wall, donate, capital, hero/lab/pet, switch account, report | 53 file rời rạc theo từng hành động → REKTBOT gộp theo feature, tốt hơn |
| **Village/BuilderBase** | Chore làng phụ (Builder Hall, Star Lab, BB upgrades, collect) | REKTBOT: `builder_base.py` (434 dòng) |
| **GUI** | Tách Design (layout) / Control (handler) theo từng tab, mỗi tab 1 file | PySide6 + `crb/schema.py` (catalog dữ liệu) thay thế tốt hơn nhiều file |
| **Other** | Tiện ích chung: click, log, sleep, screenshot, pause, restart, HTTP API, JSON, memory | Chỉ nên giữ những cái thực dùng |

**Không copy từ MyBot**: (1) `MBR Global Variables.au3` (175 KB biến toàn cục) — REKTBOT đã có
`STATE_OWNERSHIP` + 10 state dùng chung được review; (2) cơ chế `#include` + biến global thay cho
interface; (3) một file cho mỗi hàm (273 file/3.56 MB, phần lớn < 5 KB); (4) tách GUI
Design/Control song song; (5) file cấu hình 145 KB.

## 3. Cây REKTBOT thực tế

`source/`: **98 module**, **28,943 LOC**, **1,305 hàm**. Layout phẳng: 39 module ở `source/` gốc +
7 package (`attack/`, `crb/`, `profiles/`, `smart/`, `ui/`, `updates/`, `utils/`).

```
source/
├─ main.py 1240            entry point (startup, handoff, watchdog, gọi home_core)
├─ home_core.py 246        vòng Home Village native (Agent 2)
├─ adb.py 806  vision.py 1840  actions.py 291  startup.py 511  control.py 110  stats.py 76
├─ fixed_points.py 714  defaults.py 80  debug_dump.py 97  recovery.py 46  scheduler.py 133
├─ builder_base.py 434  battle_end.py 149  clangames.py 1120  upgrades.py 831  walls.py 517
├─ collect.py 191  donate.py 372  helperhut.py 144  obstacles.py 110  rewards.py 71  supertroop.py 145
├─ capital.py 288  ranked.py 190  war.py 136  new_ui_intro.py 32  test_switch_cases.py 46  gen_tree.py 48
├─ zoomnorm.py 259  ui2_zoom.py 449  error_popup_watcher.py 216
├─ autoit_ocr.py 453  digit_ocr.py 78  ocr_regions.py 597  pixel_checks.py 73  storage_checks.py 130  cg_tree_gen.py 104
├─ attack/   12 module  3115 LOC  (alltroops 477, attacklogic 634, csv_script 636, lootmax 654,
│            deploy_zone 313, redline 230, air_dragon 118, geometry 13, scripted 28, dragon/edragon 5, __init__ 2)
├─ crb/      19 module  7431 LOC  (form_window 1947, template_tool 823, translations_* 1494, widgets 618,
│            settings_catalog 608, schema 227, store 174, …)
├─ smart/    16 module  2030 LOC
├─ updates/   3 module  1458 LOC  (engine 1067)
├─ profiles/  4 module  1174 LOC  (profile_manager 696, shared_prefs 322, config_manager 155)
├─ ui/        2 module   235 LOC  (bot_worker 234)
└─ utils/     3 module   127 LOC  (runtime_paths 92, update_checker 10, __init__ 25)
```

Trạng thái (đo bằng **đồ thị import + BFS từ entry point** `main`, `ui.bot_worker`, `crb.app`,
`startup`): **78 ACTIVE**, **12 DETACHED**, **8 DORMANT**.

- `DETACHED` = còn source, không còn ai gọi sau Agent 2: `capital`, `ranked`, `war`, `donate`,
  `helperhut`, `obstacles`, `rewards`, `supertroop`, `attack.dragon`, `attack.edragon`,
  `attack.air_dragon`, `attack.scripted`.
- `DORMANT` = không importee nào *và* không thuộc feature đang chờ phục hồi: `crb.updates_ui`,
  `smart.farm`, `smart.goals`, `utils.update_checker`, `gen_tree`, `test_switch_cases`,
  `profiles/__init__`, `ui/__init__`.

### 3.1 Inventory đầy đủ (98 module)

LOC/Fns = dòng và số hàm (kể cả method); Tier = `tools/audit.py` LAYERS; "Imported by" = số module
import trực tiếp; Status theo mục trên.

#### `source/` (39 module, 13,373 LOC)

| Module | LOC | Fns | Tier | Imported by | Status |
|---|---:|---:|---:|---:|---|
| `actions` | 291 | 18 | 2 | 8 | ACTIVE |
| `adb` | 806 | 51 | 2 | 35 | ACTIVE |
| `autoit_ocr` | 453 | 14 | 1 | 1 | ACTIVE |
| `battle_end` | 149 | 7 | 3 | 1 | ACTIVE |
| `builder_base` | 434 | 24 | 3 | 2 | ACTIVE |
| `capital` | 288 | 15 | 3 | 0 | DETACHED |
| `cg_tree_gen` | 104 | 0 | 1 | 1 | ACTIVE |
| `clangames` | 1120 | 43 | 3 | 2 | ACTIVE |
| `collect` | 191 | 9 | 3 | 1 | ACTIVE |
| `control` | 110 | 12 | 1 | 13 | ACTIVE |
| `debug_dump` | 97 | 5 | 1 | 3 | ACTIVE |
| `defaults` | 80 | 0 | 1 | 6 | ACTIVE |
| `digit_ocr` | 78 | 3 | 1 | 2 | ACTIVE |
| `donate` | 372 | 17 | 3 | 0 | DETACHED |
| `error_popup_watcher` | 216 | 12 | 2 | 1 | ACTIVE |
| `fixed_points` | 714 | 3 | 1 | 39 | ACTIVE |
| `gen_tree` | 48 | 0 | 3 | 0 | DORMANT |
| `helperhut` | 144 | 9 | 3 | 0 | DETACHED |
| `home_core` | 246 | 11 | 3 | 1 | ACTIVE |
| `main` | 1240 | 25 | 4 | 7 | ACTIVE |
| `new_ui_intro` | 32 | 2 | 3 | 1 | ACTIVE |
| `obstacles` | 110 | 6 | 3 | 0 | DETACHED |
| `ocr_regions` | 597 | 16 | 1 | 2 | ACTIVE |
| `pixel_checks` | 73 | 3 | 1 | 2 | ACTIVE |
| `ranked` | 190 | 6 | 3 | 0 | DETACHED |
| `recovery` | 46 | 1 | 3 | 1 | ACTIVE |
| `rewards` | 71 | 4 | 3 | 0 | DETACHED |
| `scheduler` | 133 | 9 | 2 | 3 | ACTIVE |
| `startup` | 511 | 32 | 3 | 6 | ACTIVE |
| `stats` | 76 | 8 | 1 | 3 | ACTIVE |
| `storage_checks` | 130 | 9 | 1 | 2 | ACTIVE |
| `supertroop` | 145 | 9 | 3 | 0 | DETACHED |
| `test_switch_cases` | 46 | 1 | 4 | 0 | DORMANT |
| `ui2_zoom` | 449 | 19 | 2 | 9 | ACTIVE |
| `upgrades` | 831 | 37 | 3 | 6 | ACTIVE |
| `vision` | 1840 | 76 | 2 | 4 | ACTIVE |
| `walls` | 517 | 22 | 3 | 1 | ACTIVE |
| `war` | 136 | 5 | 3 | 0 | DETACHED |
| `zoomnorm` | 259 | 12 | 2 | 3 | ACTIVE |

#### `source/attack/` (12 module, 3,115 LOC)

| Module | LOC | Fns | Tier | Imported by | Status |
|---|---:|---:|---:|---:|---|
| `attack` | 2 | 0 | 3 | 10 | ACTIVE |
| `attack.air_dragon` | 118 | 2 | 3 | 2 | DETACHED |
| `attack.alltroops` | 477 | 25 | 3 | 1 | ACTIVE |
| `attack.attacklogic` | 634 | 32 | 3 | 5 | ACTIVE |
| `attack.csv_script` | 636 | 31 | 3 | 2 | ACTIVE |
| `attack.deploy_zone` | 313 | 16 | 3 | 4 | ACTIVE |
| `attack.dragon` | 5 | 1 | 3 | 0 | DETACHED |
| `attack.edragon` | 5 | 1 | 3 | 0 | DETACHED |
| `attack.geometry` | 13 | 0 | 3 | 7 | ACTIVE |
| `attack.lootmax` | 654 | 27 | 3 | 2 | ACTIVE |
| `attack.redline` | 230 | 11 | 3 | 4 | ACTIVE |
| `attack.scripted` | 28 | 3 | 3 | 0 | DETACHED |

#### `source/crb/` (19 module, 7,431 LOC)

| Module | LOC | Fns | Tier | Imported by | Status |
|---|---:|---:|---:|---:|---|
| `crb` | 1 | 0 | 4 | 5 | ACTIVE |
| `crb.app` | 102 | 6 | 4 | 0 | ACTIVE |
| `crb.devices` | 113 | 8 | 4 | 3 | ACTIVE |
| `crb.form_window` | 1947 | 104 | 4 | 1 | ACTIVE |
| `crb.i18n` | 42 | 4 | 4 | 7 | ACTIVE |
| `crb.icons` | 128 | 6 | 4 | 2 | ACTIVE |
| `crb.log_sink` | 40 | 4 | 4 | 1 | ACTIVE |
| `crb.schema` | 227 | 4 | 4 | 3 | ACTIVE |
| `crb.settings_catalog` | 608 | 1 | 4 | 1 | ACTIVE |
| `crb.store` | 174 | 14 | 4 | 1 | ACTIVE |
| `crb.template_tool` | 823 | 36 | 4 | 1 | ACTIVE |
| `crb.theme` | 90 | 5 | 4 | 3 | ACTIVE |
| `crb.translations_vi` | 464 | 0 | 4 | 1 | ACTIVE |
| `crb.translations_vi_smart` | 744 | 0 | 4 | 1 | ACTIVE |
| `crb.translations_vi_window` | 286 | 0 | 4 | 1 | ACTIVE |
| `crb.updates_ui` | 526 | 32 | 4 | 0 | DORMANT |
| `crb.upgrade_crop` | 212 | 16 | 4 | 1 | ACTIVE |
| `crb.upgrade_debug` | 286 | 11 | 4 | 1 | ACTIVE |
| `crb.widgets` | 618 | 54 | 4 | 2 | ACTIVE |

#### `source/smart/` · `source/profiles/` · `source/updates/` · `source/ui/` · `source/utils/`

| Module | LOC | Fns | Tier | Imported by | Status |
|---|---:|---:|---:|---:|---|
| `smart` | 134 | 11 | 3 | 12 | ACTIVE |
| `smart.basereader` | 55 | 2 | 3 | 1 | ACTIVE |
| `smart.canary` | 147 | 8 | 3 | 1 | ACTIVE |
| `smart.economy` | 235 | 14 | 3 | 1 | ACTIVE |
| `smart.events` | 122 | 7 | 3 | 2 | ACTIVE |
| `smart.farm` | 91 | 5 | 3 | 0 | DORMANT |
| `smart.goals` | 158 | 8 | 3 | 0 | DORMANT |
| `smart.learn` | 91 | 7 | 3 | 2 | ACTIVE |
| `smart.ledger` | 242 | 14 | 3 | 3 | ACTIVE |
| `smart.lost` | 97 | 4 | 3 | 1 | ACTIVE |
| `smart.planner` | 91 | 8 | 3 | 2 | ACTIVE |
| `smart.remote` | 173 | 12 | 3 | 2 | ACTIVE |
| `smart.selfheal` | 108 | 6 | 3 | 3 | ACTIVE |
| `smart.service` | 97 | 7 | 3 | 3 | ACTIVE |
| `smart.spend` | 62 | 3 | 3 | 1 | ACTIVE |
| `smart.webdash` | 127 | 8 | 3 | 1 | ACTIVE |
| `profiles` | 1 | 0 | 3 | 0 | DORMANT |
| `profiles.config_manager` | 155 | 10 | 3 | 4 | ACTIVE |
| `profiles.profile_manager` | 696 | 29 | 3 | 1 | ACTIVE |
| `profiles.shared_prefs` | 322 | 25 | 3 | 3 | ACTIVE |
| `updates` | 7 | 0 | 3 | 2 | ACTIVE |
| `updates.client` | 384 | 24 | 3 | 2 | ACTIVE |
| `updates.engine` | 1067 | 58 | 3 | 1 | ACTIVE |
| `ui` | 1 | 0 | 4 | 0 | DORMANT |
| `ui.bot_worker` | 234 | 15 | 4 | 1 | ACTIVE |
| `utils` | 25 | 2 | 0 | 7 | ACTIVE |
| `utils.runtime_paths` | 92 | 9 | 0 | 26 | ACTIVE |
| `utils.update_checker` | 10 | 0 | 0 | 0 | DORMANT |

### 3.2 Module có nhiều trách nhiệm không liên quan

| Module | Vấn đề | Đề xuất |
|---|---|---|
| `vision.py` (1840 dòng, 76 hàm) | 5 nhóm trách nhiệm: tải template, match template, đọc loot/OCR qua `ocr_regions`, đọc trạng thái màn hình (home/battle/BB), đọc thanh quân | **SPLIT** → `vision/templates.py`, `vision/match.py`, `vision/state.py`, `vision/bar.py` |
| `adb.py` (806) | transport + screencap + tap/swipe + app control + display mode + `DEBUG_VISION` | giữ 1 module; nếu tách: `emulator/device.py` (lifecycle) vs `emulator/input.py` |
| `crb/form_window.py` (1947, 104 hàm) | toàn bộ GUI trong 1 file (mỗi tab 60–140 dòng) | **SPLIT** theo tab nếu chạm vào (hiện đã sát ngưỡng `large-file` của audit) |
| `main.py` (1240, 25 hàm) | startup + handoff + watchdog + vòng chạy | giữ; phần startup/handoff có thể thành `core/bootstrap.py` |
| `clangames.py` (1120) | tab detection + army edit + challenge logic + tree gen | **SPLIT** khi khôi phục tính năng |
| `upgrades.py` (831) | 4 tab (builder/lab/pet/equipment) chung một file | **SPLIT** theo tab khi khôi phục |
| `fixed_points.py` (714) | toạ độ native + 24 toạ độ legacy + OCR regions + pixel checks dict | **SPLIT** toạ độ legacy/OCR sang file riêng khi migrate xong |
| `attack/attacklogic.py` (634) | thả quân + đọc thanh quân + sweep/redeploy + spell dump | **SPLIT** `attack/deploy.py` + `attack/bar.py` |
| `profiles/profile_manager.py` (696) | tìm/so khớp profile + calibrate + switch | giữ |
| `crb/template_tool.py` (823) | công cụ dev crop template | giữ (công cụ, không thuộc runtime) |

## 4. Module mapping: MyBot → REKTBOT → đích đề xuất

Phân loại: KEEP (giữ nguyên vị trí), MOVE (đổi package), SPLIT (tách file), MERGE (gộp), DELETE_CANDIDATE (chỉ đề xuất, **không xoá** trong phase này), DETACHED (giữ source, không nối vào core), MISSING (chưa có).

| MyBot | REKTBOT equivalent | Đích đề xuất | Loại |
|---|---|---|---|
| `functions/Android/Android.au3`, `AndroidMEmu/Nox/BlueStacks5`, `Close_OpenCoC`, `checkAndroidPageError`, `checkAndroidTimeLag` | `adb.py`, `startup.py` | `emulator/device.py` (`adb`), `emulator/config.py` (`startup`) | MOVE + SPLIT |
| `functions/Android/ZoomOut.au3` + `getBSPos` | `ui2_zoom.py`, `zoomnorm.py` | `emulator/zoom.py` (2 file giữ nguyên tên trong package) | MOVE |
| `functions/Main Screen/*` | `vision.is_home_village`, `vision.is_on_builder_base`, `main` settle/handoff, `actions` popups | `vision/state.py` + `core/bootstrap.py` | SPLIT + MOVE |
| `functions/Search/*` | `home_core._search`, `vision.stable_loot_read`, `smart/basereader.py` | `home/search.py` | MOVE |
| `functions/Attack/PrepareAttack` | `home_core` (PREPARE/ATTACK), `ui2_zoom.zoom_out` | `home/core.py` | KEEP (đã đúng) |
| `functions/Attack/GetAttackBar`, `Attack/Troops/ReadTroopQuantity` | `attack/attacklogic.read_battle_snapshot`, `vision.detect_tabs` | `attack/bar.py` | SPLIT |
| `functions/Attack/Troops/LaunchTroop`, `dropHeroes`, `dropCC` | `attack/attacklogic.deploy_troop/deploy_heroes` | `attack/deploy.py` | SPLIT |
| `functions/Attack/ReturnHome` | `actions.tap_return_home`, `home_core._return_home` | `home/core.py` | KEEP |
| `functions/Attack/AttackReport`, `AttackStats` | `battle_end.py`, `stats.py` | `home/result.py`, `core/stats.py` | MOVE |
| `functions/Attack/Attack Algorithms/algorithm_AllTroops` | `attack/alltroops.py` | `attack/alltroops.py` | KEEP |
| `Attack Algorithms/AttackFromCSV` + `AttackCSV/*` | `attack/csv_script.py` | `attack/csv_script.py` | KEEP |
| `Attack Algorithms/SmartFarm` | `attack/lootmax.py` | `attack/lootmax.py` | KEEP |
| `Attack/RedArea/*` | `attack/deploy_zone.py` (ONNX), `attack/redline.py`, `attack/geometry.py` | `attack/deploy_zone.py`, `attack/redline.py`; `geometry.py` **MERGE** vào `deploy_zone` hoặc DELETE_CANDIDATE (13 dòng, toạ độ 1600 legacy) |
| `Attack/BuilderBase/*` | `builder_base.py` | `builder_base/attack.py` | MOVE + SPLIT |
| `Attack/Troops/DropOrderTroops` | `attack/alltroops.py` (wave order) | `attack/alltroops.py` | KEEP |
| `Attack/SmartZap/*` | — | — | MISSING (không cần) |
| `functions/CreateArmy/*` | `vision.read_capacity/read_troop_count`, `upgrades` (không có train) | `army/` (khi làm tính năng train) | MISSING |
| `functions/Config/readConfig|saveConfig|applyConfig` | `profiles/config_manager.py`, `crb/store.py`, `crb/settings_catalog.py`, `defaults.py` | `config/config_manager.py`; GUI store giữ `crb/store.py` | MOVE |
| `Config/ScreenCoordinates` | `fixed_points.py` | `core/coords.py` (native) + `core/coords_legacy.py` (24 hằng legacy + OCR legacy) | SPLIT + MOVE |
| `Config/ImageDirectories` | `utils.runtime_paths.py`, `vision.template_dir` | `utils/runtime_paths.py` | KEEP |
| `Config/DelayTimes`, `profileFunctions` | `defaults.py`, `profiles/profile_manager.py`, `profiles/shared_prefs.py` | `config/defaults.py`, `config/profiles.py` | MOVE |
| `Image Search/*` (imgloc, QuickMIS) | `vision.match_template*`, `crb/template_tool.py` | `vision/match.py` | SPLIT + MOVE |
| `Image Search/checkDeadBase`, `imglocCheckWall` | `smart/learn.py`, `smart/basereader.py`, `vision.detect_wall_level` | `smart/` | KEEP |
| `Pixels/*` | `pixel_checks.py`, `vision.capture_region`, `vision._marker_lit` | `vision/pixels.py` | MERGE |
| `Read Text/getOcr`, `getBuilderCount` | `autoit_ocr.py`, `digit_ocr.py`, `ocr_regions.py` | `vision/ocr.py`, `vision/regions.py` | MOVE |
| `Village/Collect`, `CollectAchievements`, `TreasuryCollect`, `StarBonus` | `collect.py`, `rewards.py` | `village/collect.py`, `village/rewards.py` | MOVE + DETACHED |
| `Village/UpgradeBuilding`, `Auto Upgrade`, `Locate*` | `upgrades.py` | `village/upgrades.py` | MOVE (ACTIVE) / SPLIT khi bật lại |
| `Village/UpgradeWall` | `walls.py` | `village/walls.py` | MOVE (DETACHED) |
| `Village/DonateCC`, `RequestCC`, `DonateCCWBL` | `donate.py` | `village/donate.py` | MOVE + DETACHED |
| `Village/ClanCapital`, `Clan Games/*` | `capital.py`, `clangames.py` | `village/capital.py`, `village/clangames.py` | MOVE + DETACHED |
| `Village/HelperHut`, `Laboratory`, `PetHouse`, `Blacksmith`, `BoostSuperTroop`, `BoostStructure` | `helperhut.py`, `supertroop.py`, phần lab/pet/equip trong `upgrades.py` | `village/helperhut.py`, `village/supertroop.py` | MOVE + DETACHED |
| `Village/SwitchAccount*`, `BotCommand` | `profiles/profile_manager.py`, `main.check_and_switch_profile_if_needed`, `smart/remote.py` | `config/profiles.py` + `core/bootstrap.py` | MOVE |
| `Village/VillageReport`, `ProfileReport`, `chkShieldStatus`, `isGoldFull…` | `vision.read_loot`, `vision.is_loot_full`, `stats.py`, `smart/economy.py` | `vision/state.py`, `core/stats.py` | MOVE |
| `Village/checkObstacles`, `CheckTombs` | `obstacles.py` | `village/obstacles.py` | MOVE + DETACHED |
| `Village/Personal Challenges` | `rewards.py` (event) | `village/rewards.py` | MOVE + DETACHED |
| `Village/BuilderBase/*` | `builder_base.py` | `builder_base/chores.py` | MOVE |
| GUI/*, `MBR GUI Control*` | `crb/*` (19 module) | `crb/` (KEEP), `ui/bot_worker.py` | KEEP (+ SPLIT form_window khi cần) |
| `functions/Other/Click`, `ClickOkay`, `FindPos` | `adb.tap`, `actions.click_point`, `vision` | `emulator/input.py` + `vision/match.py` | SPLIT |
| `Other/SetLog`, `CreateLogFile`, `Time`, `_Sleep`, `_SleepStatus` | `crb/log_sink.py`, `utils`, `adb.wait` | `utils/logs.py` | MERGE |
| `Other/MakeScreenshot`, `SaveDebugImage` | `debug_dump.py`, `vision.grab`, `adb.screencap` | `core/debug.py` | MOVE |
| `Other/TogglePause`, `RestartBot`, `CloseRunningBot` | `control.BotControl`, `recovery.py`, `startup` | `core/control.py`, `core/recovery.py` | MOVE |
| `Other/ApiClient`, `ApiHost`, `Api` | `updates/client.py`, `updates/engine.py`, `smart/remote.py`, `smart/webdash.py` | `updates/`, `smart/` | KEEP |
| `Other/Json`, `_Memory`, `TcpTable`, `WmiAPI`, `BinaryCall` | — | — | MISSING (PySide6/stdlib thay thế) |
| (không có) | `home_core.py` (vòng Home Village native) | `home/core.py` | MOVE (mới của REKTBOT) |
| (không có) | `smart/*` (16 module) | `smart/` | KEEP |
| (không có) | `error_popup_watcher.py` + `recovery.py` | `core/recovery.py` + `core/popups.py` | MERGE |
| (không có) | `scheduler.py` | `core/scheduler.py` | MOVE |
| (không có) | `test_switch_cases.py`, `gen_tree.py`, `cg_tree_gen.py` | `tools/` (không thuộc runtime) | MOVE ra khỏi `source/` (DELETE_CANDIDATE khỏi runtime) |
| (không có) | `utils.update_checker.py`, `crb/updates_ui.py`, `smart.farm`, `smart.goals` | — | DELETE_CANDIDATE (dormant, không importee) |

## 5. Dependency map (thực tế)

```
tầng 4  main · crb/* · ui/bot_worker
           │  main → home_core, recovery, startup, crb? (không), ui? (không)
           ▼
tầng 3  home_core · attack/* · village features (walls/upgrades/collect/donate/…/clangames/
        capital/ranked/war) · builder_base · smart/* · profiles/* · updates/* · startup · recovery
           │
           ▼
tầng 2  adb · vision · actions · zoomnorm · ui2_zoom · scheduler · error_popup_watcher
           │
           ▼
tầng 1  fixed_points · defaults · control · stats · debug_dump · autoit_ocr · digit_ocr ·
        ocr_regions · pixel_checks · storage_checks · cg_tree_gen
           │
           ▼
tầng 0  utils (runtime_paths, update_checker)
```

Hub (nhiều importee): `fixed_points` 39 · `adb` 35 · `utils.runtime_paths` 26 · `control` 13 ·
`smart` 12 · `attack` 10 · `ui2_zoom` 9 · `actions` 8 · `attack.geometry` 7 · `main` 7 ·
`crb.i18n` 7.

Audit hiện tại: **cycles=0, upward=0** (`tests/test_architecture.py` khoá cả hai).

## 6. Đề xuất cấu trúc `source/` (chỉ package khi có lý do)

```
source/
├─ main.py                       (entry point, giữ ở gốc: `python main.py` / worker gọi trực tiếp)
├─ core/        coords.py (fixed_points)   defaults.py   control.py   stats.py   debug.py
│               recovery.py                popups.py     scheduler.py
├─ emulator/    device.py (adb)            config.py (startup)   zoom.py (zoomnorm, ui2_zoom)
├─ vision/      templates.py   match.py    state.py   bar.py   ocr.py (autoit_ocr, digit_ocr)
│               regions.py (ocr_regions)   pixels.py (pixel_checks, storage_checks)
├─ config/      config_manager.py   profiles.py (profile_manager)   shared_prefs.py
├─ home/        core.py (home_core)   result.py (battle_end)   search.py (nếu tách từ core)
├─ attack/      alltroops.py  attacklogic.py  deploy_zone.py  redline.py  csv_script.py
│               lootmax.py  scripted.py  air_dragon.py  dragon.py  edragon.py  geometry.py
├─ village/     walls.py  upgrades.py  collect.py  donate.py  helperhut.py  obstacles.py
│               rewards.py  supertroop.py  clangames.py  capital.py  ranked.py  war.py
├─ builder_base/ base.py (builder_base)  chores.py  attack.py
├─ smart/       (giữ nguyên 16 module)
├─ crb/         (giữ nguyên 19 module; tách form_window theo tab khi chạm vào)
├─ ui/          bot_worker.py
├─ updates/     (giữ nguyên)
└─ utils/       runtime_paths.py  logs.py (gom log helper)
```

**Vì sao chỉ 6 package mới** (`core`, `emulator`, `vision`, `config`, `home`, `village`,
`builder_base`) và **không** tách nhỏ hơn:
- Mỗi package có ≥ 2 module cùng ranh giới nghiệp vụ, khớp nhóm MyBot nhưng **không** theo
  one-file-per-function.
- `attack/`, `smart/`, `profiles/`, `updates/`, `crb/`, `ui/`, `utils/` đã có sẵn → giữ tên
  (`profiles/` đổi thành `config/` chỉ khi thật cần; có thể giữ `profiles/` để tránh 4 import
  rewrite không cần thiết).
- Không tạo `Manager`/`Service`/`Factory`/`EventBus`; package chỉ là namespace thư mục, mỗi file
  vẫn là module phẳng như hiện tại.
- `main.py` giữ ở gốc vì harness/tools/ui gọi `python source/main.py` và `import main`.

## 7. Dune compatibility cho cấu trúc đề xuất

Tier map mới (giữ 5 tầng, chỉ đổi tên package; audit đọc `LAYERS` trong `tools/audit.py`):

| Tier | Package đề xuất | Ghi chú |
|---|---|---|
| 0 | `utils` | runtime paths, log helper |
| 1 | `core` (coords/defaults/control/stats/debug), `vision.regions`, `vision.pixels` | hằng số + state, không import nghiệp vụ |
| 2 | `vision` (templates/match/state/bar), `vision.ocr`, `emulator` (device/config/zoom), `actions`, `scheduler`, `error_popup_watcher` | đọc màn hình, điều khiển thiết bị |
| 3 | `home`, `attack`, `village`, `builder_base`, `smart`, `config`, `updates`, `startup` | nghiệp vụ |
| 4 | `main`, `crb`, `ui` | entry point / GUI |

Kiểm tra đã thực hiện cho cấu trúc hiện tại, và phải giữ sau migration:

- **Circular imports**: hiện `cycles=0`; quy tắc "import trong hàm để phá vòng" đã có
  (`dune.lazy-import`). Sau khi gom package, vòng tiềm ẩn mới chỉ có thể xuất hiện giữa
  `home` ↔ `attack` (attack không được import `home`) và `vision` ↔ `emulator` (adb không được
  import vision) → giữ chiều hiện tại.
- **Upward dependencies**: hiện `upward=0`; `LAYTERS` phải cập nhật **cùng commit** với lần move
  đầu tiên, nếu không `test_layers_cover_every_top_level_package` fail ngay (tốt: gate bắt lỗi).
- **Shared state**: 10 state được review trong `tests/test_architecture.py`
  (`adb.DEBUG_VISION`, `adb._CACHED_TARGET`, `attack.deploy_zone.ENABLED`,
  `control.BotControl.paused/stop_requested`, `main.active_config/active_profiles/
  last_profile_switch/loot_full_confirmed_profiles/profile_loot_status`). Nếu đổi tên module,
  khoá này phải đổi theo **và** bỏ entry chết `main.loot_full_confirmed_profiles` (Agent 2 đã xoá
  biến này; entry còn lại là di sản — cơ hội dọn cùng lúc, không phải lý do để move).
- **GUI entry points**: `crb.app.create_app()`, `crb.form_window.FormMainWindow`,
  `ui.bot_worker.BotWorker` — migration không đổi tên 3 thứ này, chỉ import nội bộ đổi.
- **Runtime resource paths**: `utils.runtime_paths` (APP_LAUNCH_DIR / `runtime/`) là tương đối với
  thư mục chạy, **không** phụ thuộc vị trí module → không ảnh hưởng.
- **Config/profile paths**: `profiles.config_manager.BASE_DIR = resolve_writable_path('profiles')`
  — không đổi; `ConfigManager`/`SharedPrefsManager` phải giữ nguyên tên class vì
  `crb/store.py` và tests dùng.
- **Tests/tools bị ảnh hưởng**: `sys.path.insert(0, source)` ở `tests/*` và `tools/*` vẫn đúng
  (package nằm dưới `source/`); nhưng import trực tiếp phải đổi: **89 câu import** trong
  `tests/`, `tools/`, `benchmarks/`; `tools/ci_smoke.MODULES` (21 tên), `tools/audit.LAYERS` +
  `DEAD_CODE_EXEMPT_FILES` (`'defaults.py'`, `'main.py'`… so khớp theo basename nên vẫn đúng),
  `tests/test_architecture.py` (khoá state), `benchmarks/bench.py` (`from profiles import
  config_manager`, `import vision as vision_mod`).
- **Dynamic import**: duy nhất `main.py:433 __import__(name)` (chore gate) → thành
  `village.<name>`; `attack.scripted.strategy_modules()` giữ nguyên (tham chiếu tĩnh).

## 8. Kết luận

- MyBot tổ chức **theo hành động** (mỗi chức năng một file, 273 file) + global variables; REKTBOT
  tổ chức **theo module nghiệp vụ** (98 module) — hướng của REKTBOT tốt hơn, chỉ thiếu **tầng thư
  mục**.
- Vấn đề lớn nhất của REKTBOT không phải số module mà là **39 file ở `source/` gốc** trộn 5 nhóm
  (thiết bị, thị giác, nghiệp vụ làng, recovery, tiện ích) + 4 module "ôm" quá nhiều trách nhiệm
  (`vision`, `form_window`, `clangames`, `upgrades`).
- Đề xuất: **6 package mới** (`core`, `emulator`, `vision`, `config`, `home`, `village`) +
  `builder_base/`; **không** đổi tên `crb/`, `smart/`, `updates/`, `ui/`, `utils/`, `attack/`;
  **không** tách one-file-per-function; **không** thêm framework.
- Không xoá gì trong phase này: 12 module DETACHED giữ nguyên (đang chờ khôi phục), 8 DORMANT chỉ
  là ứng viên DELETE_CANDIDATE, cần quyết định riêng.

Chi tiết thứ tự di chuyển, rủi ro và điều kiện kiểm chứng: xem
`reports/REKTBOT_SOURCE_MIGRATION_PLAN.md`.
