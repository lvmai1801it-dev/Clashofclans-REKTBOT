# ATTACK ENGINE — SINGLE-SIDE RANDOM SPAM V1.2

Phạm vi: `source/attack/alltroops.py`, `tests/test_attack_engine.py`.
`source/attack/deploy_zone.py`, model `deploy_zone.onnx` và pipeline nhận diện **không bị sửa**.

## 1. Nguyên nhân quân tập trung ở hai góc

Ba nguyên nhân, tất cả nằm trong cách chọn điểm thả (`_spread` / `_anchors` cũ):

1. `_anchors` lấy mẫu chỉ số **bao gồm hai đầu mút**: `points[round(i * last / (spots - 1))]`.
   Với 2 hoặc 3 điểm thả, hai điểm đầu/cuối danh sách chính là hai góc của cạnh — nên mọi đợt
   đều rót quân vào đúng hai góc đó.
2. Mỗi card khởi động lại từ chỉ số 0 và kết thúc ở chỉ số cuối. Cùng một tập neo cho mọi loại
   quân ⇒ 5 card × 3 quân = 15 tap dồn vào 2 góc, trong khi các điểm giữa cạnh không được dùng.
3. Danh sách điểm của cạnh được sắp theo `sorted((x, y))` (thứ tự từ điển), không theo vị trí
   dọc cạnh. Khi mật độ điểm không đều (ONNX ring dày ở đoạn này, thưa ở đoạn khác), lấy mẫu
   theo chỉ số không còn tương ứng phân bố đều theo chiều dài cạnh.

## 2. Logic trước → sau

| Hàm | Trước | Sau |
|---|---|---|
| `_select_side` | sắp `sorted(points)` (từ điển theo x) | sắp theo góc `atan2(y-cy, x-cx)` → đúng thứ tự dọc cạnh |
| `_spread(points, count)` | `spots = ceil(count/3)`, chia dư dồn vào các neo đầu, neo đầu/cuối = góc | `spots = min(len(points), count)`, phát round-robin qua các neo đều |
| `_anchors(points, spots)` | `points[round(i*last/(spots-1))]` — luôn có 2 đầu mút | tâm khe: `int((i+0.5)*n/spots + phase) % n` |
| `run_attack` | mỗi card gọi `_spread` độc lập | thêm `lane` (con trỏ khe) + `reverse` (chiều thả, chọn 1 lần/trận) |

Không đổi: chọn cạnh 1 lần/trận (vẫn `random.choice` trên 4 cạnh NW/NE/SE/SW), siege + heroes
vẫn thả trên điểm gần Town Hall nhất **thuộc cạnh đã chọn**, spell không đụng tới.

## 3. Phương pháp phân bổ (Even Distribution)

**Slot-centre uniform sampling trên các điểm ONNX hợp lệ của cạnh đã chọn.**

- Cạnh được sắp theo góc quanh tâm base ⇒ chỉ số ≈ vị trí dọc cạnh; ring ONNX sinh theo 96 tia
  cách đều góc nên lấy mẫu theo chỉ số ≈ lấy mẫu đều theo chiều dài cung (arc-length).
- `spots = min(len(points), count)`: mỗi khe nhận tối đa `ceil(count/spots)` quân, phát
  round-robin ⇒ lệch giữa các điểm tối đa 1 tap.
- Neo là **tâm khe**, không phải đầu khe ⇒ không bao giờ mặc định nhắm hai góc; 1 quân rơi gần
  giữa cạnh; `count == len(points)` dùng mỗi điểm đúng một lần.
- `lane`: sau mỗi card, pha dịch nửa khe ⇒ card sau lấp vào khe trống card trước để lại. Không
  còn chuyện mọi loại quân dùng lại đúng một tập neo.
- `reverse`: chọn 1 lần mỗi trận, đảo chiều thả dọc cạnh (đầu→cuối hoặc cuối→đầu).

Không sinh toạ độ mới: mọi tap là phần tử của `points` (tập con đã validate của ONNX ring).

## 4. Bảo toàn ONNX deploy points

- `deploy_zone.deploy_ring()` / `forbidden_mask()` / `predict()` / `_onnx_ring()` **không sửa một
  dòng nào**; `MIN_RING_POINTS`, `SAFETY_PX`, threshold, model, red-line: nguyên vẹn.
- `_select_side` vẫn lọc `is_safe_point(point, shape, mask)` trên mask ONNX trước khi phân nhóm.
- Không có fallback sang toàn bộ ring / toạ độ cố định / multi-side: nếu không có cạnh nào ≥ 2
  điểm hợp lệ thì `points == []` và `run_attack` log `no valid ONNX side; deployment skipped`
  rồi trả về như cũ.

## 5. Debug overlay

`_draw_waves_debug` (ảnh `..._waves.png`) giờ vẽ đúng dữ liệu thực tế:

| Màu | Ý nghĩa |
|---|---|
| Xám | toàn bộ ring ONNX (điểm thuộc cạnh không dùng) |
| Xanh lá | điểm hợp lệ thuộc cạnh được chọn |
| Xanh dương | điểm **thực tế đã tap**, khoanh tròn + số thứ tự deploy + `xN` (số quân tại điểm) |
| Magenta | tâm base (như cũ) |

Header ảnh: `side`, `ring`, `side points`, `used`, `taps`. Ảnh `..._zone.png` và
`..._classes.png` giữ nguyên.

Kiểm chứng offline trên ring hình thoi 96 điểm (thật `_onnx_ring` + `is_safe_point`, không có
model): cạnh NW 23 điểm, có 22 điểm được dùng, 38 tap, nhãn 1…19 + `x2/x3` khớp toạ độ tap.

## 6. Logging thêm

```
[ALLTROOPS] distribution: side=NW ring=96 side_points=23 used=22 taps=38 order=[(x,y)x3, ...]
```

Chỉ 1 dòng/trận (12 mục đầu, có `, ...` nếu dài hơn). Không log từng vòng lặp, không dữ liệu
tài khoản.

## 7. Regression tests

`tests/test_attack_engine.py`: 25 test (16 mới), tổng suite **231 test OK**.

| Yêu cầu | Test |
|---|---|
| 24 điểm / 1 quân | `test_one_troop_lands_on_the_middle_of_the_side` |
| 24 / 6, 10, 24 | `test_points_are_spread_over_the_whole_side` |
| 24 / 24, 24 / 60 | `test_more_troops_than_points_uses_every_point_evenly` |
| không chạm 2 góc khi ít quân | `test_small_stacks_never_start_or_end_on_the_two_corners` |
| nhiều loại troop | `test_lane_cursor_makes_the_next_card_fill_the_gaps` + `RunAttackIntegrationTest` |
| khoảng cách không đều / thiếu giữa cạnh | `test_uneven_spacing_and_a_hole_in_the_middle_still_spread` |
| cạnh ít điểm | `test_a_side_with_few_points_still_deploys_on_them` |
| không có cạnh hợp lệ | `test_no_side_with_one_point_is_ever_selected`, `test_no_valid_side_and_fallback_source_never_deploy` |
| toạ độ trùng | `test_select_side_dedupes_points_along_the_side` |
| chỉ một cạnh/trận | `test_each_battle_selects_once_and_all_waves_keep_that_side` (giữ nguyên) |
| toạ độ ⊆ điểm ONNX | mọi test trên + `test_spread_only_returns_points_from_the_given_side` |
| overlay đúng tap thật | `test_waves_overlay_draws_the_points_that_were_really_tapped` |

Test cũ `test_spread_uses_multiple_exact_points_in_side_order` đã **bị thay** (có ghi lý do
trong docstring class): nó khoá chính hành vi lỗi "chia 4/3/3 vào đầu–giữa–cuối cạnh".

## 8. Runtime validation

- `validate.bat` → **exit 0**, `ALL CHECKS PASSED`
  - `tools/audit.py` → exit 0, `no new or worsened blocking violations vs baseline` (2 WARN
    line-count ở `main.py`/`form_window.py` là nợ có sẵn).
  - `unittest discover` → **231 test, OK**.
  - `benchmarks/bench.py` → verdict `NO_BASELINE` / `INCONCLUSIVE` (không tuyên bố nhanh/chậm).
  - `tools/ci_smoke.py` → form dựng được, 21 module import OK.
- `validate_runtime.bat` → **exit 0**, `RUNTIME VALIDATION PASSED_WITH_WARNING`
  - 28/28 scenario GUI thật + BotWorker thật + ADB stub: `ok:true`, không rò thread.
  - WARNING = lỗi native teardown đã biết sau `app.quit()` (`0xC0000005`), report ghi trước
    khi crash — không phải PASS im lặng, không tính là lỗi của thay đổi này.
  - Tier ADB thật (read-only): `PASSED`, frame 860x732, screencap median ~1195 ms.
- Không chạy vòng farm thật trên tài khoản thật; không tap/không đổi setting/profile.

## 9. Benchmark phần thay đổi

| Hạng mục | Số liệu |
|---|---|
| `_spread` (60 quân / cạnh 23 điểm) | median **16.3 µs**, p95 **35.7 µs**, n=2000 |
| ONNX inference (không đổi) | median **2175.7 ms**, n=3, frame 860x732 read-only; spread 49% ⇒ chỉ tham khảo |

Inference không bị thêm lần gọi nào: vẫn đúng 1 `deploy_ring()` mỗi trận. Chi phí mới nằm ở
dưới 0.02 ms — không thể hiện được trên đồng hồ đo end-to-end, nên không có tuyên bố tăng tốc.

## 10. Remaining risks

- Ring ONNX có thể chỉ trả về **1 điểm** cho một cạnh (base sát mép/che khuất): cạnh đó bị loại
  (ngưỡng ≥ 2 như cũ); nếu mọi cạnh đều vậy → bỏ trận như trước, không fallback.
- `lane`/`reverse` là nhiễu cục bộ mỗi trận (không seed) ⇒ kết quả test kiểm tra tính chất phân
  bố, không kiểm tra toạ độ cố định; đây là chủ ý.
- Nhãn số thứ tự trên ảnh debug có thể chồng nhau khi cạnh có >20 điểm thật sát nhau; số liệu
  trong header vẫn đọc được. Ảnh `..._waves.png` chỉ là công cụ chẩn đoán.
- Thứ tự tap trong một batch giờ là sweep lặp dọc cạnh (round-robin) thay vì nhóm tại từng
  neo; nếu game có giới hạn tốc độ thả, tổng số tap không đổi nên không tệ hơn trước.

## 11. Exit codes

| Lệnh | Exit |
|---|---|
| `tools/audit.py` | 0 |
| `python -m unittest discover -s tests -t .` | 0 (231 OK) |
| `benchmarks/bench.py` | 0 |
| `tools/ci_smoke.py` | 0 |
| `validate.bat` | 0 |
| `validate_runtime.bat` | 0 (PASSED_WITH_WARNING, teardown đã biết) |
| `git diff --check` | 0 |
