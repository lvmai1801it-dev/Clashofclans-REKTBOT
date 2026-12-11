# REKTBOT — M2.5 Quality Gate Recovery

**Kết quả:** 8 lỗi audit chặn → **0**. Khôi phục gate bằng refactor giữ nguyên hành vi, không cập nhật baseline. Win32 W5 không còn ghi PASS khi kiểm tra freshness hoặc soak thất bại. Không thực hiện M3.

## Baseline và phạm vi

- HEAD dùng làm đầu vào: `95939cb9c269b5742f2796cea97b30471328f8c0`, nhánh `lvmai/custom-ui-fixes`. Commit trước đó `c424627` làm thay đổi mã; `95939cb` chỉ thêm bốn báo cáo. `52ff090` là trạng thái source trước `c424627`.
- Đã đọc `AGENTS.md` và bốn báo cáo Full Repository Audit. Audit chạy trực tiếp trên HEAD đầu vào (exit **1**) và chạy lại qua `validate.bat` trên checkout chứa đúng các thay đổi M2.5 (exit audit **0**). Không dùng số audit cũ làm kết quả mới.
- Dune: **0 vòng import, 0 phụ thuộc ngược tầng** trước và sau; 104 module, 1.363 → 1.372 symbol. Các nhóm trùng hàm 2 exact / 3 renamed / 18 near không đổi. `vision.py` còn vượt 5 dòng so với baseline 1.840 và `form_window.py` vượt 4 dòng; đây là cảnh báo không chặn theo ngưỡng hiện hành. Không bootstrap/migrate/update baseline.
- Không thay đổi gameplay, tọa độ, OCR, ONNX, template, vendor, hồ sơ, Python 3.12, đường dẫn runtime hay `runtime/run_bot.py`. Không chạy trận hoặc thao tác game thật.

## Lỗi chặn trước/sau

LOC hàm là dải dòng gồm dòng khai báo; CC dùng bộ đếm của `tools/audit.py`. Cột `52ff090` là số đo mã, không phải ngưỡng baseline.

| Vị trí tại HEAD đầu vào | Rule | `52ff090` LOC / CC | Trước LOC / CC | Sau LOC / CC | Phân loại ban đầu |
|---|---|---:|---:|---:|---|
| `source/main.py:619 main` | Complexity | 623 / 118 | 632 / 124 | 628 / 121 | WORSENED: baseline CC 121 |
| `source/main.py:461 _check_compact_display` | Complexity | 154 / 36 | 156 / 37 | 153 / 36 | WORSENED: baseline CC 36 |
| `source/vision/vision.py` | Large file | 1.843 / — | 1.846 / — | 1.845 / — | WORSENED: baseline 1.840 dòng, dung sai 5 |
| `source/walls.py:436 upgrade_walls` | Long function | 117 / 24 | 129 / 34 | 106 / 24 | NEW: >120 dòng |
| `source/walls.py:436 upgrade_walls` | Complexity | 117 / 24 | 129 / 34 | 106 / 24 | NEW: CC >25 |
| `source/attack/alltroops.py:512 run_attack` | Complexity | 81 / 21 | 95 / 27 | 78 / 19 | NEW: CC >25 |
| `source/attack/deploy_zone.py:184 deploy_ring` | Complexity | 53 / 24 | 56 / 28 | 51 / 25 | NEW: CC >25 |
| `source/home_core.py:83 _prepare` | Complexity | 4 / 2 | 67 / 40 | 47 / 22 | NEW: CC >25 |

- Bỏ cờ Builder Base chỉ được set ngay trước `break`; tái sử dụng quy trình xác minh bàn giao nick sau quota; giữ thứ tự và điều kiện recovery. Rút gọn cách dùng frame có sẵn của Vision.
- Gom kiểm tra làng chính trùng lặp, tách gate tài nguyên/thợ khỏi bước chuẩn bị. Tập trung đọc/kiểm tra trừ tiền tường mà không đổi ngân sách, số lần đọc hay thao tác. Phân biệt lập kế hoạch và thực thi trong AllTroops; dùng chung việc loại trùng và lọc điểm cho ba nguồn ring, giữ thứ tự fallback.
- Trước khi ghi bản refactor đã đối chiếu trong bộ nhớ: 28 ca mock của `deploy_ring` khớp điểm, nguồn và thống kê; 48 ca mock của `upgrade_walls` khớp cuộc gọi, tham số, log, thời gian chờ, kết quả và cache. Đây là kiểm thử hồi quy có kiểm soát, không phải gameplay thật.

## Win32 W5

- `tools/win32_capture_fixture.py`: 390 → 412 LOC. Một verdict cho JSON và exit code. Warm-up, freshness, minimized/hidden parent, cả hai chế độ soak và kiểm tra tài nguyên đều có thể làm FAIL. Hai HWND dùng chuỗi màu khác nhau; so toàn khung hình. Không tích hợp Win32 vào production.
- `tests/test_win32_capture_fixture.py`: thêm 5 test hồi quy (91 LOC) cho verdict, pixel và tài nguyên. Nhóm 3 module Win32: 23 unit test, exit **0**.
- **VERIFIED:** fixture Windows 96 DPI, `--samples 3 --freshness --soak-captures 30 --soak-seconds 2`: JSON **PASS**, exit **0**, freshness 60/60. Minimized parent bị từ chối với `black_frame`, hidden parent với `hidden_window`; 30 capture mỗi backend PrintWindow-full, BitBlt, MyBot; 39 capture PrintWindow-full timed. Không lỗi API, black-frame hoặc pixel trong soak; các kiểm tra tài nguyên đạt.
- **NOT_RUN:** DPI 125%/150%, soak dài.

## Validation

| Lệnh / phép thử | Exit | Kết quả |
|---|---:|---|
| `validate.bat` trên HEAD đầu vào | 1 | Dừng đúng ở 8 lỗi audit. Khi chạy riêng unit trên checkout thiếu ngữ cảnh runtime, một module lỗi import vì đường dẫn asset và cp1252; trỏ `APP_LAUNCH_DIR` vào runtime cô lập và bật stdout UTF-8, chạy lại nguyên suite: **317/317**. |
| `validate.bat` sau refactor | 0 | **ALL CHECKS PASSED**: audit 0 lỗi chặn; **317/317 unit test**; benchmark chạy đủ 7 nhóm (5 `NO_BASELINE`, 2 `INCONCLUSIVE`, không kết luận tăng tốc); Qt smoke import 26 module và mở form off-screen. |
| `validate_runtime.bat` sau refactor | 0 | **PASS_WITH_WARNING**. Checker xác nhận 28 scenario rows, đủ 20 vòng Start/Stop, không leak worker/lost Stop/traceback. Harness native thoát **-1073741819 (0xC0000005)** sau `app.quit`; không phải teardown sạch. Tier ADB thật trong batch được cô lập, **NOT_RUN**. |
| ADB thật MEmu sau refactor, kiểm tra độc lập | 0 | **6/6** ảnh đúng `860×732`, **160 DPI**; Vision nhận làng chính. Chụp + giải mã: trung vị 1.806 ms, tối đa 2.636 ms; đây không phải benchmark so sánh, không kết luận nhanh/chậm. Chỉ `devices`, `wm size/density`, `screencap`, không lưu ảnh hay tap. |
| `git diff --check` | 0 | Không có whitespace error; Git có thông báo LF/CRLF. |

Báo cáo audit/benchmark phát sinh được ghi trong checkout kiểm thử riêng, không ghi đè các file người dùng đang sửa. Python đo được **3.12.10**. Audit còn `SyntaxWarning` escape trong docstring của `tools/bench_config.py`; không ảnh hưởng exit.

## Tài liệu và điểm còn mở

- **VERIFIED (đọc mã):** `def main()` ở `runtime/run_bot.py:130`; guard ở **198**, gọi `main` ở 199/200. Diagnostics tiếp tục chạy trong phiên. Unix packaging có bootstrap và venv Python 3.12; không phải bản frozen.
- **INFERRED:** chế độ offline còn phụ thuộc bundle, dependency đã sẵn và fallback binary; loader/manifest không chứng minh clean install offline.
- **NOT_RUN:** cài Unix đầu-cuối; fresh fully-offline vendor install; Stop/Close khi bật auto-restart hoặc timer restart đã xếp hàng. Restart thủ công trong harness không thay thế các ca này.
- **Còn mở:** lỗi native teardown tái hiện trước lẫn sau refactor. ADB thật xác nhận đường chụp, không xác nhận native shutdown hoặc gameplay. Không mở rộng M2.5 để sửa native teardown, dời runtime hay xóa vendor.
