# Changelog

Mọi thay đổi đáng chú ý của dự án được ghi ở đây.
Định dạng theo [Keep a Changelog](https://keepachangelog.com/vi/1.1.0/),
phiên bản theo [Semantic Versioning](https://semver.org/lang/vi/).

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
