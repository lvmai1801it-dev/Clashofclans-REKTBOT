# Refactor Phase 2 — Dọn trùng lặp và nợ kỹ thuật

Ngày: 2026-12-09. Phạm vi: `source/` (+ `tools/audit.py`, `tests/`). Không commit, không push.

## 1. Tóm tắt

| Chỉ số | Trước | Sau | Chênh |
|---|---|---|---|
| File nguồn (`source/**/*.py`) | 99 | 98 | −1 |
| Dòng nguồn | 29.862 | 29.333 | −529 |
| Symbol (class + hàm) | 1.286 | 1.256 | −30 |
| Hàm cấp module/method | 1.231 | 1.201 | −30 |
| Import không dùng | 59 | 4 | −55 |
| Hàm không được tham chiếu (dead) | 32 | 7 | −25 |
| Cặp trùng khít (nhóm) | 5 | 2 | −3 |
| Cặp đổi tên (nhóm) | 3 | 3 | 0 |
| Cặp gần giống | 36 | 12 | −24 |
| Vi phạm kiến trúc mới | — | 0 | 0 |
| Test (`unittest`) | 55 | 75 | +20 |
| Vòng import / import ngược tầng | 0 / 0 | 0 / 0 | 0 |

`validate.bat`: **ALL CHECKS PASSED** (audit → 75 test → benchmark → smoke).

## 2. Batch 1 — import không dùng (59 → 4)

Xoá 55 import ở 18 file. Mỗi tên được kiểm bằng đếm token AST + quét toàn repo
(`rg`, `getattr`, chuỗi, `__all__`) trước khi xoá, không tin riêng báo cáo tĩnh.

Giữ lại 4, có lý do cụ thể:

| File | Tên | Lý do giữ |
|---|---|---|
| `source/attack/deploy_zone.py:61` | `onnxruntime` | Dò khả năng có tính năng trong `try/except`; xoá là đổi hành vi |
| `source/attack/geometry.py:5` | `FOUR_SIDES` | Re-export; 7 module import từ đây |
| `source/crb/icons.py:2` | `QSize` | Có trong `__all__` |
| `source/crb/schema.py:6` | `STRATEGY_HELP` | Có trong `__all__` |

## 3. Batch 2 — trùng khít

### 3.1 `_adb_candidates` / `_resolve_adb_path` (adb.py + startup.py)

Hai bản sao byte-identical (4 khối) gộp về `source/utils/runtime_paths.py` (tầng 0, đã được cả
hai module import). `adb.py` và `startup.py` import lại dưới tên cũ nên `adb._resolve_adb_path`
(vẫn được `tools/ci_smoke.py` gọi) và `_require_adb_path` giữ nguyên. Hai wrapper
`_require_adb_path` vẫn tách riêng vì prefix lỗi khác nhau (`[ADB]` / `[STARTUP]`).
Thứ tự tìm adb (bundled → PATH → bản rời) không đổi, được khoá bằng 5 test mới.

### 3.2 `_wait` (builder_base + capital + ranked)

Ba bản sao byte-identical → `utils.wait_until(cond, seconds, step=1.0)` ở `source/utils/__init__.py`
(tầng 0). Hành vi giữ nguyên: gọi `cond()` lần cuối sau khi hết hạn. Ba module import
`from utils import wait_until as _wait` nên không phải sửa nơi gọi. 3 test mới khoá hành vi
(đúng ngay / sai sau timeout / polling dừng đúng lúc).

## 4. Batch 3 — gần giống

### 4.1 `cost_region_from_*` (walls.py)

Ba hàm chỉ khác offset. Gom thân chung thành `_cost_check_region(button, x_offset, y_offset)`;
ba hàm public giữ nguyên tên/chữ ký (không phá API). 2 test mới khoá toạ độ hộp giá.

### 4.2 `find_treasure_hunt` / `find_treasure_chest` (vision.py)

Hai hàm chép cùng thuật toán template, khác mỗi key và câu log. Thay bằng
`B.match_template(B.grab(), '<key>')` — cùng ngưỡng 0.85, cùng trả về tâm khớp.
Khác biệt duy nhất: dùng chung fallback `cc_request_templates` của `match_template` và câu log
debug (chỉ in khi `VISION_DEBUG`). Không đổi kết quả trả về.

### 4.3 `due()` (5 module + builder_base)

Sáu bản `return bool(cfg.get('KEY', False)) and time.time() >= _state[...]` gộp thành
`utils.feature_due(cfg, key, next_run)`. Mỗi module giữ hàm `due(cfg)` riêng (nơi gọi không đổi).
`war`, `donate`, `supertroop`, `upgrades` **giữ nguyên** vì có điều kiện phụ khác nhau
(`attacks_done`, `_wanted`, `next_run` dạng dict). Hiệu quả rõ nhất: cặp gần giống 36 → 12.
3 test mới cho `feature_due`.

## 5. Batch 4 — dead code (32 → 7)

Đã xoá 23 hàm + 4 hàm "chết theo" (chỉ được gọi bởi hàm vừa xoá) và 1 module rỗng:

- `actions.py`: `open_home_menu`, `click_army_bar`
- `adb.py`: `get_device_addr`, `tap_small`
- `attack/attacklogic.py`: `adjacent_side`, `choose_event_troop_side`, `quake_targets`,
  `deploy_quakes`, `deploy_event_troops`
- `attack/threeside_coords.py`: `generate_perimeter_coords`, `line_points`, `interleave_lists`
  → file chỉ còn re-export `THREE_SIDES`; đã xoá file và cho `attacklogic` import thẳng từ
  `attack.geometry` (cùng package, không đổi tầng)
- `crb/theme.py`: `apply_palette`, `base_font`, `stylesheet`, `display_family` (bản dựng
  theme cũ không còn nơi gọi; UI hiện đặt stylesheet inline) + bỏ `QFont/QColor/QPalette`
- `pixel_checks.py`: `_rgb`
- `smart/events.py`: `latest_html`; `smart/farm.py`: `stop_all`
- `storage_checks.py`: `is_bb_full_now`
- `ui2_zoom.py`: `swipe_ui2`, `drag_ui2`
- `utils/runtime_paths.py`: `cleanup_stale_onefile_tempdirs` + `_running_exe_paths` +
  `_remove_stale_tempdirs` (cụm onefile tempdir không còn entry point)
- `utils/update_checker.py`: `build_window_title`
- `walls.py`: `_wall_name_visible`, `find_wall_adjust_buttons`

Giữ lại 7, lý do:

| Hàm | Lý do |
|---|---|
| `updates/client.report_started` | `runtime/run_bot.py` gọi (audit trước đây bỏ sót thư mục `runtime/`) |
| `crb/widgets.set_reduce_motion` | Cờ `_REDUCE_MOTION['on']` vẫn được đọc ở `widgets.py:56`; đây là hook accessibility chưa nối, không phải code chết chắc chắn |
| `actions.scroll_down`, `scroll_up` | Được mô tả trong `docs/860_COORDINATES.md` |
| `ocr_regions.read_attackbar` | Được mô tả trong `docs/OCR_AND_COORDINATES.md`, `CHANGELOG.md` |
| `pixel_checks.pixel_distance`, `check_all` | Công cụ hiệu chỉnh được mô tả trong docs |
| `storage_checks.is_loot_full_now` | Công cụ kiểm nhanh được mô tả trong docs |

Không xoá hàm chỉ vì "audit bảo chết": các tên trên hoặc còn được gọi từ ngoài `source/`, hoặc
là API đã ghi trong tài liệu (xoá sẽ phải sửa docs — việc riêng, không thuộc batch này).

## 6. Cải tiến harness (`tools/audit.py`)

1. **Baseline sống sót khi dòng dịch** — `baseline_key()` bỏ `:<dòng>` và đuôi metric
   (`(N dòng)`, `(CC=N)`, `(N%)`) trước khi so. Trước đây chỉ cần sửa một file là toàn bộ nợ cũ
   hiện thành "NEW". Đánh đổi: một hàm đã vượt ngưỡng mà phình thêm trong cùng file sẽ không bị
   báo là mới (số đo vẫn in ra trong báo cáo).
2. **Quét `runtime/*.py` khi tìm dead code** — sửa đúng lỗi từng làm `report_started` bị coi là
   chết. Chỉ đọc `runtime/*.py`, không đọc `runtime/Tools/**` (uiautomator2 của bên thứ ba, sẽ
   làm nhiễu mọi tên).
3. **Phân biệt `confirmed` / `documented`** — mỗi hàm chết có thêm `confidence`: `confirmed`
   = không xuất hiện ở bất kỳ file `.py` nào; `documented` = còn được nhắc trong
   `docs/` hoặc `CHANGELOG.md` (có thể là API gọi tay). Báo cáo có cột "Mức" và dòng tổng
   `dead=N (M documented)`.
4. **Đồ thị import tách đúng** (đã kiểm, không phải sửa): vòng import và import ngược tầng chỉ
   tính `info.imports` (cấp module); import trong hàm nằm ở rule riêng `dune.lazy-import`
   (severity `info`), nên late-binding không che vòng import thật.
5. **Giới hạn của phép dò trùng lặp — đã kiểm bằng số liệu**: phép dò chỉ so khớp *toàn hàm*.
   Quét thêm bằng script tạm (cửa sổ 4 câu lệnh liên tiếp, so AST) thấy **124 cặp hàm dùng chung
   khối lệnh giống nhau mà rule hiện tại không báo**, tập trung ở các hàm dựng UI
   `crb/form_window.py` (`_build_cg_cat_page` ↔ `_build_tree_cat_page`: 10 cửa sổ;
   `icons.logo_pixmap` ↔ `icons.pixmap`: 5). Đã ghi chú giới hạn này ngay trong báo cáo audit;
   **chưa** thêm rule vì sẽ tạo ~124 vi phạm mới và cần một đợt quyết định riêng.
6. **"36 cặp" so với "40 cặp due()" trong báo cáo cũ**: con số 36 là dữ liệu máy của rule
   `dune.near-duplicate` (danh sách cặp duy nhất). Câu "40 cặp" là văn xuôi của một lần chạy
   trước, khi ngưỡng/ngữ cảnh khác và bộ đếm đếm cả cặp mà `due` xuất hiện ở hai phía cộng dồn
   theo tên — không phải dữ liệu của rule. Sau đợt này `due` chỉ còn là một hàm mỏng gọi
   `feature_due`, và số cặp gần giống thật là 12.

## 7. Test hồi quy thêm

`tests/test_core_logic.py`: `WallCostRegionTest` (2), `AdbPathTest` (5 — khoá thứ tự
bundled/PATH/bản rời), `WaitUntilTest` (3), `FeatureDueTest` (3).
`tests/test_audit_tool.py`: `BaselineIdentityTest` (3 — dòng dịch vẫn là nợ cũ, hàm khác vẫn là
mới), `DeadCodeClassificationTest` (3 — `report_started` không còn bị coi là chết; mức tin cậy
hợp lệ; tên trong docs được nhận).

Không sửa test cũ để "xanh"; test mới khoá hành vi hiện tại.

## 8. Benchmark (cùng máy, cùng phiên)

Đo A/B bằng cách `git stash` phần `source/tools/tests` rồi chạy lại, `--repeats 5`:

| Bench | Trước (median) | Sau (median) |
|---|---|---|
| `audit-index` | 3633.8 ms | 3367.6 ms |
| `audit-duplicates` | 48.4 ms | 37.4 ms |

Máy dao động mạnh: cùng một bản code cho 2608–3634 ms ở `audit-index` (±40%). Vì vậy chỉ kết
luận **không chậm đi**; không tuyên bố nhanh hơn. Các bench `vision-bar-ratio`,
`cv2-template-match`, `config-io` không chạm vào code đã sửa (đo lại vẫn nằm trong dải nhiễu).

## 9. Kiến trúc và baseline

- Vòng import 0, import ngược tầng 0 trước và sau; không thêm import trong hàm mới.
- `reports/audit_baseline.json` được làm mới sau khi đã trả nợ: chỉ **bớt** mục đã sửa
  (near 36→12, dead 32→7, lazy 183→181), không thêm mục nào để che vi phạm.
  `audit.py` sau đó báo "no new violations vs baseline".

## 10. Rủi ro còn lại

- 12 cặp gần giống còn lại (chủ yếu UI builder trong `crb/form_window.py`) chưa gộp.
- 124 cặp trùng khối bên trong hàm lớn chưa có rule; muốn xử lý phải thêm detector + quyết định
  chấp nhận nợ, việc riêng.
- Các hàm dài/phức tạp (`run_farming`, `main`, `AutoItOcr.read`…) **không** bị tách — đúng phạm vi.
- `due()` ở `war/donate/supertroop/upgrades` giữ nguyên vì logic khác, không phải bỏ sót.
- Dead-code vẫn là suy luận tĩnh: `documented` chỉ nghĩa là "có tên trong docs", docs có thể cũ;
  `set_reduce_motion` là hook accessibility chưa nối — quyết định nối hay xoá thuộc về sản phẩm.
- `find_treasure_*` đổi câu log debug (chỉ khi bật `VISION_DEBUG`) và dùng thêm fallback
  `cc_request_templates`; kết quả nhận diện không đổi.
- Xoá `source/attack/threeside_coords.py`: nếu nhánh khác còn import module này sẽ lỗi ngay khi
  merge — cố ý, vì nó chỉ còn một dòng re-export.

## 11. Trạng thái git

Toàn bộ thay đổi nằm trong working tree, chưa stage/commit/push.
