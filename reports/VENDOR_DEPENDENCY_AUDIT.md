# VENDOR DEPENDENCY AUDIT — uiautomator2

- HEAD: `c424627`. Đối chiếu upstream **uiautomator2==3.5.0** (wheel tải từ PyPI, dùng đúng
  bản trong `requirements.txt:7`).
- Vendor dir: `runtime/Tools/uiautomator2_data/` (49 file trên đĩa; **git track 32**;
  không track: `assets/app-uiautomator.apk` (1,9 MB), `assets/u2.jar` (3,7 MB),
  `assets/version.json`, và 14 file `__pycache__/*.cpython-312.pyc` sinh lúc chạy).

## 1. Đối chiếu với upstream 3.5.0

| So sánh | Kết quả |
|---|---|
| Upstream files (uiautomator2/) | 35 |
| Vendor files | 49 (= 35 + 14 .pyc runtime) |
| **Giống hệt byte** | 8 — toàn asset/binary: `app-uiautomator.apk`, `u2.jar`, `version.json`, `ext/__init__.py`, `ext/htmlreport/assets/pig.jpg`, `ext/htmlreport/assets/start.bat`, `ext/perf/net.png`, `ext/perf/summary.png` |
| **Khác line-ending (CRLF↔LF) thôi** | 22 — toàn bộ .py còn lại của upstream + `assets/.gitignore`, `assets/sync.sh` |
| **Khác nội dung thật** | **1 — `core.py`** (xem §2) |
| **Thiếu so với upstream** | 0 |
| **Bổ sung so với upstream** | 14 `__pycache__` .pyc (runtime, không track git) |

## 2. Bản chỉnh duy nhất: `core.py`

`runtime/Tools/uiautomator2_data/core.py:46-49` (diff với upstream):

```diff
-        t = threading.Thread(target=wait_finished)
+        # ACBot: daemon, so a reader still blocked on the adb socket cannot hold up (or crash)
+        # interpreter shutdown when the GUI window is closed.
+        t = threading.Thread(target=wait_finished, daemon=True)
         t.daemon = True
```

**Đánh giá:** bản vá này **về mặt chức năng là no-op** — dòng ngay dưới đã có `t.daemon = True`
(trong upstream). Sửa lại chỉ thêm tham số constructor + comment giải thích. Rủi ro thay đổi
hành vi: không có. Đề xuất: **SIMPLIFY** — có thể hoàn `core.py` về byte-với-upstream (chỉ để
vendor sạch); giữ comment bằng cách ghi chú trong docs thay vì sửa file vendor. Không bắt buộc
trong M3 (không đụng loader).

## 3. Loader và cách gọi (first-party)

`source/emulator/ui2_zoom.py` là **loader duy nhất** import uiautomator2 (grep toàn repo —
không module nào khác). Chuỗi khởi tạo `_ensure_uiautomator2_ready()` (ui2_zoom.py:127-144):

1. **Tìm external dir** `Tools/uiautomator2_data` (`_setup_external_ui2_if_frozen`, dòng 27-49):
   thứ tự candidate: `$APP_LAUNCH_DIR/Tools/uiautomator2_data` → thư mục của `sys.argv[0]` →
   `cwd` → thư mục exe khi frozen. Đặt env `UIAUTOMATOR2_DATA` khi tìm thấy (dòng 44).
2. **Import từ external** (`_import_external_uiautomator2`, dòng 85-124):
   - ghi lại vị trí pip package vào `_PIP_UI2_DIR` (dòng 95-104) — dùng làm nguồn asset dự phòng;
   - **xoá toàn bộ `sys.modules['uiautomator2']` và `uiautomator2.*`** (dòng 105-107) rồi load lại
     bằng `spec_from_file_location('uiautomator2', init_py, submodule_search_locations=[...])`
     (dòng 108-116) — đây là *sys.modules replacement* rõ ràng nhất của repo;
   - import `RPCUnknownError` từ `uiautomator2.exceptions` (dòng 118-119).
3. **Monkey patch resource lookup** (`_patch_uiautomator2_resource_lookup`, dòng 52-83):
   thay `uiautomator2.utils.with_package_resource` và `uiautomator2.core.with_package_resource`
   (dòng 80-81) bằng contextmanager `B()`: external dir → pip `_PIP_UI2_DIR` → `original()`.
   Comment dòng 73: *"The external folder ships without binaries (git-ignored): fall back to
   the pip copy"* — khớp thực tế git không track apk/jar.
4. Nếu external không có: `import uiautomator2` bình thường từ pip package (dòng 135-144);
   vẫn patch resource lookup để dùng external asset nếu có.

`.venv\Lib\site-packages\uiautomator2` **tồn tại** (pip fallback hoạt động) — verify bằng test
thư mục, không chạy code.

## 4. Runtime callers (ai dùng ui2_zoom)

`grep ui2_zoom|zoom_out` trên source/ + runtime/: 13 vị trí —

| Caller | Dòng |
|---|---|
| source/crb/form_window.py | 107 |
| source/emulator/startup.py | 293 |
| source/emulator/zoomnorm.py | 138 |
| source/emulator/__init__.py | 3 |
| source/actions.py | 57 |
| source/builder_base.py | 22 |
| source/capital.py | 107 |
| source/helperhut.py | 20 |
| source/home_core.py | 19 |
| source/ranked.py | 19 |
| source/supertroop.py | 16 |
| source/war.py | 16 |

Tầng Dune: `emulator.ui2_zoom` ở tầng 2 (`tools/audit.py:51`); callers ở tầng ≥2 — không vi phạm.
Chức năng dùng: `zoom_out`, `zoom_out_multi`, `zoom_out_verified`, `zoom_out_home`, `_pinch`
(các hàm pinch/zoom-out hai ngón qua uiautomator2 hoặc evdev sendevent, ui2_zoom.py:251-357).

## 5. Binary assets & license

- `assets/app-uiautomator.apk` (agent server APK), `assets/u2.jar` — **không git-track**,
  nguồn chạy thật = pip package (`site-packages/.../uiautomator2/assets/`) qua fallback
  `_PIP_UI2_DIR` (ui2_zoom.py:71-76) hoặc `original()` resource lookup.
- **License: MIT** (METADATA wheel upstream: `License: MIT`). Vendor **không kèm LICENSE file**
  (`runtime/Tools/uiautomator2_data/LICENSE` không tồn tại). Đề xuất: thêm một file
  `runtime/Tools/uiautomator2_data/UPSTREAM_LICENSE.txt` (MIT text + link upstream) khi có dịp
  sửa vendor — mức rủi ro pháp lý thấp vì MIT cho phép phân phối lại kèm notice.

## 6. Có cần duy trì bản vendor? (đánh giá)

**Cần — KEEP.** Lý do:
1. Không thể chỉ dựa pip package: bot **frozen/app bundle** (macOS .app, .deb) không cài pip trong
   app; loader đọc external dir trước pip (ui2_zoom.py:127-144). CI buildUnix đóng gói thư mục
   runtime/ nguyên vẹn — vendor code phải có sẵn trong package.
2. Vendor giúp bot hoạt động khi pip install thất bại (launcher offline) — ui2_zoom vẫn chạy
   external code; chỉ asset binary (apk/jar) thiếu thì lấy từ pip.
3. Bản sửa thật sự chỉ 1 file (và là no-op), tức vendor hiện **gần như pristine** — chi phí
   maintain thấp; không cần nâng cấp/đổi cách.

**Đề xuất kỹ thuật (không làm trong phase này):**
- `core.py` — SIMPLIFY: hoàn upstream (no-op patch) hoặc giữ nguyên nếu muốn giữ comment tại chỗ.
- 22 file CRLF — MERGE_CANDIDATE: chuẩn hoá LF để `core.py` là khác biệt duy nhất, giúp diff
  tương lai với upstream dễ đọc.
- `__pycache__` trong vendor — DELETE_CANDIDATE (cleanup có kiểm soát, phải chắc `.gitignore`
  đã che; hiện không track nên an toàn về git).

## 7. Đã xác minh vs NOT_RUN

- **Đã xác minh**: diff byte-level toàn bộ 35 file upstream (wheel PyPI), file git-track,
  loader code + callers + tầng Dune, license từ METADATA wheel.
- **NOT_RUN**: chạy thật `_ensure_uiautomator2_ready()` trên emulator (cấm trong phase audit);
  xác nhận APK/jar thực sự tải được từ pip khi thiếu (chỉ verify thư mục site-packages tồn tại).
