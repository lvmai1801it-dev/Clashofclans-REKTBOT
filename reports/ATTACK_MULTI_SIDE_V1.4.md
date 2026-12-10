# ATTACK ENGINE — TRUE ARC-LENGTH DISTRIBUTION V1.4

Phạm vi: `source/attack/alltroops.py`, `tests/test_attack_engine.py`.
**Không** đổi GUI, `ATTACK_DIRECTIONS`, `_split()`, side selection, `deploy_zone.py`, model ONNX,
`read_battle_snapshot` (dùng chung với air_dragon/csv_script/lootmax).

Tham chiếu: `f0f92eae4b6139a3c505299559fbaa6383a853af` (V1.3).

## 1. Vấn đề xác minh được

`_anchors` V1.3 chia đều theo **chỉ số điểm**: `int((i + 0.5) * n / spots + phase) % n`.

Ba hệ quả đo được:

1. **Khoảng cách index ≠ khoảng cách thật.** Đoạn ONNX ring có nhiều điểm sát nhau chiếm nhiều tap
   hơn phần chiều dài mà nó thực sự phủ. Fixture thật (ring 96 điểm, cạnh có 13 điểm trong đó 10
   điểm dồn ở 133/300 px): index sampling đặt **5/6 tap vào đoạn dồn điểm**, arc-length đặt 4/6.
2. **`phase` cộng dồn rồi `% n`** có thể đẩy index về 0 hoặc n-1 ⇒ tap rơi vào hai đầu cạnh; và
   `int()` cắt cụt làm hai target trùng một điểm khi phase lẻ.
3. **Một quân + lane đã dịch**: `int(0.5*n + phase) % n` rời xa giữa cạnh (đo được ở V1.3: lane=7
   cho 1 quân vẫn có thể rơi gần mép).

## 2. Cách sửa (Task 1)

```python
_arc_lengths(points)      # tổng khoảng cách luỹ tiến dọc cạnh: [0, d1, d1+d2, ...]
_spread(points, count, lane=None, reverse=False)
_anchors(points, spots, shift=0.0, reverse=False)
```

- Chia chiều dài khả dụng thành `spots = min(len(points), count)` **cửa sổ bằng nhau về độ dài**;
  tâm cửa sổ `((i + 0.5) + shift) * total / spots`.
- Mỗi tâm được phục vụ bởi điểm ONNX **nằm trong cửa sổ** đó (gần tâm nhất); chỉ khi cửa sổ không
  phủ điểm nào mới lấy điểm tự do gần tâm nhất. Không sinh toạ độ, không nội suy, không `%`.
- `shift` chỉ là **±¼ cửa sổ**, đổi dấu theo `lane` (mỗi card tiến 1) ⇒ card sau nhắm lệch một
  phần tư cửa sổ để lấp khe card trước, không bao giờ đẩy tâm ra ngoài `[0, total]`.
- `spots <= 1` ⇒ **bỏ qua `lane`** hoàn toàn: 1 quân luôn ở **giữa cạnh theo khoảng cách thực tế**,
  kể cả khi lane đã chạy nhiều card.
- Mỗi điểm chỉ được chọn một lần trong một card (`free` list) ⇒ không trùng khi `count < len(points)`.
- `count > len(points)`: phát round-robin trên các anchor ⇒ mọi điểm dùng, lệch tối đa 1 tap.
- `reverse` sắp tâm giảm dần ⇒ thả from cuối về đầu, cùng tập điểm.
- Tổng số tap luôn = `count` (`anchors[i % spots]`), `_split()` và selected sides không đổi.

Trường hợp suy biến `total == 0` (mọi điểm cùng một chỗ) quay về chia theo index — không có gì để
đo chiều dài.

## 3. Troop count (Task 2)

| Vấn đề | Trước | Sau |
|---|---|---|
| OCR fail bị coi là hết quân | đã đúng (0 → `DEFAULT_TAPS_PER_CARD`) | giữ nguyên, gom vào `_troop_taps()` |
| `MAX_TAPS_PER_CARD` cắt mất quân | `min(n, 250)` ở `_cards` **và** 2 chỗ trong `_deploy_hidden_troops` | không cắt nữa: **300 quân → 300 tap**; 250 chỉ còn là ngưỡng *log* "looks like an OCR misread" |
| zero vs unknown | không phân biệt được qua snapshot (`read_troop_count` trả `None` → `0`) | giữ `read_battle_snapshot` nguyên vẹn; ghi rõ: game ẩn card hết quân nên `0` **chỉ có thể** là "không đọc được" ⇒ luôn là unknown, không bao giờ là empty |
| quân còn dư | sweep đọc lại bar, thả tiếp | giữ nguyên, nay vẫn đi qua `spread` ⇒ chỉ rơi trên selected sides |

`_troop_taps(name, count)` là chỗ duy nhất quyết định số tap của một card (dùng chung cho wave và
cho card ẩn sau thanh bar), nên không còn hai công thức lệch nhau.

## 4. Tests (Task 3) — 40 test, đo bằng pixel

`tests/test_attack_engine.py` (40 test, +4 so với V1.3), toàn suite **246 test OK**.

Fixture mới: `_clustered_side()` (10 điểm cách 1 px rồi 10 điểm cách 50 px), `_holed_side()` (2 đoạn
200 px, khuyết 200 px giữa), `_gaps()` đo khoảng cách pixel thật.

| Yêu cầu | Test |
|---|---|
| Điểm cách đều | `test_pixel_gaps_stay_even_on_a_regular_side` (6, 10 quân) |
| Dồn dày một đầu | `test_a_dense_stretch_does_not_soak_up_the_taps` |
| Khuyết giữa cạnh | `test_a_hole_in_the_middle_does_not_pull_taps_to_the_ends` |
| 1 quân ở giữa theo độ dài, lane đã dịch | `test_one_troop_lands_at_the_middle_of_the_actual_length` (lane 1, 7, 1234) |
| 1/2/6/10/24/60/300 quân, 1..4 hướng, tổng quân | `test_every_direction_and_count_keeps_every_troop_on_the_chosen_sides` |
| Nhiều card liên tiếp + lane | `test_lane_cursor_makes_consecutive_cards_fill_the_gaps` |
| Không hai góc | `test_small_stacks_never_start_or_end_on_the_two_corners`, `test_pixel_gaps_...` |
| Tập con ONNX ring | `test_spread_only_returns_points_from_the_given_side`, `..._chosen_sides` |
| Không đổi số hướng trong trận | `test_each_battle_selects_sides_once_and_all_waves_keep_them` (V1.3, giữ) |
| 0 vs unknown | `test_unreadable_count_is_unknown_not_empty` (vision stub + `read_battle_snapshot` thật) |
| Không cắt 300 quân | `test_a_large_read_count_is_not_trimmed` |

## 5. Debug overlay trước/sau (Task 4)

Cùng một fixture (ring 96 điểm dựng từ `_onnx_ring`/`is_safe_point` thật, mask hình thoi, 38 quân:
4+18+4+10+2):

| directions | trước (index) | sau (arc-length) |
|---|---|---|
| 1 (NE) | 22 điểm, gap 13–26 px | 21 điểm, gap 13–26 px |
| 2 (NE+NW) | 26 điểm; NE gap 13–67 | 27 điểm; NE gap 13–41 |
| 3 | 30 điểm; NW 7 điểm gap 26–78 | 30 điểm; NW 10 điểm gap 13–59 |
| 4 | 33 điểm; **SW 7 điểm gap 27–101** | 30 điểm; **SW 7 điểm gap 26–78** |

Ring ONNX thật gần như cách đều theo tia nên hai thuật toán cho kết quả sát nhau; khác biệt lộ rõ
trên tập điểm không đều (mục 1) — đó chính là ca cần sửa.

Ảnh (sinh offline, **không** ghi vào `runtime/logs` của người dùng):

- `%TEMP%\opencode\v14\waves_dir{1..4}_{before_index,after_arc}.png` — cùng fixture, cùng thang màu
  (xám = ring không chọn, xanh lá = điểm của cạnh được chọn, xanh dương = toạ độ **đã tap** kèm thứ
  tự và `xN`, magenta = tâm base).
- `%TEMP%\opencode\v14\uneven_{before_index,after_arc}.png` — cạnh 13 điểm dồn một đầu: 6 tap,
  trước 5 tap vào đoạn dồn điểm, sau 4 tap.

Header ảnh ghi `troops/side` (kế hoạch), `taps sent` (đã gửi) và `points tapped` — **không** đánh
đồng số tap với số quân game đã xác nhận; không có bước xác nhận nào trong pipeline.

## 6. Validation

| Lệnh | Kết quả |
|---|---|
| `tests.test_attack_engine` | 40 test, **OK**, exit 0 |
| `python -m unittest discover -s tests -t .` | **246 test OK**, exit 0 |
| `tools/audit.py` | exit 0, `no new or worsened blocking violations vs baseline` |
| `benchmarks/bench.py` (trong validate) | exit 0, `NO_BASELINE` / `INCONCLUSIVE` — không tuyên bố nhanh/chậm |
| `tools/ci_smoke.py` (trong validate) | form dựng được, exit 0 |
| `validate.bat` | **exit 0**, `ALL CHECKS PASSED` |
| `validate_runtime.bat` | **exit 0**, `RUNTIME VALIDATION PASSED_WITH_WARNING` — đúng ca teardown native đã biết `0xC0000005` sau `app.quit()` (`reports/AGENT1_QUALITY_GATE.md`), dữ liệu report đạt |
| `git diff --check` | 0 (xem ghi chú CRLF như V1.3 — 0 dòng có space/tab thật ở cuối) |

Không chạy farm thật, không tap vào tài khoản thật. ONNX inference không đổi: vẫn 1 lần/trận.

## 7. Chi phí

| Hạng mục | Số liệu |
|---|---|
| `_split` + `_spread` (300 quân / 4 cạnh) | median **451 µs**, p95 711 µs, n=2000 (V1.3: 32.6 µs) |
| ONNX inference | không đổi, 1 lần/trận (~2.3 s trên máy này, đo ở V1.3) |

Tăng ~420 µs cho toàn bộ phần chia quân một trận (≈ 9 ms với ~20 lượt gọi) — không đáng kể so với
một trận thật; đổi lại mỗi anchor phải quét cửa sổ của nó. Không thêm dependency, thread hay
inference.

## 8. Remaining risks

- Cửa sổ không có điểm nào (khoảng trống lớn giữa hai cụm điểm) vẫn phải lấy điểm tự do gần nhất ⇒
  tap có thể rơi vào cụm dày nếu cụm đó gần hơn về pixel. Không thể tránh nếu không bịa toạ độ.
- `count < len(points)` chọn điểm **không trùng**; khi số điểm ONNX quá ít so với số quân thì việc
  tái sử dụng điểm là bắt buộc (round-robin).
- `MAX_TAPS_PER_CARD` không còn cắt số tap: nếu OCR đọc sai thành số rất lớn, bot sẽ tap thừa (game
  bỏ qua tap vào chỗ không còn quân) — chậm nhưng không mất quân; sweep đọc lại bar sau đó.
- `read_battle_snapshot` dùng chung, vẫn gộp `None` (OCR fail) và `0` thành `0`; nếu sau này có card
  hợp lệ hiển thị "0" thì giả định "0 = không đọc được" sẽ sai — hiện game ẩn card hết quân.
- Combo GUI vẫn hiển thị mục đầu tiên nếu config bị sửa tay ra ngoài 1..4 (engine clamp) — như V1.3.

## 9. Exit codes

`audit` 0 · `unittest` 0 · `bench` 0 · `ci_smoke` 0 · `validate.bat` 0 · `validate_runtime.bat` 0
(`PASSED_WITH_WARNING`, teardown đã biết) · `git diff --check` 0.
