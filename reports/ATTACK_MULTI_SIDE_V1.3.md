# ATTACK ENGINE — CONFIGURABLE MULTI-SIDE EVEN SPAM V1.3

Phạm vi: `source/attack/alltroops.py`, `source/defaults.py`, `source/crb/settings_catalog.py`,
`source/crb/form_window.py`, `source/crb/translations_vi_smart.py`, `tests/test_attack_engine.py`.
`source/attack/deploy_zone.py` + `models/deploy_zone.onnx` + pipeline nhận diện **không sửa**.

## 1. Nguyên nhân quân tập trung ở hai góc

Hai nguyên nhân gốc (V1.2 đã sửa, V1.3 giữ nguyên cách sửa và mở rộng sang nhiều cạnh):

1. `_anchors` cũ lấy mẫu chỉ số **bao gồm hai đầu mút** (`points[round(i*last/(spots-1))]`) nên
   mọi đợt đều rót vào hai góc của cạnh, và mỗi card khởi động lại từ chỉ số 0 nên các loại quân
   dùng lại đúng một tập neo.
2. Danh sách điểm của cạnh được sắp theo từ điển `(x, y)` thay vì theo vị trí dọc cạnh.

V1.3 không thể tái phát vì: cạnh được sắp theo góc (`atan2`) và mỗi cạnh dùng **slot-centre
sampling** (tâm khe) qua `_spread`; `_split` chỉ chia **số quân**, không bao giờ chọn điểm.

## 2. GUI / config

| Hạng mục | Thay đổi |
|---|---|
| Vị trí | Attack → Strategy fine tuning → Attack strategy, ngay dưới `ONNX red line` |
| Nhãn | `Attack directions` (VI: "Số hướng tấn công") |
| Lựa chọn | `1 Direction (Random)`, `2 Directions (Random)`, `3 Directions (Random)`, `All Directions` |
| Mặc định | 1 Direction (Random) |
| Config key | `ATTACK_DIRECTIONS` (int, 1..4) — trùng convention `HERO_TAP_DELAY_*`, `AIR_TROOP_WIDTH_*` |
| Nguồn default | `source/defaults.py` → `config_manager.PROFILE_KEYS` tự seed cho global + mọi profile |
| Save / Apply to all | dùng `SettingsStore.set` + `save_to_all_profiles` có sẵn (profile scope, không phải global) |
| Lock settings while running | tự động: combo nằm trong `self.controls`, `_set_running` khoá theo `lock_check` |
| Chiến thuật khác | key chỉ được `attack.alltroops.run_attack` đọc; CSV/dragon/edragon/lootmax không đụng tới |

Config cũ thiếu key → `_ensure_profile_defaults` điền `1` (đã kiểm chứng bằng test + chạy thật
với config đã xoá key). Giá trị ngoài 1..4 (config sửa tay) được `_directions()` clamp — biên tin
cậy nằm ở engine, không ở GUI.

i18n: thêm 5 chuỗi vào `translations_vi_smart.py` (nhãn + 4 lựa chọn); thiếu bản dịch vẫn fallback
tiếng Anh theo cơ chế `crb.i18n`.

## 3. Chọn số cạnh (side selection)

```python
_sides(ring, center, shape, mask)          # {side: points sorted theo atan2}, loại cạnh < 2 điểm
_select_sides(ring, center, shape, mask, k)  # random.sample(eligible, min(k, len(eligible)))
_directions(config)                        # ATTACK_DIRECTIONS clamp 1..4, thiếu key → 1
```

- Random **một lần/trận**, `random.sample` ⇒ không trùng cạnh; giữ nguyên trong mọi wave.
- `K > số cạnh hợp lệ` → dùng các cạnh hợp lệ còn lại, log
  `only N of K requested sides are valid; using those`.
- Không có cạnh hợp lệ → `points == []` → `no valid ONNX side; deployment skipped` (flow cũ).
- Fallback ring (red line / outer edges, tức không phải ONNX) → không bao giờ deploy, như V1.2.

## 4. Chia quân giữa các cạnh (Stage A)

`_split(N, sides, offset)` = `divmod(N, S)`, phần dư phát từ `offset` và offset **tăng 1 mỗi card**
để luân phiên cạnh nhận quân dư (tránh lệch tổng quân giữa các loại troop).

| N | S | Kết quả |
|---|---|---|
| 60 | 1..4 | 60 / 30·30 / 20·20·20 / 15·15·15·15 |
| 10 | 3 | 4·3·3 |
| 2 | 3 | 1·1·0 (không nhân bản, không tap dư) |
| 0 | 3 | 0·0·0 |
| 300 | 4 | 75·75·75·75 |

Bất biến: `sum == N`, `max - min <= 1`.

## 5. Rải quân dọc mỗi cạnh (Stage B)

Không đổi thuật toán V1.2 (`_spread`/`_anchors`), chỉ gọi **một lần cho mỗi cạnh** với số quân
`c` của cạnh đó:

- sắp điểm theo góc quanh tâm base ⇒ thứ tự dọc cạnh;
- `spots = min(len(points), c)`, neo là **tâm khe** ⇒ 1 quân → gần giữa cạnh, không bao giờ mặc
  định hai góc; `c == M` → mỗi điểm một lần; `c > M` → mọi điểm dùng, lệch tối đa 1 tap;
- `lanes[name]` (con trỏ khe riêng từng cạnh) dịch nửa khe sau mỗi card ⇒ card sau lấp khe trống;
- `reverse` chọn 1 lần/trận, đảo chiều thả trên mọi cạnh;
- điểm trùng bị loại ở `_sides` (`dict.fromkeys`), khoảng cách không đều/khuyết giữa cạnh không
  làm mất tính đều (đã có test).

## 6. Giữ nguyên ONNX points

Không sửa `deploy_zone.py`, model, threshold, `SAFETY_PX`, `MIN_RING_POINTS`, red-line. Mọi tap vẫn
là phần tử của `_sides()` output, tức tập con đã validate `is_safe_point(point, shape, mask)` của
ring ONNX. Không sinh toạ độ, không nội suy, không dùng hình thoi cố định.

## 7. Troop count

- Dùng `read_battle_snapshot` (OCR có sẵn) — không thêm OCR, không hardcode.
- `count == 0` hoặc OCR fail → **không** coi là hết quân: `_cards` dùng `DEFAULT_TAPS_PER_CARD`
  và log lý do `troop count unreadable, using 4`.
- Cơ chế kiểm tra quân còn lại (`_deploy_hidden_troops`) giữ nguyên, nay đi qua cùng `spread`
  nên không thể bỏ qua cạnh đã chọn.

## 8. Thứ tự deploy (không đổi)

Wave 1 siege (điểm gần core nhất trong các cạnh chọn) → tanks/wall breakers → Wave 2 healer + army
+ troop/event ẩn sau thanh bar → Wave 3 heroes (2 điểm gần core nhất, mỗi hero 1 tap) + ability
re-tap. Spell không bị dùng. Hero delay giữ nguyên.

## 9. Debug overlay

`..._waves.png` (một ảnh, tái dùng overlay cũ):

- xám = ring ONNX không được chọn, xanh lá = điểm của các cạnh được chọn, magenta = tâm base;
- xanh dương = **toạ độ đã thực hiện tap** (khoanh tròn + số thứ tự tap + `xN` = số tap tại điểm);
- 4 dòng header: `directions effective/requested | sides | ring`,
  `points/side {...}`, `troops/side {...}`, `planned taps {P} | taps sent {T} | points tapped {U}`.

`planned` = số tap đã lên kế hoạch trước khi deploy; `taps sent` = số tap đã gửi thực tế. Hai số
này chỉ bằng nhau khi không có ngoại lệ giữa chừng — overlay **không** đánh đồng tap với số quân
đã được game xác nhận (không có bằng chứng xác nhận nào).

Ảnh kiểm chứng (sinh offline, không ghi vào `runtime/logs` của người dùng):

- `%TEMP%\opencode\v13\waves_dir1.png` … `waves_dir4.png`
- Ring hình thoi dựng qua `_onnx_ring`/`is_safe_point` thật (96 điểm, 23 điểm/cạnh); 38 quân:
  `dirs=1 → NW 38`, `dirs=2 → SW/SE 19·19`, `dirs=3 → NE/SE/NW 13·12·13`,
  `dirs=4 → SE/NW/SW/NE 10·10·9·9`. Mọi toạ độ thuộc cạnh đã chọn.

## 10. Test results

`tests/test_attack_engine.py`: **36 test** (16 test mới cho V1.3), toàn suite **242 test OK**.

| Yêu cầu | Test |
|---|---|
| Đúng K cạnh, không trùng, K=1..4 | `test_select_sides_returns_the_requested_number_of_distinct_sides`, `test_all_directions_uses_every_valid_side` |
| Ít cạnh hợp lệ hơn K | `test_fewer_valid_sides_than_requested_uses_the_valid_ones`, `test_requested_directions_capped_by_the_valid_sides` |
| Không có cạnh hợp lệ | `test_no_valid_side_selects_nothing`, `test_no_valid_side_and_fallback_source_never_deploy` |
| Chia đều + không mất/không thêm quân (0,1,2,10,48,60,300) | `test_split_is_balanced_and_keeps_every_troop` |
| Luân phiên phần dư | `test_split_rotates_which_side_gets_the_leftover_troop` |
| Config cũ / clamp / giá trị rác | `test_directions_clamps_and_defaults_from_old_configs` |
| Cạnh giữ nguyên cả trận, mọi wave dùng chung | `test_each_battle_selects_sides_once_and_all_waves_keep_them` |
| 2 hướng: mỗi card chia 2/2, không lọt cạnh thứ 3 | `test_two_directions_split_every_card_between_the_two_sides` |
| Unknown count vẫn trải cả 2 cạnh | `test_unknown_troop_count_still_deploys_on_every_selected_side` |
| Overlay/3 ảnh debug | `test_debug_overlay_is_written_with_the_battle_headers`, `test_waves_overlay_draws_the_points_that_were_really_tapped` |
| Trải đều dọc cạnh, không hai góc (24 điểm / 1·6·10·24·60 quân) | nhóm `AllTroopsDistributionTest` (giữ nguyên từ V1.2) |

Locale mặc định VI: nhãn combo đã dịch; test GUI/build không phụ thuộc chuỗi.

## 11. Runtime results

- `validate.bat` → **exit 0**, `ALL CHECKS PASSED`: audit 0 vi phạm blocking mới, 242 test OK,
  benchmark `NO_BASELINE`/`INCONCLUSIVE` (không tuyên bố nhanh/chậm), smoke form OK.
- `validate_runtime.bat` → **exit 0**, `RUNTIME VALIDATION PASSED` (harness exit 0, teardown sạch;
  mọi scenario GUI + BotWorker + ADB stub `ok:true`; ADB tier read-only chạy trên frame 860x732).
- Kiểm tra GUI off-screen (thư mục tạm `APP_LAUNCH_DIR`): combo có đúng 4 mục, data `[1,2,3,4]`,
  mặc định `1`, bị khoá khi `Lock settings while running`, config cũ thiếu key → `1`,
  `set(3)` đọc lại đúng `3` (int).
- Không chạy farm thật / không tap vào tài khoản thật.

## 12. Performance

| Hạng mục | Số liệu |
|---|---|
| `_split` + `_spread` (300 quân / 4 cạnh, 75/cạnh) | median **32.6 µs**, p95 **71.4 µs**, n=2000 |
| ONNX inference (không đổi, 1 lần/trận) | median **2374.5 ms**, n=3, frame read-only 860x732 |

Không thêm lần inference, không OCR mới, không thread mới; `_sides()` được gọi đúng một lần/trận.

## 13. Remaining risks

- Cạnh ONNX chỉ có 1 điểm vẫn bị loại (ngưỡng ≥ 2 như V1.2). Nếu mọi cạnh đều vậy → bỏ trận như
  cũ, không fallback toạ độ cố định.
- `K > S` chỉ log, không cảnh báo trên GUI; người dùng thấy `sides=` trong log/overlay.
- `random.sample` không seed ⇒ mỗi trận một bộ cạnh khác nhau (chủ ý); test kiểm tra tính chất,
  không kiểm tra cặp cạnh cố định.
- Config sửa tay với `ATTACK_DIRECTIONS` ngoài 1..4: engine dùng giá trị clamp (1 hoặc 4) trong khi
  combo hiển thị mục đầu tiên. Giá trị do GUI sinh ra luôn hợp lệ.
- Nhãn số thứ tự tap trên ảnh debug có thể chồng nhau khi một cạnh có >20 điểm rất sát nhau.
- Số liệu "troops/side" là **kế hoạch**; game không xác nhận số quân đã nhận, nên chỉ "taps sent"
  là bằng chứng thao tác.

## 14. Exit codes

| Lệnh | Exit |
|---|---|
| `tests.test_attack_engine` (36 test) | 0 |
| `python -m unittest discover -s tests -t .` (242 test) | 0 |
| `tools/audit.py` | 0 |
| `benchmarks/bench.py` | 0 |
| `tools/ci_smoke.py` | 0 |
| `validate.bat` | 0 |
| `validate_runtime.bat` | 0 (`RUNTIME VALIDATION PASSED`) |
| `git diff --check` | 0 với `-c core.whitespace=cr-at-eol` (xem ghi chú) |

Ghi chú `git diff --check`: `source/crb/settings_catalog.py` là file **duy nhất** trong `source/`
được lưu trong Git với CRLF (`git ls-files --eol` → `i/crlf`), phần còn lại là `i/lf`. Vì vậy mọi
thay đổi trên file này bị báo "trailing whitespace" thuần do `\r` cuối dòng có sẵn từ trước. Đã
kiểm tra: 0 dòng thêm vào có space/tab thật ở cuối; chạy `git -c core.whitespace=cr-at-eol diff
--check` → exit 0. Không đổi line-ending toàn file để tránh diff 600 dòng ngoài phạm vi nhiệm vụ.
