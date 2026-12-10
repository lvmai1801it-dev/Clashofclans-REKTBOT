# REKTBOT ATTACK ENGINE V1.0

Báo cáo kỹ thuật cho nhánh `lvmai/attack-engine`. Toàn bộ thay đổi nằm trong
`source/attack/`, không sửa chiến thuật CSV, không sửa UI, không thêm dependency.

## 1. Tóm tắt điều hành

- Vòng thả quân ONNX giờ được **kiểm tra hợp lệ sau khi sinh** (biên màn hình, lề an toàn,
  vùng UI tĩnh, mask lớp 1/2 của model), **khử trùng lặp**, và **chỉ ghi nguồn thực sự chọn**
  vào log.
- Vòng ONNX dùng **điểm tốt hơn** giữa Town Hall do caller đưa vào và **tâm hình học** của vùng
  lớp 1, nên Town Hall lệch tâm không còn làm ring co lại.
- AllTroops dùng **một offset vòng chung cho cả trận**, nhóm quân chia đều theo anchor, và mọi
  cú tap sau jitter đều được kiểm tra lại; tap nào rơi vào vùng cấm thì quay về đúng điểm ring.
- Trạng thái mask/class cũ được xoá khi model tắt hoặc dự đoán thất bại; ring rỗng được xử lý
  tường minh (bỏ qua thả quân kèm lý do, không crash).
- Ảnh debug zone/classes/waves có thêm số raw/validated/rejected, nguồn thực tế, tâm hình học,
  offset ring, số tap đã sửa jitter, và phân biệt **anchor dự kiến** với **tap thực tế**.

## 2. Phạm vi và ràng buộc

Được phép sửa: `source/attack/deploy_zone.py`, `source/attack/alltroops.py`, thêm test offline và
báo cáo này.

Không thay đổi: chiến thuật CSV (`csv_script.py`), Loot Maxxing, Air Dragon, scripted, chính sách
spell (AllTroops vẫn không dùng spell), giao diện, cơ sở dữ liệu, OCR, model, CSV runtime, các
hằng số `RING_ANGLES=96`, `SAFETY_PX=12`, `STEP_PX=4`, `MIN_RING_POINTS=24`, `OUT_MARGIN=8`.

Không thêm dependency runtime. ONNX Runtime 1.32.0 và OpenCV đã có sẵn trong môi trường.

## 3. Hiện trạng trước thay đổi

- `deploy_ring()` chọn nguồn đầu tiên có **bất kỳ** điểm nào: ONNX → red line → outer edges.
  Nếu ONNX trả về 1–23 điểm (dưới `MIN_RING_POINTS`) thì vẫn ghi log là ONNX, trong khi thực tế
  caller có thể phải dùng nguồn khác.
- Điểm ring ONNX không được kiểm tra lại theo biên màn hình/lề/mask sau khi sinh; không khử trùng
  lặp. Với Town Hall lệch tâm, ring có thể thiếu hướng hoặc trùng điểm.
- `_spread()` chọn `random.randrange(m)` **riêng cho từng thẻ**, nên các đợt quân không chia sẻ
  cùng một offset vòng; grouping giữa các wave không ổn định.
- Jitter của lính/hero/siege chỉ kiểm tra mask ở một nhánh, không kiểm tra biên màn hình/lề, và
  không thống kê các tap đã bị sửa.
- Khi ONNX tắt hoặc `predict()` lỗi, `_last_cls` có thể còn dữ liệu của trận trước.
- Ring rỗng làm `random.randrange(0)` trong `_spread()` ném `ValueError`.
- Ảnh debug chưa có số liệu kiểm tra hợp lệ, tâm hình học, hay phân biệt anchor kế hoạch với tap
  thực tế sau jitter.

## 4. Thay đổi kỹ thuật trong `deploy_zone.py`

Thêm các hàm nhỏ, tái sử dụng:

| Hàm | Vai trò |
|---|---|
| `is_safe_point(point, shape, mask)` | Kiểm tra công khai cho tap sau jitter: biên + lề `OUT_MARGIN` + mask cấm |
| `_valid_point(...)` | Lõi kiểm tra dùng chung |
| `_dedupe(points)` | Khử trùng lặp ổn định, giữ lần xuất hiện đầu |
| `_mask_center(cls, shape)` | Tâm hình học của blob lớp 1 lớn nhất, đã loại vùng UI |
| `last_ring_origin()` | Origin thực tế đã dùng (TH hoặc tâm hình học) |
| `last_stats()` | `raw/validated/rejected/source/origin/mask_center` của lần gọi gần nhất |

`deploy_ring()` mới:

1. Tính mask cấm một lần (`forbidden_mask`), gồm lớp 1 + lớp 2 đã giãn `SAFETY_PX` và vùng UI.
2. Sinh ring ONNX từ **TH** và từ **tâm hình học** (nếu khác quá 2 px), khử trùng lặp, kiểm tra
   hợp lệ, chọn phương án có nhiều điểm hợp lệ hơn.
3. Chỉ khi số điểm hợp lệ `< MIN_RING_POINTS` mới hạ xuống red line, rồi outer edges; mỗi nguồn
   đều qua cùng bộ kiểm tra và khử trùng lặp.
4. Ghi **một dòng nguồn thực tế** vào `source_log` và `last_stats()`.

Không đổi thứ tự fallback, không đổi ngưỡng, không đổi cách dự đoán ONNX (một lần/trận).

## 5. Kiểm tra toạ độ và fallback

Thứ tự giữ nguyên: **ONNX → OpenCV Red Line → static outer edges**.

Mỗi điểm phải thoả:

- `OUT_MARGIN <= x < W - OUT_MARGIN`, `OUT_MARGIN <= y < H - OUT_MARGIN` (lề 8 px).
- Không nằm trong mask cấm: lớp 1 (NO_DEPLOY), lớp 2 (INTERFACE), vùng UI tĩnh, đã giãn 12 px.
- Không trùng điểm đã có (so sánh theo pixel nguyên).

Nếu nguồn ONNX không đủ 24 điểm hợp lệ, fallback red line; nếu red line cũng không đủ, outer
edges. Nếu tất cả đều rỗng, `deploy_ring()` trả `[]`, `source_log` ghi
`no validated drop points`; `run_attack()` log lý do và bỏ qua thả quân thay vì crash.

Khi model tắt (`ENABLED['on'] = False`) hoặc `predict()` lỗi, `_last_mask` và `_last_cls` được
đặt `None`, nên không còn mask/class cũ từ trận trước.

## 6. Quản lý trạng thái ONNX

- `predict()` xoá `_last_error` khi thành công; giữ lỗi cụ thể khi thất bại.
- `forbidden_mask()` trả `None` khi không có model/lỗi; `deploy_ring()` xoá `_last_cls` trong
  trường hợp này.
- `deploy_ring()` chỉ dùng lại session ONNX đã tạo (một session, một lần suy luận/trận).
- Khi model không sẵn sàng, log của AllTroops ghi rõ `model not used: <lý do>`.

## 7. AllTroops: kế hoạch thả dùng chung

Thứ tự wave giữ nguyên:

1. **Wave 1**: siege làm mũi nhọn, rồi tank + wall breaker.
2. **Wave 2**: healer trước, rồi toàn bộ DPS/event troop còn lại.
3. **Wave 3**: hero chính, hero phụ (duke), rồi kích hoạt ability.
4. **Leftover**: thẻ ẩn sau thanh quân và `sweep_leftover_troops` hiện có; spell không bị chạm.

Thay đổi nhóm:

- `start = random.randrange(len(ring))` được chọn **một lần mỗi trận**, truyền cho mọi thẻ ở cả ba
  wave và thẻ ẩn.
- `_spread()` chia `count` thành `ceil(count / TROOPS_PER_SPOT)` anchor cách đều trên ring, dùng
  chung offset; số anchor tự thích nghi theo số lính và độ dài ring.
- Mỗi tap được jitter rồi kiểm tra bằng `is_safe_point`; nếu ra ngoài vùng an toàn thì dùng đúng
  điểm ring, đồng thời tăng `stats['corrected']`.
- Hero và siege cũng dùng `_safe_jitter`, không còn tap mù sau jitter.
- Không hard-code đội hình: tank/air/ground/mixed/event/hero-only đều đi qua cùng bộ lọc thẻ;
  không có tank thì wave 1 rỗng, air-only vẫn vào wave 2 bình thường.

## 8. Ảnh debug

Vẫn dùng `runtime/logs/alltroops_debug`, giữ tối đa 30 ảnh, xoá theo tuổi:

- `..._zone.png`: vùng cấm, ring, TH, origin thực tế, tâm hình học, dòng
  `raw ... | validated ... | rejected ...`, nguồn thực tế.
- `..._classes.png`: lớp 1 đỏ, lớp 2 xanh, còn lại là vùng thả được.
- `..._waves.png`: anchor ring màu xám (kế hoạch), tap thực tế theo màu từng wave, siege, số tap
  đã sửa jitter; dòng chú thích phân biệt `planned = grey anchors` và `actual taps = colours`.

Không có bước xác nhận bằng mắt/OCR sau khi tap, nên ảnh chỉ khẳng định **tap đã gửi**, không
khẳng định quân đã đáp. Điều này được ghi rõ trong ảnh và báo cáo.

## 9. Hiệu năng đo được (offline, CPU)

Đo trên 3 ảnh chụp 860×732 có sẵn trong `runtime/logs/`, ONNX Runtime 1.32.0 CPU provider, session
đã warm. Đây là số đo cục bộ, không phải tuyên bố nhanh hơn:

| Giai đoạn | Thời gian |
|---|---:|
| Đọc ảnh đã lưu (thay cho screenshot) | không đo live |
| Tiền xử lý (resize/normalize/pad) | 52,2 ms |
| Suy luận ONNX (warm) | 1.978,4 ms |
| `predict()` gồm tiền xử lý + suy luận | 2.182,6 ms |
| `forbidden_mask()` gồm predict + dilate + UI | 3.902,4 ms (dao động cao) |
| Tâm hình học (`_mask_center`) | 4,0 ms |
| Sinh ring ONNX (`_onnx_ring`) | 97,0 ms |
| `deploy_ring()` tổng (2 lần đo/ảnh) | 1.899–2.703 ms |
| Lập kế hoạch 6 thẻ × 20 tap | 0,5–0,7 ms |

Kết luận hiệu năng: chi phí mới thêm (kiểm tra + khử trùng lặp + tâm hình học) ở mức mili-giây,
không đáng kể so với suy luận ONNX. Không có suy luận lặp lại trong một trận.

## 10. Kiểm thử offline

Thêm `tests/test_attack_engine.py` (12 test, không cần emulator/model):

- Biên màn hình, lề, mask cấm; khử trùng lặp ổn định.
- ONNX được chọn khi đủ 24 điểm hợp lệ; số raw/validated/rejected và nguồn log chính xác.
- Fallback đúng thứ tự red line → outer edges; nguồn rỗng trả `[]` và log lý do.
- Model tắt không gọi `forbidden_mask`, xoá mask/class cũ.
- Tâm hình học chọn blob lớp 1 lớn nhất.
- `_spread` tất định theo seed, anchor cách đều từ offset chung.
- Jitter rơi vùng cấm quay về điểm ring và được đếm `corrected`.
- Ring rỗng không crash; `_nearest` chọn đúng anchor.

Kết quả:

- `python -m unittest discover -s tests -t .`: **181 test OK**.
- `validate.bat`: **ALL CHECKS PASSED** (audit, test, benchmark, smoke).
- Audit: không có vi phạm blocking mới; chỉ một cảnh báo `info` về block trùng lặp trong
  `run_attack` (không chặn build).

Kiểm tra toạ độ offline trên 3 ảnh thật đã lưu:

| Ảnh | Ring | Trùng lặp | Ngoài biên/vùng cấm | Nguồn | Origin |
|---|---:|---:|---:|---|---|
| `battle_timeout_2026-12-08_10-10-22.png` | 93 | 0 | 0 | `deploy_zone.onnx` | tâm hình học (440,5; 329,6) |
| `end_battle_dialog_09-21-05.png` | 96 | 0 | 0 | `deploy_zone.onnx` | tâm hình học (417,1; 347,2) |
| `screenshot_2026-12-09_19-15-07.png` | 32 | 0 | 0 | `deploy_zone.onnx` | TH (430, 366) |

## 11. Kết quả trên emulator/game thật

**NOT TESTED.** Không có phiên emulator + tài khoản thật nào được dùng để đánh trận trong lần
kiểm tra này. Các ảnh dùng để đo là ảnh chụp có sẵn; không có xác nhận quân đáp, không có kết quả
sao/loot live. Vì vậy báo cáo không đưa ra tuyên bố "đã chạy thật" hay "nhanh hơn khi chơi thật".

## 12. Rủi ro và giới hạn

- Ring ONNX vẫn phụ thuộc chất lượng model; ảnh mờ/UI che khuất có thể cho ring ít điểm. Fallback
  red line/outer edges là lưới an toàn, không đảm bảo tối ưu chiến thuật.
- Tâm hình học lấy blob lớp 1 lớn nhất; nếu model nhận nhầm một vùng lớn không phải base, origin
  có thể lệch. Caller vẫn truyền TH và code chọn phương án nhiều điểm hợp lệ hơn.
- Chưa có xác nhận sau tap; ảnh waves chỉ là tap đã gửi.
- `sweep_leftover_troops` vẫn dùng cạnh tĩnh như trước (ngoài phạm vi thay đổi), nên không được
  hưởng lợi từ mask ONNX.
- Số đo hiệu năng dao động mạnh giữa các lần chạy; không dùng để so sánh phiên bản.
- Chưa kiểm tra trên Town Hall lệch tâm thật; test dùng mask tổng hợp và ảnh lưu.

## 13. Tệp thay đổi và số liệu dòng

| Tệp | Trước | Sau | Thay đổi |
|---|---:|---:|---:|
| `source/attack/deploy_zone.py` | 247 | 329 | +82 |
| `source/attack/alltroops.py` | 320 | 355 | +35 |
| `tests/test_attack_engine.py` | 0 | 141 | +141 (mới) |

Toàn bộ `source/`: 98 tệp, 29.394 → 29.511 dòng (+117); 1.279 → 1.286 hàm (+7); 55 class (không
đổi). `source/attack/`: 12 tệp, 2.892 → 3.009 dòng (+117). Không thêm dependency, không thêm
class mới.

Phần bị thay thế: thân `deploy_ring()` cũ (chọn nguồn đầu tiên, không kiểm tra) và thân
`_spread()` cũ (offset ngẫu nhiên riêng từng thẻ, jitter chỉ kiểm tra mask). Không xoá module hay
tính năng nào.

## 14. Git, bảo mật và kết luận

- Nhánh: `lvmai/attack-engine`, tạo từ `3fca2ba` (`test: phase 5 local runtime validation`).
- Commit: `feat(attack): improve safe and coordinated troop deployment`.
- Chỉ stage: `source/attack/deploy_zone.py`, `source/attack/alltroops.py`,
  `tests/test_attack_engine.py`, `reports/ATTACK_ENGINE_V1.0.md`.
- Model riêng tư `runtime/models/deploy_zone.onnx` (77.503.850 byte) **không được stage/commit**;
  `.gitignore` xác nhận `deploy_zone.onnx` bị ignore và `git ls-files` không có tệp này.
- Không đụng các thay đổi Phase 5 đang dở trong working tree; chúng không nằm trong commit này.
- Không force push. Kết quả push thực tế được báo riêng sau khi chạy.

Kết luận: V1.0 giải quyết đúng ba điểm yếu của engine cũ (toạ độ không được hậu kiểm, nhóm quân
không chia sẻ kế hoạch, trạng thái ONNX cũ rò rỉ) với thay đổi nhỏ, không thêm dependency, không
đổi chiến thuật CSV hay chính sách spell. Phần chưa kiểm chứng là hành vi trong trận thật, được
ghi nhận là **NOT TESTED** thay vì suy đoán.
