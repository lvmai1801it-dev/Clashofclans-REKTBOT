# Changelog

Mọi thay đổi đáng chú ý của dự án được ghi ở đây.
Định dạng theo [Keep a Changelog](https://keepachangelog.com/vi/1.1.0/),
phiên bản theo [Semantic Versioning](https://semver.org/lang/vi/).

## [Chưa phát hành] — Luồng Start 860×732: bàn giao đúng profile, BB_ONLY, preflight

Đợt này chỉnh luồng bấm Start trên MEmu 860×732 (ADB, `127.0.0.1:21523`): bot phải
xác định đúng instance, đúng profile, đúng màn hình rồi mới giao cho
`farming.run_farming()`, và **không** giao khi bộ đếm tài nguyên chưa đọc được.

### Sửa lỗi

- **Preflight báo READY dù OCR chưa đọc được tài nguyên.** `_check_compact_display()`
  kết thúc bằng `return home_seen`, nên hễ thấy làng là báo xong — kể cả khi
  `read_loot()` trả `(None, None, None)` lúc AutoItOcr còn khởi động. Bot vào farm
  rồi tấn công trên ngưỡng vàng rác.

  Nay hàm trả `(ready, reason)`:
  - `ready` chỉ `True` khi HUD xác nhận **và hai lần đọc liên tiếp giống nhau**.
  - `reason` phân biệt `ready` / `counters` / `lost_home` / `battle_menu` /
    `builder_base` / `loading` / `not_home`.
  - HUD biến mất trước khi bộ đếm ổn định → xoá `home_seen`, đặt `home_lost`,
    không dùng trạng thái cũ.
  - `0` là số dư hợp lệ, chỉ `None` mới là chưa đọc được; Dark được phép `None`
    (làng không có kho Dark).
  - Thêm mốc cứng 120 s để HUD nhấp nháy không kéo dài deadline vô hạn.

- **Hai chỗ bỏ qua kết quả `s()` trước khi mở Battle.** `farming.py` gọi `s()` ở
  `CHOOSE_ARMY` và `READY_TO_ATTACK` nhưng bỏ giá trị trả về, rồi `t()` mở
  Battle ngay. Khi HUD không đọc được, `s()` trả `'RECOVERY'` mà không ai dùng.
  Nay cả hai chỗ kiểm `hud_ok == 'RECOVERY'` và trả về trước mọi thao tác mở Battle.

- **Kết quả xác nhận profile không quyết định bàn giao.** Sau khi đổi profile,
  `_confirm_profile_ready()` có thể trả `no_village` / `no_counters` nhưng main
  vẫn đi tiếp; bước chờ sau đó chỉ cần thấy nút Battle là giao cho farm.

  Nay thêm trạng thái `profile_handoff` (`ready` / `builder_base` / `unconfirmed`),
  `handoff_recoveries` và `_confirm_handoff()` dùng chung cho **cả** nhánh chọn
  profile lúc Start và nhánh đổi định kỳ. `run_farming()` chỉ chạy khi
  `profile_handoff == 'ready'` (hoặc BB_ONLY). Chưa xác nhận → kiểm lại, rồi
  recovery; quá 3 lần (`MAX_HANDOFF_RECOVERIES`) thì dừng, không lặp vô hạn.
  Nhánh single-village cũng xác nhận, nếu không gate sẽ treo farm vĩnh viễn.

  Hai lần đọc ổn định chỉ xác nhận **HUD**; danh tính tài khoản vẫn do
  `profile_manager.switch_to_profile()` chứng minh (nó chờ đúng account load
  xong), ảnh chụp sau đổi đối chiếu tên + tài nguyên.

- **BB_ONLY không giữ được Builder Base.** `_ensure_mode_screen()` đọc đúng
  cấu hình, nhưng `main.py` còn hai nhánh phát hiện Builder Base rồi
  swipe/tap về Home trước `run_farming()`, và `farming.py` xử lý quay về Home
  trước khi tới nhánh BB_ONLY, kèm chờ HUD Home.

  Nay `BB_ONLY` lấy từ cấu hình **hiệu lực sau khi merge** (global + profile)
  và áp dụng xuyên suốt: nhánh BB_ONLY dời lên **đầu** trạng thái HOME trong
  `farming.py`, trước mọi swipe/tap và trước bước chờ HUD; hai nhánh
  `bb_detection` trong `main.py` chỉ quay về Home khi `BB_ONLY` tắt.

- **Builder Base bị nhận là làng chính.** `is_home_village()` cũng khớp BB
  (marker Shop/chat dùng chung, thanh tài nguyên BB nằm cùng chỗ). Preflight
  báo `ready` trên BB và đọc HUD BB (2 700 000 / 1 643 911) như tài nguyên Home
  — phát hiện khi chạy live.

  Nay `at_home = is_home_village(frame) and not is_on_builder_base(frame)`.

- **Dialog "You have been disconnected due to inactivity" bị bấm Back.** Dialog
  này làm tối cả làng nên rơi vào nhánh "menu che làng" và bị `adb.back()`,
  trong khi chỉ nút RELOAD GAME mới đóng được → kẹt tới timeout. Nay nhận diện
  riêng bằng `_inactivity_dialog()` và kiểm **trước** nhánh menu che làng; bấm
  đúng nút RELOAD GAME.

- **Zoom chỉ "gửi cử chỉ" mà không có bằng chứng ảnh.** `zoom_out()` gửi pinch
  rồi `reset_world_scale()` — giả định camera đã đúng. Thêm
  `zoom_out_verified()` trả `(sent, confirmed)`; khi ảnh không xác nhận, việc
  cần toạ độ bản đồ (collect / obstacles) bị hoãn thay vì chạy trên scale sai.

- **Mốc zoom của 860 là 0.92, không phải 1.0.** Đo 6 lần trên MEmu: scale
  `0.920`, stdev `0.000`. Với `TARGET = 1.0`, giá trị này nằm đúng mép dung sai
  0.08 — lệch 0.001 là fail. Thêm `TARGET_COMPACT = 0.92`.

- **Vòng chờ vàng 180 s không kiểm Stop.** `s()` ngủ tới 180 s giữa hai lần
  kiểm; bấm Stop phải chờ hết. Nay gọi `adb.check_stop()` trong vòng chờ.

- **`SEARCH_BOX` của zoomnorm là toạ độ 1600×900** `(120, 50, 1480, 760)`, tràn
  ra ngoài khung 860×732. Đổi về `(60, 45, 800, 620)`.

- **`_check_compact_display()` dựng `Vision` riêng rồi `main()` dựng thêm lần
  nữa** — nạp 2 lần 260 template + 122 model OCR. Nay một `Vision` dùng chung.

### Thêm mới

- `docs/LUONG_HOAT_DONG.md` và `docs/luong-hoat-dong/01..07-*.md` — tài liệu
  luồng hoạt động (khởi động, nhận diện, farming, tấn công, việc làng, hồ sơ &
  phục hồi, dịch vụ) kèm bảng đọc log theo điểm dừng.
- `tools/glyph_trainer.py` — cắt glyph từ ảnh chụp game, xuất model `.txt` cho
  `AutoItOcr` (hỗ trợ chữ dính/ligature).
- `tools/test_startup_bugs.py`, `test_startup_flow.py`, `test_startup_detectors.py`,
  `test_startup_wiring.py`, `test_handoff_bb.py`, `test_main_handoff.py`,
  `test_stop_live.py` — test hồi quy gọi hàm thật với ADB/Vision/đồng hồ giả.
- `tools/live_*.py` — harness chạy trên MEmu thật, dừng ở biên
  `run_farming()` / `builder_base.run_only()` nên không mở trận.

### Cải thiện — tường và nâng cấp (860×732)

- **Nâng tường theo % kho:** thêm `WALL_START_FILL_PERCENT` (mặc định 90) và
  `WALL_STOP_FILL_PERCENT` (mặc định 5), có trong Settings và Form. Bot bắt đầu
  khi thanh vàng/elixir đạt ngưỡng start và dừng khi tụt về ngưỡng stop.
- **Tường 860:** hộp đọc giá tiền rộng/đủ cao (`COST_CHECK_WIDTH = 92`,
  `COST_CHECK_HEIGHT = 20`) — crop hẹp cũ cắt số còn 1 glyph ("6", "2", "8").
  Vùng hành động `WALL_ACTION_REGION = (140, 550, 700, 700)` phủ trọn tile.
- **Nâng cấp 860:** dùng dataset tên công trình cắt từ màn thật
  (`templates_860x732/upgrades/dataset/…`), thay bản scale từ 1600 chỉ đạt ~0.44.
  `pytesseract` thành tuỳ chọn: thiếu thì bỏ qua OCR giá/tên thay vì chết cả lượt.
- **Builder Base 860:** toạ độ đo trực tiếp (`BB_BATTLE_BUTTON`, `BB_FIND_NOW_REGION`,
  `BB_END_REGION`, `MACHINE_CARD`, `CARD_XS`, `BB_MAP_CENTRE`…); thả quân dùng
  vòng deploy ONNX (`deploy_zone.deploy_ring`) thay đường thẳng cố định.
- **Màn thưởng / login:** vùng chạm rương đúng thân rương
  (`REWARD_HIT_AREA = (350, 270, 490, 415)`), 6 lần chạm mới hiện Continue;
  đóng "Tap!" chest và card Continue khi profile vừa login.
- `battle_end`, `attacklogic`, `lootmax`, `smart/*` cập nhật toạ độ/vùng đọc
  sang 860 và đọc thêm Dark Elixir.
- Xoá `source/display_profile.py` — không còn nhánh 1600×900 cần override.

### Kiểm chứng trên MEmu thật (860×732, `127.0.0.1:21523`)

| Kịch bản | Kết quả | Bằng chứng |
|---|---|---|
| Start làng chính | PASS | `handoff=ready`, gold `6 349 960`, dừng tại `run_farming` |
| Đổi profile thật | PASS | A = `6 349 960 / 12 824 709 / 310 000` (thợ 1) → B = `5 443 466 / 721 483 / 148 864` (thợ None); ảnh khớp tên |
| BB_ONLY=True trên BB | PASS | `reason=builder_base`, `run_only` gọi 1 lần, `go_home` 0 lần, không đọc OCR Home |
| BB_ONLY=False trên BB | PASS | `go_home` chạy, bàn giao khi `is_on_bb=False` |
| OCR lỗi trên màn thật | PASS | Màn đọc được, inject `None` → `unconfirmed` + recovery, không farm |
| Preflight với OCR tắt | PASS | `ready=False reason=counters` |

Test offline: 22 + 24 + 10 + 6 + 26 + 4 = **92 pass, 0 fail**, cộng
`ci_smoke.py` (21 module, form mở OK).

### Ghi chú kỹ thuật

- `is_home_village()` khớp cả Builder Base. Mọi chỗ hỏi "đang ở làng chính?"
  để quyết định thao tác phải loại trừ `is_on_builder_base()`.
- `switch_to_profile()` chờ thấy làng, nhưng làng của tài khoản **cũ** cũng là
  làng: xác nhận sau đổi cần hai lần đọc liên tiếp giống nhau để không gán số
  của A cho B.
- Khi chạy live, harness chỉ được là **spy** ở biên `run_farming()` /
  `run_only()`. Gọi hàm thật rồi mới chặn sẽ mở trận thật.

## [Chưa phát hành] — Số lượng lính đọc bằng OCR glyph

### Sửa lỗi

- **`alltroops` đọc sai số lượng lính.** `vision.read_troop_count()` dùng
  HSV mask + `findContours` + `TM_CCOEFF_NORMED`, không hề dùng OcrSamples.
  Đo trên ảnh attack bar thật: phương pháp cũ trả `None` ở phần lớn vị trí và
  sai số khi lệch vài pixel.

  Nay port đúng `GetAttackBar.au3:167-168`:
  ```
  getTroopCountSmall(ocrX, ocrY)      -> model "coc-t-s"  (đọc trước)
  nếu = 0: getTroopCountBig(ocrX, ocrY - 2) -> model "coc-t-b" (lệch lên 2px)
  ```

- Thêm `TROOP_COUNT_MODEL_SMALL` / `TROOP_COUNT_MODEL_BIG` vào `fixed_points.py`
  và hàm `_digits_to_int()` (tương đương `StringRegExpReplace(..., "\D", "")`).

### Kiểm chứng trên ảnh attack bar thật (MEmu 860×732)

Ảnh hiện `x6` EDrag, `x4` Balloon, `x1` spell:

```
detect_tabs = {'troop_edragon': (60, 680), 'troop_balloon': (132, 680)}
read_troop_count((60,680))  -> 6   PASS
read_troop_count((132,680)) -> 4   PASS

read_battle_snapshot -> TROOPS: balloon=4, edragon=6
```

### Ghi chú

- `detect_tabs` chỉ thấy 2/4 tile trên ảnh test vì repo thiếu template spell
  tương ứng (`spell_freeze` chỉ đạt 0.351). Đây là vấn đề template, không phải
  OCR số lượng — khi có template đúng thì số lượng đọc chính xác.
- Model `coc-t-s` có 10 glyph số (kích thước 4–11 px rộng, 12 px cao),
  `coc-t-b` tương tự nhưng thấp hơn 1px.

## [Chưa phát hành] — OCR & toạ độ port từ MyBot

Port toàn bộ hệ thống OCR và tọa độ từ MyBot (AutoIt), dự án phát triển hơn
10 năm với cộng đồng lớn. Mục tiêu: bot không còn phụ thuộc vào thư mục
`MyBot PHMOD` bên ngoài repo, nên người clone git về là chạy được ngay.

### Thêm mới

- `runtime/OcrSamples/` — 121 file glyph (714 KB), bản sao từ MyBot. Đây là
  dữ liệu OCR gốc: mỗi glyph là tập điểm thưa `(x, y, luma)`, không phải ảnh.
- `source/autoit_ocr.py` — engine OCR port nguyên thuật toán AutoIt:
  luma `(R + 2G + B) >> 2`, bucket 16 rổ, chọn **điểm neo là pixel hiếm nhất**
  để tìm nhanh, so khớp luma tuyệt đối (tolerance 35). Không dùng Tesseract,
  không dùng template ảnh.
- `source/ocr_regions.py` — 30 vùng đọc OCR, mỗi vùng ghi rõ nguồn AutoIt
  (`VillageReport.au3:39`, `GetResources.au3:33`, …) và trạng thái
  `DUNG` / `CHUA-DUNG`. Kèm các hàm đọc:
  - `read_region()` — đọc theo tên vùng
  - `read_builders()` — thợ xây cả 2 làng
  - `read_lab_builder()` — bộ đếm lab
  - `read_bb_trophy()` — trophy làng phụ (voting 5 lần)
  - `read_troop_quantity()` / `read_capacity()` — số lượng và sức chứa quân
  - `read_attackbar()` — số lượng + level toàn bộ attack bar
  - `normalize_builder_count()` — chuẩn hoá `_NormalizeBuilderCount`
- `source/pixel_checks.py` — 94 phép kiểm pixel màu trạng thái màn hình,
  sinh tự động từ `ScreenCoordinates.au3`. Nhanh hơn template matching
  (một lần đọc pixel thay vì crop + correlate).
- `source/storage_checks.py` — kiểm tra đầy kho theo `isGoldFull.au3`:
  kiểm 2 pixel (light + dark) và giữ **cờ sticky** để không nhảy trạng thái
  khi thanh tài nguyên dao động quanh vạch.
- `docs/OCR_AND_COORDINATES.md` — tài liệu đầy đủ về định dạng glyph, cách
  chọn điểm neo, danh sách model, và hướng dẫn thêm vùng đọc mới.

### Sửa lỗi

- **OCR loot đối thủ luôn trả rỗng.** `detect_loot()` dùng chung model
  `coc-ms` cho cả gold/elixir/dark, trong khi MyBot dùng ba model riêng
  (`coc-v-g`, `coc-v-e`, `coc-v-de`) vì mỗi loại chữ có màu và độ tương phản
  nền khác nhau. Đo trên ảnh thật: `coc-ms` cho 0/9 PASS, model riêng cho
  9/9 PASS. Trước đây loot đối thủ luôn rơi về fallback DigitOCR.
- **`default_samples_dir()` trỏ ra ngoài repo.** Bản cũ hard-code đường dẫn
  `F:\MyBot PHMOD…` nên người clone git về là hỏng toàn bộ OCR. Nay tìm theo
  thứ tự: biến môi trường `MYBOT_OCRSAMPLES` → `runtime/OcrSamples` →
  bundle → source.
- **Lọc ký tự quá khắt khe.** `text.isdigit()` huỷ toàn bộ kết quả nếu có một
  ký tự lạ; nay dùng `re.sub(r"\D", "", text)` giống
  `StringRegExpReplace(result, "\D", "")` của AutoIt — giữ phần số còn lại.
- **Chế độ "bake" loot vàng kích hoạt sai.** HUD gold bình thường vốn đã màu
  vàng (77% pixel), nên dò toàn vùng làm bake bật và đọc ra số rác
  (`8733709788` thay vì `7337097`). MyBot chỉ dò **25 cột đầu**
  (`_OcrNormalizeYellowLoot($hSource, 25)`) — đã port đúng mốc này.
- **Tách tile attack bar dính nhau.** Ngưỡng sáng 150 gộp hai tile liền kề
  thành một. Đo khoảng trống thật (8 / 17 / 17 px) rồi nâng ngưỡng lên 190.

### Cải thiện

- `vision.read_loot()` và `detect_loot()` nay lấy tọa độ từ `ocr_regions`
  thay vì hằng số rải rác, và dùng `read_loot()` để tự xử lý chữ vàng sự kiện.
- `vision.is_loot_full()` dùng cách AutoIt (2 pixel kiểm + sticky) là chính,
  chỉ fallback về đo tỉ lệ thanh khi thiếu entry.
- `builder_base.read_report()` đọc tài nguyên làng phụ theo đúng thứ tự
  `BuilderBaseReport.au3:37-41`.

### Thêm mới — Làng phụ (Builder Base)

- `vision.is_on_builder_base()` — nhận diện làng phụ bằng pixel màu `844,65`
  (`0x992EFC`), rẻ hơn template matching.
- `vision.read_bb_report()` — đọc gold / elixir / trophy / trạng thái đầy kho.
- Kiểm tra đầy kho làng phụ khác làng chính: chỉ **1 pixel**, màu elixir là
  `0x8027FF` (không phải `0xC027C0`), và **không có cờ sticky**.

### Đã kiểm chứng trên MEmu thật (860×732)

| Hạng mục | Kết quả |
|---|---|
| Làng chính — gold/elixir/dark | `7337097` / `8260000` / `144231` — 3/3 PASS |
| Loot đối thủ | `566982` / `408386` / `2073` — 3/3 PASS |
| Làng phụ — gold/elixir/trophy | `1570000` / `702820` / `778` — 3/3 PASS |
| Thợ xây làng chính / làng phụ | `(0, 4)` / `(0, 2)` — PASS |
| Lab | `(1, 1)` — PASS |
| Attack bar | `x6 lv2` / `x4 lv5` / `x1 lv8` — khớp ảnh |
| Pixel checks | `is_main`, `is_attack_page`, `next_btn` đều dist ≤ 1 |

### Ghi chú kỹ thuật

- Khi nghi ngờ OCR đọc sai, **phóng to vùng ảnh 4–8× bằng `INTER_NEAREST`**
  rồi đọc bằng mắt trước khi kết luận. Đã hai lần kết luận nhầm vì đọc
  thumbnail (`5` vs `9`, `0/4` vs `0/5`).
- Còn 16 vùng `CHUA-DUNG` đã có tọa độ sẵn; khi phát triển tới tính năng
  tương ứng chỉ cần gọi `ocr_regions.read_region()`.
- Goblin Builder: vùng `GOB_BUILDER_REGION` đã có nhưng chưa nối vì repo
  chưa có template `GobBuilder`.
