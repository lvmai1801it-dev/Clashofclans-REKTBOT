# WIN32 CAPTURE W5 — STABILITY BENCHMARK

Base: `0538ab9`. Phạm vi: kiểm chứng độ ổn định dài hạn của `emulator.win32_capture` trên
**fixture do công cụ sở hữu** (`tools/win32_capture_fixture.py`), không dùng emulator/game cho các
số soak. Số liệu thô: `reports/win32_capture_w5_results.json`.

> Phân biệt rõ: **benchmark fixture ≠ benchmark emulator.** Fixture là cửa sổ Qt frameless tự tạo
> (CPU rendering, không phải GL surface của MEmu). Số ms ở đây chỉ so sánh tương đối giữa các
> backend trên cùng fixture; số emulator nằm ở W2/W3 (BitBlt 11.86 ms, PW-Full 28.20 ms, ADB 939 ms cùng phiên).

## 1. Resource soak (Task 1)

Mỗi capture: fixture đổi màu theo counter (repaint + sync + DwmFlush **ngoài** thời gian capture),
capture, kiểm tra lưới pixel mẫu, bỏ frame ngay (không giữ frame trong RAM). Resource đo tại
0/10/20…100% (milestones trong JSON), không chỉ đầu/cuối. CPU = process cpu_times tích lũy
(gồm cả repaint của fixture, không phải chỉ capture).

### 1.000 captures/backend

| Backend | median | p95 | p99 | max | API fail | Đen | Sai pixel |
|---|---:|---:|---:|---:|---:|---:|---:|
| printwindow_full | 33.05 ms | 41.33 | 57.49 | 129.02 | 0 | 0 | **1** |
| bitblt | 13.80 ms | 23.26 | 36.51 | 143.15 | 0 | 0 | 0 |
| mybot | 18.77 ms | 28.17 | 43.50 | 217.23 | 0 | 0 | 0 |

GDI phẳng 25 ở mọi milestone cả 3 backend; USER 47→44 lúc đầu (thread queue warm-up) rồi phẳng;
RSS +~2 MB ở milestone đầu rồi phẳng (88.6→90.7 MB).

### 10.000 captures/backend

| Backend | median | p95 | p99 | max | API fail | Đen | Sai pixel | Wall |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| printwindow_full | 34.58 ms | 44.98 | 59.77 | 270.53 | 0 | 0 | **2** | 507 s |
| bitblt | 15.20 ms | 26.04 | 40.06 | 346.95 | 0 | 0 | 0 | 293 s |
| mybot | 18.06 ms | 26.29 | 37.71 | 102.77 | 0 | 0 | 0 | 322 s |

GDI = 25 tại cả 12 milestone của cả 3 backend; RSS 88.4→91.0 MB (tăng ở milestone đầu, phẳng sau);
USER dao động lần đo 41–47 (thread message-queue), không có xu hướng tăng.

### Soak liên tục 600 giây (PW-Full)

12,518 captures trong 600.0 s; median 31.77 ms, p95 38.88, p99 45.07; **0 API failure, 0 đen,
0 sai pixel** lượt này; GDI 25 phẳng suốt 12 milestone (mỗi ~60 s), RSS 88.4→91.1 MB rồi phẳng.

Ghi chú về “sai pixel” (1/1000 và 2/10000 ở PW-Full, 0 ở BitBlt/MyBot): PW yêu cầu cửa sổ tự vẽ
lại vào DC được truyền — thỉnh thoảng nó render khung counter **trước** (race với nhịp repaint của
fixture), trong khi BitBlt đọc surface hiện tại tại thời điểm chụp. Module không cache frame (mỗi
lần chụp tạo DC/bitmap mới) nên đây là đặc tính của backend PW trên cửa sổ repaint async, không
phải stale-buffer của module. Tỉ lệ 0.02–0.1%.

## 2. Frame freshness (Task 2) — PASS

Fixture `CounterWindow`: mỗi lần đổi counter đều repaint màu riêng (không đen bao giờ).

- Chuỗi 60 capture xen kẽ 2 cửa sổ (counter 0–29 trên cả A và B): **60/60 khớp đúng counter** —
  không frame cũ, không chụp nhầm cửa sổ.
- BGR chính xác trên fixture màu đã biết (kiểm ở W3 + trong soak), native đúng 860×732.
- Resize xuống 400×300: capture bị từ chối `wrong_size` (không resize ngầm); resize về 860×732: chụp lại đúng.
- Minimized parent: capture bị từ chối an toàn (`black_frame` ở child — parent minimized kéo child
  offscreen, surface đen, module từ chối thay vì trả frame đen).
- Hidden parent: `hidden_window`.
- Parent restored: chụp đúng màu counter mới.
- Parent destroyed: `invalid_hwnd`.

## 3. Backend comparison (Task 3)

| Backend | Tốc độ (fixture) | Đúng đắn | Khi minimized (emulator, W2) | Đánh giá |
|---|---|---|---|---|
| **BitBlt** | Nhanh nhất (15.2 ms @10k) | 0 sai pixel / 11,000 | frame đen → module từ chối `black_frame` | **Giữ — primary** |
| **PrintWindow Full** | Chậm nhất (34.6 ms @10k) | 2/10,000 lệch 1 nhịp repaint | trả None → `api_failed` | **Giữ — fallback/cross-check** khi BitBlt nghi ngờ |
| MyBot combined | 18.1 ms @10k | 0 sai pixel (nhờ BitBlt cuối) | chưa đo riêng (kỳ vọng như BitBlt) | **Ứng viên loại bỏ ở phase sau**: kết quả = BitBlt, chậm hơn BitBlt thuần, không thêm khả năng nào |

Không thêm backend mới. Chưa xoá MyBot trong W5 (quyết định API riêng, không phải bug).

## 4. Debug overhead (Task 4) — đo trên fixture, PW-Full, 50 capture/mode

| Chế độ | Median tổng | Median trong capture (`info.duration_ms`) | Ảnh ghi |
|---|---:|---:|---:|
| OFF (không session) | 38.53 ms | 38.13 ms | 0 |
| OFF (session, tắt flag) | 37.44 ms | 37.07 ms | 0 |
| ON (log + images) | 48.26 ms | 36.69 ms | 50 ảnh / 218,878 B |

- ON−OFF ≈ +10 ms/frame trên fixture (PNG màu đặc nén tốt); trên frame MEmu thật ở W3 là
  ~35–40 ms/frame (ảnh lớn hơn về entropy). Capture time bản thân không đổi (info median tương đương).
- Giới hạn session: 230 capture khi ON vẫn thành công 230/230, ảnh dừng đúng ở **200**
  (`DEBUG_MAX_IMAGES`), không vượt giới hạn ảnh/dung lượng, không lỗi.
- Module dùng lại frame vừa chụp cho `debuglog_img` — không chụp thêm chỉ để debug.

## 5. Native safety (Task 5)

- **Root HWND**: capture trên wrapper 899×763 → `wrong_size`; trên root đã destroy → `invalid_hwnd`.
- **DPI context**: awareness trước/sau mọi capture (kể cả lỗi) = 2 (Per-Monitor V2); context tạm
  thời được khôi phục cả khi `_bitmap_to_array` bị ép ném exception (capture trả `exception`,
  lần chụp sau vẫn đúng, GDI không đổi).
- **GDI cleanup**: soak 10k×3 + 600 s cho thấy GDI phẳng tuyệt đối ở mọi milestone; handle được
  xoá trong `finally` từng lớp ở cả đường thành công/lỗi (W4).
- **Giới hạn đồng bộ**: các lệnh Win32 là đồng bộ và có thể block trong native call; module không
  tạo thread và không hứa deadline. Stop/timeout của caller phải tự đặt ở tầng trên.

## 6. PASS / FAIL / NOT_RUN

| Hạng mục | Kết quả |
|---|---|
| Soak 1,000/backend (fixture) | **PASS** (PW có 1 frame lệch nhịp repaint/1000) |
| Soak 10,000/backend (fixture) | **PASS** (PW 2/10000 lệch nhịp; còn lại 0) |
| Soak liên tục 600 s (PW-Full, fixture) | **PASS** 12,518 capture, 0 lỗi |
| GDI/USER/RSS dài hạn | **PASS** (GDI phẳng; RSS +~2.5 MB đầu phiên rồi phẳng) |
| Freshness counter 60/60, đúng cửa sổ | **PASS** |
| Resize / destroy / minimized parent / hidden parent | **PASS** (từ chối an toàn, không frame sai) |
| Debug OFF/ON + cap 200 ảnh | **PASS** |
| DPI context restore sau exception | **PASS** |
| Minimized thật trên emulator (W2) | **FAIL** cả hai backend (giữ nguyên kết luận W2) |
| Fully-hidden/bottom/DPI≠96 trên emulator | **NOT_RUN** |
| Tích hợp production | **NOT_RUN theo yêu cầu** |

Không tìm thấy lỗi thực tế nào trong module cần sửa ở W5; thay đổi trong repo chỉ gồm chế độ
`--freshness/--soak-*` của công cụ fixture và báo cáo/JSON này.

## 7. Quality gate & exit codes

| Lệnh | Kết quả |
|---|---|
| `tests.test_win32_capture` + `test_win32_capture_research` + `test_architecture` | PASS (18 test ở lượt kiểm tra riêng) |
| `validate.bat` | **exit 0**, `ALL CHECKS PASSED` (298 test OK, audit không vi phạm blocking mới) |
| `validate_runtime.bat` | **exit 0**, `RUNTIME VALIDATION PASSED_WITH_WARNING` (teardown `0xC0000005` đã biết, ADB stub) |
| `git diff --check` | **0** |
