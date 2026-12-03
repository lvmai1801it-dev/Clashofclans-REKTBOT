# OCR và Toạ độ — port từ MyBot (AutoIt)

Tài liệu này mô tả cách bot đọc chữ và kiểm tra màn hình, **toàn bộ port từ MyBot**
— dự án AutoIt phát triển hơn 10 năm với cộng đồng lớn. Không có phụ thuộc ra ngoài
repo: mọi dữ liệu cần thiết đều nằm trong `runtime/OcrSamples/`.

## Vì sao port từ MyBot

AutoIt giải quyết bài toán này bằng một cách khác hẳn template matching:

| | MyBot (AutoIt) | Template matching thông thường |
|---|---|---|
| Dữ liệu glyph | **file text** (~714 KB, 121 model) | ảnh PNG, hàng nghìn file |
| So khớp | luma tuyệt đối + điểm neo hiếm | `TM_CCOEFF_NORMED` (chuẩn hoá) |
| Đọc số HUD | ~2 ms | 10–50 ms |
| Chịu đổi màu | có (chế độ "bake" cho loot vàng) | thường phải chụp lại mẫu |
| Phụ thuộc | không có | OpenCV + file mẫu |

Điểm cốt lõi: **so luma tuyệt đối với tolerance 35**. Template matching chuẩn hoá
mean/variance nên một mảng màu khớp với hàng nghìn vị trí; so tuyệt đối thì glyph
8×10 chỉ khớp đúng một chỗ.

## Cấu trúc

```
runtime/OcrSamples/       121 file .txt — glyph cho mọi loại chữ trong game
source/autoit_ocr.py      engine: nạp glyph, đọc ảnh, bake loot vàng
source/ocr_regions.py     toàn bộ vùng đọc OCR + trạng thái sử dụng
source/pixel_checks.py    90 phép kiểm pixel màu trạng thái màn hình
source/storage_checks.py  logic "kho đầy" (sticky) theo isGoldFull.au3
```

## Định dạng glyph

Mỗi dòng trong `runtime/OcrSamples/<model>.txt`:

```
30|8|10|0,1,255;0,2,255;0,3,255;...
 │  │  │  └─ danh sách pixel: x, y, luma
 │  │  └──── chiều cao
 │  └─────── chiều rộng
 └────────── luma trung bình của glyph
```

Nhãn `30` là **UTF-8 bytes dạng hex** → `'0'`. `312d` → `'1-'`.

## Cách engine chọn điểm neo

Thay vì quét mọi vị trí (chậm), engine chọn **pixel hiếm nhất** trong glyph làm neo,
rồi chỉ thử ở những nơi ảnh có pixel cùng luma:

```python
anchor_index = int(np.argmin(cost[glyph.luma]))   # cost = số pixel cùng luma ±35
```

Pixel hiếm → ít ứng viên → tìm nhanh. Sau đó kiểm toàn bộ điểm còn lại bằng
`abs(luma_ảnh - luma_mẫu) <= 35` và sai số trung bình `<= 10`.

## Các model quan trọng

| Model | Dùng cho | Kích thước |
|---|---|---|
| `coc-ms` | Số HUD làng nhà (gold/elixir/dark/gem) | 12 glyph |
| `coc-v-g` | Loot vàng đối thủ (chữ vàng) | 10 glyph |
| `coc-v-e` | Loot elixir đối thủ (chữ hồng) | 10 glyph |
| `coc-v-de` | Loot dark đối thủ (chữ tím) | 10 glyph |
| `coc-v-t` | Trophy đối thủ | 10 glyph |
| `coc-overalldamage` | % Overall Damage | — |
| `coc-loot` | Loot trong báo cáo sau trận | — |
| `coc-build` | Tên + level công trình | 70 KB |

**Quan trọng:** ba model `coc-v-*` khác nhau vì mỗi loại chữ có màu và độ tương
phản nền khác nhau. Dùng chung `coc-ms` cho loot đối thủ sẽ **thất bại hoàn toàn**
(đã kiểm: 0/9 PASS so với 9/9 PASS khi dùng đúng model).

## Vùng đọc OCR

Xem `source/ocr_regions.py`. Mỗi entry ghi rõ nguồn AutoIt và trạng thái:

```python
REGIONS = {
    "home_gold": (HOME_GOLD, "coc-ms", "dash", "VillageReport.au3:39", "DUNG"),
    ...
    "enemy_trophy": (ENEMY_TROPHY, "coc-v-t", "digits", "getOcr.au3:65", "CHUA-DUNG"),
}
```

- **DUNG** — đã nối vào code, đang chạy
- **CHUA-DUNG** — đã có toạ độ, chưa phát triển tới; khi cần chỉ việc gọi
  `ocr_regions.read_region(ocr, screen, "<tên>")`

Danh sách hiện tại:

| Trạng thái | Entry |
|---|---|
| DUNG (11) | home_gold, home_elixir, home_dark, home_gems, home_trophies, enemy_gold, enemy_elixir, enemy_dark, bb_gold, bb_elixir, overall_damage |
| CHUA-DUNG (16) | bb_gems, enemy_trophy, ebo_gold/elixir/dark, report_gold/elixir/dark, army_camp_current/total, builders, remain_lab, remain_hero, reload_msg, maintenance, clan_games_points |

## Thợ xây (cả 2 làng + lab)

Port từ `getBuilderCount.au3` + `getOcr.au3:218` (`getBuilders`).

```python
vision.read_builders(screen)                    # làng chính -> (0, 4)
vision.read_builders(screen, builder_base=True) # làng phụ  -> (0, 2)
vision.read_lab_builder(screen)                 # lab       -> (1, 1)
```

Ba điểm khác nhau giữa các nơi:

| | Làng chính | Làng phụ | Lab |
|---|---|---|---|
| Toạ độ | `(750, 600)` | `(750, 600)` | `(800, 600)` |
| Crop | 45×24 | 45×18 | 45×18 |
| Độ lệch dọc thử | `[0,-3,3,-6,6]` | `[0,-1,1]` | `[0,-1,1]` |
| Model | `coc-Builders` → `coc-t-b` | `coc-Builders` → `coc-BBAttackAvail` → `coc-t-b` | `coc-Builders` → `coc-t-b` |

**Logic chuẩn hoá** `_NormalizeBuilderCount` đã port thành `normalize_builder_count()`:

```python
normalize_builder_count("3/5")  -> "3#5"
normalize_builder_count("6/5")  -> ""     # loại: free > total
normalize_builder_count("")     -> ""
```

**Goblin Builder**: làng chính có thể có thêm 1 thợ. AutoIt dò ảnh `GobBuilder`
trong vùng `(735,570)-(800,600)` rồi trừ khỏi số đọc được. Vùng đã có trong
`ocr_regions.GOB_BUILDER_REGION` nhưng **chưa nối** (cần template `GobBuilder`).

**Lab đặc biệt**: `getLabBuilderCount` chỉ nhận dạng `^[0-2]#[12]$` vì lab có
tối đa 2 slot. Khi đọc ra `0#2` hoặc `2#2` thì quy về `0#1` / `1#1`.

## Lính / khí trên attack bar

```python
tiles = ocr_regions.find_attackbar_tiles(screen)
# [(29, 90), (103, 163), (181, 245), (262, 324)]

rows = ocr_regions.read_attackbar(ocr, screen)
# [{'x': (29,90),   'count': 6, 'level': 2},
#  {'x': (103,163), 'count': 4, 'level': 5},
#  {'x': (262,324), 'count': 1, 'level': 8}]
```

Toạ độ **đo thật** trên MEmu 860×732, không suy ra:

| Thành phần | Dải Y | X tính từ tile |
|---|---|---|
| Số lượng `xN` | 642..655 | `x1-26` .. `x1+3` (góc trên-phải) |
| Level | 705..715 | `x0+1` .. `x0+17` (góc dưới-trái) |

Model đọc số lượng: **`coc-t-s`** — đo 3/3 đúng với EDrag/Balloon/spell.
`coc-t-b` cũng đúng nhưng `coc-newarmy` và `coc-ms` đọc sai (`40b`, `43`, `1-`).

Tách tile: quét cột sáng ở 110px cuối, **ngưỡng 190**. Ngưỡng thấp hơn (150) làm
dính 2 tile liền nhau vì nền tile sáng vừa — đã đo và kiểm chứng.

Số lượng / sức chứa khác (cần khi phát triển tính năng train):

| Hàm | Model | Crop |
|---|---|---|
| `read_troop_quantity(x, y)` | `coc-newarmy` | 31×12 |
| `read_troop_quantity(x, y, spell=True)` | `coc-newarmy` | 22×10 |
| `read_capacity(box, 'camps')` | `coc-camps` | 55×12 |
| `read_capacity(box, 'spells')` | `coc-camps` | 35×12 |
| `read_capacity(box, 'siege')` | `coc-camps` | 40×16 |

## Làng phụ (Builder Base)

Port từ `BuilderBaseReport.au3` + `PrepareAttackBB.au3`. **Điểm quan trọng: làng phụ
dùng CÙNG toạ độ đọc tài nguyên như làng chính** — `getResourcesMainScreen(690, 22)`
cho gold và `(690, 59)` cho elixir. Không có bộ toạ độ riêng.

```python
rep = vision.read_bb_report(screen)
# {'gold': 1570000, 'elixir': 702820, 'trophy': 778,
#  'gold_full': False, 'elixir_full': False}
# None nếu không phải màn làng phụ
```

Ba điểm khác làng chính:

**1. Trophy đọc bằng voting 5 lần.** `getTrophyBuilderBase` đọc 5 lần tại các độ
lệch dọc `[0, -2, 2, -4, 4]`, mỗi lần crop 50×18, rồi chọn kết quả **lặp lại ≥2
lần**. Lý do ghi trong `getOcr.au3:93`: các model khác nhau cho giá trị lệch nhau
(3527 vs 4527) nên không thể bỏ phiếu giữa nhiều model. Đã port đúng vào
`ocr_regions.read_bb_trophy()`.

**2. Kiểm tra đầy kho khác hẳn.** Làng phụ chỉ kiểm **1 pixel** và không có cờ
sticky:

| | Làng chính | Làng phụ |
|---|---|---|
| Pixel | 2 (light + dark) | 1 |
| Màu gold full | `0xE7C00D` @ (651,29) | `0xE7C00D` @ (650,29) |
| Màu elixir full | `0xC027C0` @ (651,66) | `0x8027FF` @ (650,66) |
| Sticky | có | không |
| Dark elixir | có | không tồn tại |

**3. Nhận diện làng.** Dùng pixel màu `844,65` = `0x992EFC` (`ScreenCoordinates.au3:24`),
rẻ hơn template matching. Đã nối vào `vision.is_on_builder_base()`.

Xác minh trên ảnh thật (làng phụ: gold `1 570 000`, elixir `702 820`, trophy `778`):

```
is_on_builder_base  bb=True  home=False
bb_gold           1570000   PASS
bb_elixir          702820   PASS
bb_trophy             778   PASS
bb_gold_full       False    dist=127
bb_elixir_full     False    dist=201
```

Lưu ý: đọc số trên thumbnail dễ nhầm `5` với `9`. Khi nghi ngờ, phóng to vùng
ảnh 4× bằng `INTER_NEAREST` rồi đọc bằng mắt trước khi kết luận OCR sai.

## Toạ độ và offset

MyBot viết toạ độ cho màn 780px cao rồi cộng offset:

```autoit
$g_iBottomOffsetY = $g_iDEFAULT_HEIGHT - 720   ; 780 - 720 = 60
$g_iMidOffsetY    = ($g_iDEFAULT_HEIGHT - 720)/2  ; 30
```

`ocr_regions.py` và `pixel_checks.py` đã **cộng sẵn** các offset này, nên dùng
trực tiếp `screen[y1:y2, x1:x2]` không cần tính lại.

## Chế độ "bake" cho loot vàng sự kiện

Khi Supercell bật sự kiện, chữ loot chuyển màu vàng. MyBot biến pixel vàng thành
xám cùng độ sáng rồi đọc bằng bộ số chung:

```python
yellow = (r >= 160) & (g >= 140) & (abs(r-g) <= 55) & ((g-b) >= 35)
```

**Bẫy đã gặp:** HUD gold bình thường cũng màu vàng (77% pixel). Nếu dò toàn vùng,
bake kích hoạt sai và đọc ra số rác. MyBot dò **chỉ 25 cột đầu**
(`_OcrNormalizeYellowLoot($hSource, 25)`) — đó là mẹo phân biệt. Đã port đúng:

```python
YELLOW_PROBE_WIDTH = 25
YELLOW_MIN_PIXELS = 12
```

## Kiểm tra pixel màu (90 entry)

`pixel_checks.py` port `ScreenCoordinates.au3`. Cách dùng:

```python
import pixel_checks as pc

pc.check_pixel(screen, 'is_attack_page')      # True/False
pc.pixel_distance(screen, 'is_attack_page')   # sai số lớn nhất — dùng để hiệu chỉnh
pc.check_all(screen)                          # dict toàn bộ 90 entry
```

Xác minh trên ảnh thật:
```
is_main          dist=0     (làng nhà)
is_attack_page   dist=0     (màn chiến đấu)
surrender_button dist=0
next_btn         dist=1
```

Ưu điểm: 1 lần đọc pixel, micro giây. Nhược điểm: màu dễ lệch khi game đổi giao
diện → phải cập nhật tay. Vì vậy dùng **kết hợp**: pixel màu cho câu hỏi nhanh
("có phải attack page không"), template cho câu hỏi khó ("đây là nút nào trong 40 loại").

## Kho đầy (storage_checks.py)

Port `isGoldFull.au3` / `isElixirFull.au3` / `isDarkElixirFull.au3`:

```python
state = storage_checks.StorageState()
full = state.all_full(screen, gold=7337097, elixir=8260000)
# {'gold': False, 'elixir': False, 'dark': False}
```

Logic: kiểm **2 pixel** (một sáng ở đỉnh thanh, một tối ở vạch giới hạn). Cả hai
đạt → đầy. Có cờ **sticky**: khi đã từng đầy thì không tắt ngay, chỉ tắt khi tài
nguyên tụt dưới ngưỡng resume. Nhờ vậy bot không nhảy trạng thái khi thanh dao
động quanh vạch.

Kiểm nhanh không cần sticky: `storage_checks.is_loot_full_now(screen)`.

## Đường dẫn samples

`autoit_ocr.default_samples_dir()` tìm theo thứ tự:

1. biến môi trường `MYBOT_OCRSAMPLES` (dùng bộ glyph khác)
2. `<app_root>/OcrSamples` → `runtime/OcrSamples`
3. `<bundle_root>/OcrSamples` (khi đóng gói PyInstaller)
4. `<source>/../runtime/OcrSamples`

**Không trỏ ra ngoài repo.** Bản cũ hard-code `F:\MyBot PHMOD...` nên clone git
về là hỏng toàn bộ OCR.

## Khi cần thêm vùng đọc mới

1. Mở `getOcr.au3` của MyBot, tìm hàm tương ứng (ví dụ `getRemainHero`)
2. Ghi lại `model`, `x_start`, `y_start`, `width`, `height`
3. Thêm vào `ocr_regions.py` dạng `_box(x, y, w, h)`, kèm comment nguồn
4. Đổi trạng thái từ `CHUA-DUNG` thành `DUNG` khi đã nối vào code

## Khi cần thêm phép kiểm pixel mới

1. Mở `ScreenCoordinates.au3`, tìm entry `$aXxx[4] = [x, y, 0xCOLOR, tol]`
2. Thêm vào `PIXEL_CHECKS` trong `pixel_checks.py` (giữ offset nếu có)
3. Kiểm bằng `pixel_distance(screen, key)` trên ảnh thật — phải ≤ tolerance

## Lưu ý khi game cập nhật

Cả hai cách đều cần bảo trì khi Supercell đổi giao diện:

- **Pixel màu**: sửa một số trong `PIXEL_CHECKS`
- **Template**: chụp lại PNG
- **OCR glyph**: hiếm khi phải sửa — glyph số ít đổi; nếu đổi, cập nhật file `.txt`

Comment trong `ScreenCoordinates.au3` ghi rõ mốc cập nhật (`August 2026`,
`Jun23 Update`) — hữu ích để biết entry nào cũ.
