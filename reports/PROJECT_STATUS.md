# REKTBOT — Trạng thái dự án

- Nhánh: `lvmai/custom-ui-fixes`; mốc mã nguồn đầu vào của đợt hợp nhất: `010b178c979439e5e671d8d35823acefb523c73b`.
- Tài liệu này thay các báo cáo Markdown theo từng đợt; lịch sử gốc vẫn đọc được qua Git ở mục 14. M3 đã hoàn tất trong phạm vi mô tả bên dưới.
- Đợt hợp nhất chỉ dọn tài liệu và nơi xuất báo cáo. **Không thực hiện M3**, không tích hợp Win32, không kiểm thử game thật trong đợt này.
- **VERIFIED**: có mã nguồn hoặc kết quả quan sát đủ chứng cứ; ghi rõ kiểm tra tĩnh hay lần chạy nào.
- **INFERRED**: suy luận từ mã/hợp đồng, chưa phải bằng chứng chạy.
- **NOT_RUN**: không chạy, không chuyển thành PASS. Kết quả lịch sử không phải kết quả của checkout hiện tại.
- **PASS_WITH_WARNING**: bước cũ kết thúc với cảnh báo được ghi rõ; không đồng nghĩa tiến trình con thoát sạch.

## 1. Tổng quan dự án

REKTBOT là ứng dụng Python **3.12** + PySide6, dùng ADB để chạy bot Clash of Clans trên giả lập Android.
Ứng dụng có launcher, GUI, worker, các mô-đun thị giác và chức năng theo từng chế độ.
Cấu hình tệp, hồ sơ người dùng và tài nguyên runtime được giữ riêng với mã nguồn và tài liệu.

| Thành phần | Vai trò |
|---|---|
| `source/` | Mã ứng dụng, điều phối, GUI, xử lý ảnh, gameplay, update |
| `runtime/run_bot.py` | Bootstrap ứng dụng, diagnostics và hook vòng đời |
| `runtime/` | Template, glyph OCR, ONNX, CSV, asset, công cụ và dữ liệu cục bộ |
| `launcher/`, `installer/` | Chuẩn bị môi trường, khởi chạy/cài đặt đa nền tảng |
| `tools/`, `benchmarks/` | Audit, chẩn đoán, build/smoke và đo hiệu năng |
| `reports/` | Tài liệu trạng thái được theo dõi và baseline đầu vào; không phải nơi giữ snapshot máy |

- Hợp đồng của core hiện tại: **860×732 native**, không đổi tọa độ để làm vừa ảnh.
- Trạng thái ADB đo lịch sử trên MEmu dùng **160 DPI**; đó không phải DPI Win32 của cửa sổ host.
- Python đo ở M2.5 và đợt live trước: **3.12.10**. Không nâng Python hoặc thêm dependency ở đợt hợp nhất.
- Không đưa hồ sơ, cấu hình riêng, log, ảnh màn hình chưa lọc hoặc dữ liệu tài khoản lên Git.

## 2. Kiến trúc hiện tại

```text
Start script / installer
  launcher/bootstrap.ps1 hoặc bootstrap.sh
    runtime/run_bot.py
      startup update hook -> diagnostics -> crb.app / FormMainWindow
        BotWorker / BotControl
          main.main -> emulator startup + handoff profile + watchdog
            home_core -> actions + Vision + ADB
              attack / walls / các luồng đã được nối
```

- `crb/` quản lý cấu hình/UI; `ui/` chứa worker và giao tiếp vòng đời. GUI không thay trực tiếp hợp đồng sở hữu state của worker.
- `home_core` là vòng làng chính native; tài nguyên và trạng thái UI dùng để xác nhận trước khi thao tác.
- Vòng đời làng chính: về làng → chuẩn bị → tìm → đánh → theo dõi trận → quay lại.
- Những phương thức không được core gọi không mặc nhiên là tính năng đang chạy. Đối chiếu call graph trước khi dựa vào báo cáo cũ.
- `vision/`: template matching, OCR glyph AutoIt/MyBot, nhận dạng HUD/thẻ và trợ giúp đọc kho.
- `attack/`: CSV/AllTroops và lập kế hoạch từ vùng cấm ONNX; không đổi đường biên gameplay ở đợt hợp nhất.
- `emulator/`: ADB, kiểm độ phân giải, zoom/startup; Win32 capture là nghiên cứu standalone, không phải đường production.
- Native popup handling có tìm nút X đỏ, xử lý Star Bonus Claim có xác nhận title, rồi đọc lại HUD ổn định.
- Tính năng chuyển hồ sơ theo quota có điều kiện, không suy diễn rằng mặc định GUI đã bật hoặc mọi hồ sơ đã xác minh.

## 3. Dune + Ponytail

Dune: module chỉ import cùng tầng hoặc tầng thấp hơn; giữ identity baseline v2 và soi cả package-qualified name.
Tầng đi từ 0 lên 4; import trễ là mục thông tin, không là giấy phép tạo vòng ở cấp module.

| Tầng | Nhóm điển hình |
|---|---|
| 0 | `utils/` |
| 1 | `core`: constants/control/stats; primitive `vision`, glyph/OCR và pixel |
| 2 | ADB, zoom, `vision.vision`, `actions`, scheduler và popup watcher |
| 3 | Startup giả lập, `home_core`, attack, walls, profiles, updates, recovery và các nghiệp vụ |
| 4 | `main`, `ui`, `crb` |

- `BotControl` sở hữu running/hold/worker; dùng API thay gán thuộc tính toàn cục từ module khác.
- Stop latch sống qua reset/re-entry; đường hoàn tất worker chịu trách nhiệm clear, không clear bừa ở caller khác.
- ADB tự sở hữu cached target; thiết bị được nhận diện qua API, không qua ghi trực tiếp cache.
- Đọc/ghi `bot.config` dùng `BOT_CONFIG_LOCK`; writer RMW giữ lock, reader không đọc khi tệp đang dở.
- Audit v2 so sánh identity, metric và số lần xuất hiện. Lỗi mới/nặng hơn chặn; dung sai LOC không phải clean debt.
- Không cập nhật baseline để bỏ qua lỗi; nếu cùng tên nhưng khác vị trí/trách nhiệm, truy nguyên trước khi đổi identity.
- Ponytail: bỏ dư thừa trước, dùng lại helper đúng trách nhiệm, không tách hàm chỉ để qua số đo.
- Ứng viên duplicate cần kiểm tra side effects, lock, I/O, nhánh lỗi và thứ tự; boilerplate GUI không tự động là nợ cần gom.

## 4. Các giai đoạn đã hoàn tất

| Mốc | Kết quả giữ lại |
|---|---|
| Harness v1 / Phase 2 | Audit, benchmark offline, smoke; bỏ import và dead code được xác minh |
| Phase 3 | Cải thiện detector duplicate, phân lớp confidence, baseline v2, báo cáo state và block clone |
| Phase 4/4.1 | Dune/state ownership, stop latch, config lock; sửa benchmark báo PASS khi thiếu baseline |
| Quality Gate hardening | Runtime checker lịch sử bắt thiếu field/cycle, lỗi config consistency và cảnh báo teardown |
| Native core rebuild | Chuyển vòng làng chính sang native 860×732; tách legacy không còn tham gia core |
| Attack engine 1.x | Ràng buộc điểm ONNX, phân bố theo độ dài cung và cạnh, cải thiện safety/count |
| M1 / M2 | Di chuyển core/vision/emulator theo từng bước, không dời bootstrap runtime |
| Debug v1 | Session log + event + RAW/Overlay có cap và khóa, không phụ thuộc MyBot runtime |
| Win32 W2–W5 | Đo backend, DPI/state, resource safety; standalone, không tích hợp |
| Full Repository Audit | Kiểm kê ngoài source, phân tích launcher/vendor/runtime/resource và đề xuất M3 |
| M2.5 | Khôi phục 8 finding blocking về 0, sửa false PASS W5, giữ baseline |
| Test Cleanup & Live Validation | Dọn suite/probe cũ, bỏ 7 dead helpers có chứng cứ, sửa Close idle Windows |
| Hợp nhất báo cáo | Một tài liệu hiện trạng; snapshot sinh tự động tách khỏi lịch sử tài liệu |

Những lần test cũ chứng minh nhánh tương ứng tại thời điểm đo, không được cộng dồn với checks hiện nay.
Các thay đổi gameplay tại `c424627` là lịch sử riêng; M2.5 chỉ refactor bảo toàn hành vi.
Nghiên cứu cấu trúc MyBot là tài liệu tham chiếu trách nhiệm, không là chỉ định sao chép cây thư mục.

## 5. Source Migration M1/M2

**M1 — core và vision**
- `66a8d39`: sửa resolver Dune cho module package trước khi chuyển file.
- `85c34e0`: đưa constants/control/stats và shared core vào `source/core/`.
- `b5d2853`: đưa Vision, glyph OCR và các trợ giúp liên quan vào `source/vision/`.
- Rewire caller qua import package; không tạo shim rộng hoặc đổi hành vi đồng thời.
- Gate lịch sử M1: **269 unit test**, Dune sạch; runtime stub đạt với cảnh báo native đã biết.

**M2 — emulator**
- `4dd428c`: nhóm ADB, zoom và startup vào `source/emulator/`, giữ API/caller chính.
- ADB target/cache giữ ownership; runtime assets/config/profile vẫn cùng path.
- Gate lịch sử M2: **270 unit test**, **28 scenario rows / 20 chu kỳ Start/Stop** GUI + ADB stub.
- Tier ADB thật khi đó chỉ đọc; teardown báo cảnh báo riêng.
- `runtime/run_bot.py` không đổi vị trí ở M1, M2, M2.5 hay hợp nhất.
- M3 hoàn tất việc gom module theo trách nhiệm, xem phần xác minh bên dưới.

## 6. Full Repository Audit

- Audit toàn repo ở `95939cb` nhìn từ mã `c424627`: gồm source, runtime, launcher, installer, tools, tests, benchmarks và CI.
- Số chụp lịch sử: source **104 tập tin Python / khoảng 30.076 LOC**, tools **34 / 8.571 LOC**, tests **27 / 4.623 LOC** trước cleanup.
- Các số lịch sử không phải inventory HEAD mới; cleanup đã xóa suite và probe, không nội suy tổng LOC hiện tại.
- Audit tự động Dune/complexity tập trung `source/`; đọc caller từ thư mục khác khi phân tích usage.
- Đọc source runtime và launcher là việc riêng: không nhầm phạm vi audit Python với coverage của toàn repo.
- Các nhóm inventory: first-party, vendor, resource, generated, user-data. Chỉ đếm user-data ở audit cũ, không mở nội dung.
- `templates_860x732/` là bộ chính; `templates/` còn fallback digits/battle, chưa kiểm từng key nên không xóa.
- Giữ ONNX `runtime/models/deploy_zone.onnx`, glyph `OcrSamples/`, CSV và assets GUI đang được loader trỏ tới.
- Tệp model tại mốc inventory khoảng 73,9 MB; đây là dữ liệu build/runtime, không phải output audit.
- `runtime/logs/` là đầu ra người dùng, khác thư mục snapshot công cụ kỹ thuật; không gom hoặc xóa.
- Ứng viên audit tồn tại: file lớn, duplicate và lazy import. Phải tách **finding** khỏi **blocker mới/nặng hơn**.
- Bằng chứng FULL_REPOSITORY_* tại mục 14 giữ bảng inventory, dependency/path, resource và các phép rà chưa chạy.
- Baseline vẫn ở `reports/audit_baseline.json`; không đổi ngưỡng hoặc khởi tạo baseline trong đợt hợp nhất.
- Kiểm kê **37 Markdown / 10 JSON** tại `010b178`: gom nội dung còn giá trị vào master, xóa 37 Markdown cũ và 9 JSON sinh tự động/lịch sử. Chỉ baseline JSON có caller bắt buộc cho Quality Gate.

## 7. Runtime và vendor

| Phạm vi | Phân loại và kết luận |
|---|---|
| Entrypoint | **VERIFIED tĩnh:** `def main()` ở `runtime/run_bot.py:130`; guard `__main__` dòng **198**, gọi update hook rồi `main()` ở 199–200 |
| Update/bootstrap | **VERIFIED tĩnh:** recovery trước khi mở GUI; farm instance có data root riêng và bỏ qua update recovery |
| Diagnostics | **VERIFIED tĩnh:** mở trước import bot; worker status/finished/crash và Qt vẫn ghi trong session; callback không phụ thuộc debug session |
| Unix packaging | **VERIFIED tĩnh:** `.app` và `.deb` đóng gói launcher/payload; `user_install.sh` chuyển sang bootstrap tạo/tái dùng venv Python 3.12 |
| Vendor UI2 | **VERIFIED lịch sử:** source so với wheel 3.5.0; khác nội dung đáng kể ở `core.py` là tham số daemon đã được đặt lại ngay liền sau |
| Assets UI2 | **VERIFIED (M5):** APK/JAR do gói pip cung cấp qua package resources; thư mục vendor đã xoá, loader không còn đường tìm asset bên ngoài |
| Offline | **INFERRED:** cài offline phụ thuộc cache và binary/dependency đã có; vendor không tự bảo đảm offline |
| Install thật | **NOT_RUN:** packaged Unix trên máy sạch chưa chạy end-to-end; vendor UI2 đã bỏ ở M5 nên không còn fallback vendor để kiểm chứng |
| Native teardown | Đã sửa và xác minh **idle Close** ở mốc `010b178`; chưa xác minh Close với worker active hay auto-restart |
| Auto-restart | **VERIFIED tĩnh:** callback hẹn giờ kiểm tra lại `user_stop`/`_stopping`/worker-running tại điểm hẹn (M4) và thuộc về cửa sổ hiện tại; cửa sổ cũ không tự khởi động lại worker của nó |
| Auto-restart + Stop/Close | **NOT_RUN:** không suy ra PASS từ idle Close hoặc worker stub lịch sử |

- `APP_LAUNCH_DIR` / `CRB_INSTANCE_DIR` định vị data và là hợp đồng launcher/update; không đổi.
- Run-bot shell entrypoint và module `source/main.py` có trách nhiệm khác nhau.
- Native teardown lịch sử `0xC0000005` và `0xC0000409` thuộc lần dùng `os._exit`; không gộp với lỗi ADB/game.
- Workaround cũ đã được thay bằng `raise SystemExit(code)`, giữ cleanup và mã thoát; faulthandler không bị tắt chỉ để che fault.
- Vendor UI2 đã xoá ở M5 (xem mục M5 bên dưới); giữ platform-tools/NOTICE. Không khôi phục vendor khi chưa có bằng chứng mới.

## 8. Debug system

| Kênh | Tuổi thọ / dữ liệu |
|---|---|
| Diagnostics + faults | Cấp process, có trước và trong session; dùng khi lỗi khởi động hoặc thread/Qt |
| Session stdout tee | Cấp worker, log text; đóng trong finally |
| Event/ảnh tính năng | `debug_log` theo session; RAW, overlay ROI/tap, mẫu OCR và preview có kiểm soát |

- `debuglog` / `debuglog_img` dùng chung thay in ảnh tự phát từ cả luồng.
- RAW giữ pixel gốc; overlay vẽ trên bản sao, không làm thay đổi đầu vào Vision/OCR.
- ROI/tap/model mask có thể dùng để debug trên ảnh; không đổi transform sang tọa độ khác trong đợt hợp nhất.
- Cơ chế ghi giới hạn số event/byte/ảnh và rate-limit; lọc trường có thể chứa bí mật.
- Dữ liệu ảnh/log do người dùng quản lý và không dùng làm snapshot Git.
- Chi phí debug lịch sử trên fixture nhiễu 860×732, OpenCV 8 thread: OFF median **0,0022 ms**, ON **78,34 ms**.
- Không diễn giải hai con số fixture là độ trễ trận thật; ảnh lớn và ghi đĩa có thể tốn đáng kể.

## 9. Kết luận nghiên cứu Win32

| Phép đo lịch sử | Kết luận, đúng phạm vi |
|---|---|
| MEmu 96 DPI, HWND con native | Visible/occluded/restored có ảnh đúng với BitBlt và PrintWindow Full; không dùng wrapper 899×763 |
| PrintWindow cờ 0/1 | Có ảnh đen dù API trả success, không dùng làm mặc định |
| MEmu minimized thật | **FAIL** trong phép đo W2; BitBlt đen, PrintWindow-full không có ảnh |
| Fixture hidden/minimized | Từ chối an toàn là kết quả chính, không chứng minh đọc ảnh thành công ở trạng thái đó |
| Fixture W4 | 36/36 check sau đồng bộ repaint; hai cửa sổ màu khác, kiểm resource không tăng ở lượt ngắn |
| W5 lịch sử | Có dữ liệu soak; tổng PASS cũ không đáng dùng nếu freshness/soak không được đưa vào verdict |
| M2.5 W5 | 96 DPI: JSON/exit đồng nhất, freshness **60/60**, 30 capture mỗi backend, timed 39 capture; short soak |
| Toàn màn 125%/150%, hai MEmu | **NOT_RUN** trong các ca thật tương ứng, không suy ra từ unit mock hoặc fixture 96 DPI |
| Production fallback/tích hợp | **NOT_RUN**; ADB vẫn là đường hiện hành |

**Benchmark W2 lịch sử trên MEmu**, median theo báo cáo `010b178:reports/WIN32_CAPTURE_RESEARCH_V1.md`; **không phải** phép đo vừa chạy trong M3:

| Backend | Median W2 |
|---|---:|
| ADB PNG | 938.77 ms |
| BitBlt | 11.86 ms |
| MyBot Combined | 13.78 ms |
| PrintWindow Full | 28.20 ms |

- Standalone `source/emulator/win32_capture.py` và `tools/win32_capture_research.py` còn giữ.
- Đợt cleanup đã bỏ `tools/win32_capture_fixture.py` và suite W5; dữ liệu lịch sử không phải gate hiện hành.
- M2.5 đã sửa fresh/soak có hiệu lực với exit/report, kiểm parent hidden/minimized và so toàn khung hình phân biệt hai fixture.
- W2/W4 dùng desktop/fixture theo các trạng thái đã quan sát, không đồng nhất với mọi host/emulator.
- Đợt hợp nhất không chạy Win32, không bật capture thay ADB và không thay đổi backend.

## 10. Test Cleanup và Live Validation

- `010b178` bỏ **53 file / 8.392 LOC** test/probe: 28 thuộc tests, 1 CLI test trong source, 24 công cụ/fixture và runtime checker cũ.
- Kiểm caller hành động trước khi xóa; 7 helper chỉ còn test caller đã bỏ thật, không thêm tham chiếu giả.
- Kiểm trùng alias của audit được sửa để không báo sai import gốc đang dùng; baseline không đổi.
- `validate.bat`: audit, syntax Python và import production; không chạy unittest/suite stub đã xóa.
- `tools/ci_smoke.py` giữ riêng cho kiểm tra GUI offscreen/installer; không thay vòng đời thật.
- `validate_runtime.bat` hiện chỉ ADB thật đọc-only: **0 PASS, 1 FAIL, 3 NOT_RUN**; foreground/HUD không sẵn có thể làm NOT_RUN.
- Không tap, restart ADB, đổi cấu hình emulator, tự đổi tài khoản hoặc chạy game trong read-only.
- Kết quả thực đã có tại đợt trước, **không tái chạy trong hợp nhất**:
  - Idle Close GUI Windows: **9/9** exit 0; 6 checkout kiểm thử và **3/3 checkout thật** (1 python, 2 pythonw).
  - ADB thật sau cleanup: exit 0, **6/6** frame native **860×732 / 160 DPI**, HUD làng chính, OCR Gold/Elixir, debug RAW/Overlay hợp lệ.
  - Trung vị chụp + giải mã **919,52 ms** trong lượt đó, không dùng làm benchmark so sánh.
  - Lượt ADB trước đó báo exit 3 vì auto-check chưa xác nhận HUD sẵn; OCR đọc đúng ảnh riêng không nâng verdict batch.
- **NOT_RUN** tại đợt live trước và đợt hợp nhất: mở Start/Pause/Resume/Stop có worker active, Close khi worker đang chạy, Start có auto-restart.
- Lý do: Start chưa có chế độ bảo đảm không tác động gameplay; kết quả passive không thay test hành động có ủy quyền.

## 11. Quality Gate gần nhất

| Mốc | Lệnh hoặc phép thử | Kết quả |
|---|---|---|
| M2.5 `6a25798` | Audit trước/sau | **8 → 0** blocker, **0 cycles / 0 upward** trước và sau |
| M2.5 | `validate.bat` cũ | Exit 0, **317/317** unit test, benchmark 5 NO_BASELINE + 2 INCONCLUSIVE, smoke đạt |
| M2.5 | Runtime stub cũ | Exit batch 0 **PASS_WITH_WARNING**; 28 rows / 20 cycles, child `0xC0000005`; ADB độc lập đọc-only |
| Cleanup `010b178` | `validate.bat` mới | Exit 0, audit 0 blocker, syntax và import production đạt |
| Cleanup | Installer smoke riêng | Exit 0, import 26 module và mở form |
| Cleanup | Runtime ADB và GUI idle riêng | Exit 0 mỗi bước trong lượt xác nhận, phạm vi mục 10 |
| Hợp nhất | `validate.bat` | Exit 0: audit, syntax và imports |
| Hợp nhất | `tools/audit.py` mặc định | Exit 0; **103 module / 1.357 symbol**, **0 cycles / 0 upward / 0 blocker mới**; ghi trong `generated/audit/` |
| Hợp nhất | Benchmark riêng config I/O và config suite | Exit 0 mỗi lệnh; partial **INCONCLUSIVE**, config benchmark **NO_BASELINE**; chỉ xác nhận đường xuất |
| Hợp nhất | ADB thật, Close GUI, gameplay | **NOT_RUN**, không phải phạm vi đợt này |
| M4 | `validate.bat` | Exit **0**: audit 0 blocker mới, syntax + import production đạt |
| M4 | `validate_runtime.bat` | Exit **0**; ADB chỉ đọc, frame **860×732/160 DPI**, HUD làng chính + OCR + Debug Log + RAW/Overlay đều có |
| M4 | GUI production idle Close (`runtime/run_bot.py`) | **PASS 3/3** cửa sổ bot đóng ở lượt đầu, exit **0** mỗi tiến trình, không còn cửa sổ sót |
| M5 | `validate.bat` | Exit **0**: audit 0 blocker mới, syntax + import production đạt |
| M5 | `validate_runtime.bat` | Exit **0**; ADB chỉ đọc, frame **860×732/160 DPI**, HUD làng chính + OCR + Debug Log + RAW/Overlay đều có |
| M5 | GUI production idle Close (`runtime/run_bot.py`) | **PASS 3/3** exit **0** sau khi xoá vendor |

M2.5: `main.main` CC **124→121**, `_check_compact_display` **37→36**, `vision.py` **1.846→1.845 LOC**.
`upgrade_walls` **129→106 LOC / CC 34→24**; `run_attack` CC **27→19**, `deploy_ring` **28→25**, `_prepare` **40→22**.
Số đo theo audit ở mốc đó, không lấy làm số đo lại với HEAD đã qua cleanup.
Benchmark hiện là công cụ tùy chọn; **NO_BASELINE** và **INCONCLUSIVE** không chứng minh nhanh hơn/chậm hơn.
Snapshot công cụ mặc định đi vào `generated/` bị Git bỏ qua: audit ở `generated/audit/`, Win32 và frame ở `generated/win32/`; benchmark/config ở `generated/benchmarks/`. `validate.bat` ghi audit vào TEMP, công cụ ADB giữ TEMP. Không commit artifact cục bộ. Các lệnh có tùy chọn xuất từ chối ghi vào `reports/`. Đóng gói Unix từ checkout cũng bỏ qua `generated/`.

## 12. Vấn đề đã biết

- Phạm vi Close đã kiểm: idle trên Windows (M4 xác minh lại 3 lần, mục M4 bên dưới); worker active / auto-restart trên app thật chưa xác minh.
- Auto-restart: callback cũ nay tự kiểm tra lúc bắn (đã sửa ở M4); việc nhấn Stop/Close thật khi timer đang chờ vẫn **NOT_RUN** trên app thật.
- HUD che/tối có thể làm probe đọc-only không xác nhận OCR, exit 3; không nên sửa game để lách phép kiểm.
- Không có suite offline cũ trong gate hiện tại: audit + compile/import không chứng minh mọi hồi quy gameplay.
- DPI 125%/150%, hidden/minimized trên emulator thật và nhiều HWND đồng thời còn giới hạn Win32.
- Unix install end-to-end/offline chưa chứng minh; vendor UI2 đã bỏ ở M5 nên offline chỉ còn dựa vào cacheWheelhouse sẵn có, không dựa vào vendor trong repo.
- Legacy template key chưa rà hết; giữ vì có fallback đang dùng.
- Kích thước file/duplicate và debt được baseline ghi nhận vẫn tồn tại; không sửa chỉ vì thấy màu cảnh báo.
- Cảnh báo escape cũ của docstring `tools/bench_config.py` đã hết sau khi chuẩn hóa đường dẫn ví dụ; thuật toán benchmark giữ nguyên.

### Source Migration M3 (hoàn tất)

| Package | Module đã chuyển | Câu import Python đổi | Identity baseline remap | Gate |
|---|---|---:|---:|---|
| `village/` (`4fd5211`) | capital, clangames, collect, donate, helperhut, obstacles, ranked, rewards, supertroop, upgrades, walls, war | 16 | 50 | PASS |
| `home/` (`b14fd57`) | home_core, battle_end | 2 | 4 | PASS |
| `builder_base/` (commit `refactor: migrate builder base module`) | builder_base.py → builder_base/base.py | 2 | 9 | PASS |

- Tổng **15 module** được chuyển bằng `git mv`, **20 câu import Python** được sửa. Ngoài ra đổi một điểm dynamic import và 6 tên module của installer smoke. Sáu tính năng DETACHED vẫn tắt, kiểm tra đúng module được gọi và không có shim.
- **57 identity riêng biệt** thay đổi trên baseline cuối (2 long-function, 3 complexity, 1 renamed-duplicate, 1 near-duplicate, 24 lazy-import, 26 block-duplicate). Các lượt có identity trùng nhau nên tổng 50 + 4 + 9 không phải số duy nhất. Chỉ đổi các trường định danh/đường dẫn; schema, mức độ, metric và count nguyên vẹn. Không dùng `--update-baseline`.
- `source/`: root **20 → 5 file Python** (actions, cg_tree_gen, gen_tree, main, new_ui_intro); tổng **29.816 → 29.820 LOC**, chênh bốn dòng là ba package docstring và một import loader. Chuẩn hóa đường dẫn import để so AST: phần điều khiển, state machine và nghiệp vụ không đổi.
- Cả ba lần `validate.bat` exit **0**; `git diff --check` sạch. Cuối M3: **106 module / 1.357 symbol**, **0 cycles / 0 upward / 0 blocker mới**. Duplicate exact/renamed/near **2/3/18**, dead code **7** (6 đã được ghi nhận), unused imports **4**, không đổi so với preflight. Shared-state giữ nguyên owner, readers/writers và loại ghi; chỉ lệch số dòng vì thêm import.
- Rà AST Python first-party và kiểm tra module thực: không còn import legacy trỏ vào file cũ. Tập file đóng gói update có đủ 15 module + 3 package markers, không còn module cũ. Không dời `logs/bb_state.json`, không chạm runtime, launcher, installer, OCR/ONNX/template/vendor.
- **PASS M3, ADB thật chỉ đọc:** `validate_runtime.bat` exit **0**; 6/6 frame **860×732 / 160 DPI** trên MEmu, xác nhận HUD làng chính và OCR Gold/Elixir, Debug Log, RAW/Overlay. Không tap, không đổi tài khoản.
- **PASS M3, GUI production idle:** mở và đóng cửa sổ thật **3/3** với MEmu online (hai `pythonw.exe`, một `python.exe`), exit tiến trình GUI và launcher đều **0**. Lịch sử 9/9 ở đợt trước là phép đo riêng.
- **NOT_RUN:** Start/Pause/Resume/Stop, Close khi worker đang chạy hoặc auto-restart, gameplay và đổi tài khoản. Không có ủy quyền ghi vào game và không suy từ PASS idle sang worker active. Không tự triển khai M4.

### Runtime & Lifecycle Cleanup M4

| Hạng mục | Trước | Sau |
|---|---|---|
| Auto-restart/argument hẹn giờ | `QTimer.singleShot(30000, win.start_bot)` chỉ kiểm tra `user_stop` lúc lên lịch | Callback kiểm tra lại lúc bắn: cửa sổ còn là cửa sổ hiện tại (chống timer của cửa sổ cũ sau khi đổi ngôn ngữ), chưa Stop/Close, worker chưa chạy; áp dụng cả autostart 3 s |
| Worker hook trong `run_bot.py` | Ghi diag “worker started/returned” trùng STATUS diag + session log | Bỏ 2 dòng diag trùng; giữ `BOT-CRASH` (traceback đầy đủ trong diagnostics) cho exception thoát khỏi `BotWorker.run()` |
| Logging ownership | 5 đường: process diagnostics (`run_bot`), faulthandler, session log (`BotWorker` TeeStream), debug session (RAW/Overlay), GUI `LogSink` | Không đổi kiến trúc; chỉ bỏ dòng diag trùng ở trên. Không thêm screenshot/debug nào |
| Recovery ownership | App restart (`run_bot` timer) / worker recovery (`BotWorker._run_main_with_device_recovery`) / ADB reconnect (`ensure_connected`) / popup watcher subprocess + `pause_if_needed` / device recovery (`recovery.run`) | Giữ nguyên các tầng này — khác trách nhiệm, không hợp nhất trong M4. `stop_error_popup_watchdog_for_cleanup()` được gọi ở các điểm vòng đời khác nhau (idempotent) và giữ nguyên vì `main()` tạo lại watcher khi vào lại |
| Shutdown | `raise SystemExit(code)` sau `cleanup_children()` (không hồi phục `os._exit`) | Giữ nguyên; idle Close đo lại 3/3 exit 0 |
| Stop latch / BotControl API | — | Không đổi; không thêm biến global hay API mới |

- Số đo trước/sau (audit + AST): module **106**, symbol **1.357**, cycles **0**, upward **0**, duplicate **2/3/18**, unused **4**, dead **7 (6 documented)** — không đổi. First-party LOC (`source/` + `runtime/run_bot.py`) **30.020 → 30.043** (+23 dòng cho guard lúc timer bắn và callback, trừ 2 dòng diag đã bỏ); hàm **1.387 → 1.390** (3 closure mới trong `run_bot.py`). Đây là tăng có chủ ý để bịt race, không phải thêm abstraction; không giảm LOC bằng cách làm mất hành vi nào đã kiểm chứng.
- **PASS:** `validate.bat` exit 0; `validate_runtime.bat` exit 0 (ADB chỉ đọc: 860×732/160 DPI, HUD làng chính, home OCR, Debug Log, RAW/Overlay); GUI production idle Close **3/3 exit 0** qua `runtime/run_bot.py`.
- **FAIL:** không có hạng mục nào fail trong phạm vi đã chạy.
- **NOT_RUN:** Start/Pause/Resume/Stop trên app thật, Close khi worker active, auto-restart thật khi timer đang chờ, gameplay/đổi tài khoản — không có ủy quyền ghi vào game; không suy từ idle PASS sang worker-active PASS. Tiến trình bị `terminate()` cưỡng bức (sau 30 s không dừng được) vẫn là giới hạn đã biết: `finally` của worker có thể không chạy nên latch chỉ được dọn khi app khởi động lại.
- Commit: `refactor: simplify runtime lifecycle and recovery ownership` trên `lvmai/custom-ui-fixes` (xem mục 14).

### Vendor Simplification M5

- **Vendor đã xoá:** `runtime/Tools/uiautomator2_data/` (32 file tracked, 6.216 dòng Python; trên đĩa 49 file gồm APK/JAR không tracked và `__pycache__`). Đối chiếu lại tại HEAD này: giống hệt pip `uiautomator2==3.5.0` ở 8 file nhị phân, khác line-ending ở 26 file, khác nội dung thật ở **1 file** — `core.py` thêm `daemon=True` vào constructor nhưng upstream đã đặt `t.daemon = True` ở dòng kế tiếp (no-op). Không có thay đổi vendor nào ảnh hưởng hành vi cần giữ lại.
- **Loader đã đơn giản hoá** (`source/emulator/ui2_zoom.py` **418 → 309 LOC**, hàm 18 → 14): bỏ `_setup_external_ui2_if_frozen`, `_import_external_uiautomator2` (xoá/ghi đè `sys.modules`), `_patch_uiautomator2_resource_lookup` (monkey-patch `with_package_resource`) và các state `_EXTERNAL_UI2_DIR/_PIP_UI2_DIR`. `_ensure_uiautomator2_ready()` chỉ còn lazy import gói pip; thuật toán zoom/gesture/retry và tọa độ không đổi. Bỏ import thừa `sys`/`os` sau khi loader biến mất.
- **Reference vendor đã bỏ:** `UIAUTOMATOR2_DATA` trong `runtime/run_bot.py`; scope `runtime/Tools/uiautomator2_data/` trong `source/updates/engine.py` (update không còn chạm thư mục này — bản nâng cấp cũ giữ thư mục thừa vô hại trên đĩa, không xoá dữ liệu người dùng). Quét toàn repo sau khi xoá: **0 reference** tới `uiautomator2_data`/`UIAUTOMATOR2_DATA`/các hàm loader trong `source/`, `runtime/`, `launcher/`, `installer/`, `tools/`, `benchmarks/`, `.github/`.
- **Package-only đã kiểm chứng:** venv cô lập cài mới `uiautomator2==3.5.0` import trực tiếp từ site-packages; `RPCUnknownError`, `with_package_resource`, APK (1.873.729 B) và `u2.jar` (3.707.643 B) đều có; `adbutils` tương thích. Origin thực tế sau xoá: `.venv/.../site-packages/uiautomator2`. License upstream là MIT (không kèm file LICENSE trong cả vendor lẫn wheel).
- **Đóng gói/cập nhật (VERIFIED tĩnh):** mọi đường cài mới đều cài từ `requirements.txt` (`launcher/bootstrap.ps1`, `bootstrap.sh:78` `uv pip install -r requirements.txt`, installer/Unix package) nên không cần vendor để chạy; `build_update.py` lấy file theo scope nên không còn đóng gói vendor. Unix/offline end-to-end = **NOT_RUN** (chỉ đọc code).
- **Dependency (`requirements.txt`, không đổi version):** ACTIVE trực tiếp — PySide6, OpenCV, NumPy, psutil, pytesseract, requests, onnxruntime, uiautomator2. Chỉ dùng gián tiếp qua uiautomator2: adbutils, Pillow, lxml, retry2 (giữ pin, không xoá). ADB/Tesseract là binary ngoài (`runtime/Tools/platform-tools` giữ nguyên).
- Số đo: first-party LOC **30.043 → 29.932**, hàm **1.390 → 1.386**; audit **106 module / 1.354 symbol, cycles 0, upward 0, duplicate 2/3/18, unused 4, dead 7** như baseline. Không `--update-baseline`.
- **PASS:** `validate.bat` exit 0; `validate_runtime.bat` exit 0 (860×732/160 DPI, HUD + OCR + Debug Log + RAW/Overlay); GUI production idle Close **3/3 exit 0** sau khi xoá vendor.
- **NOT_RUN:** gesture zoom thật qua UI2 (cần tiêm input vào game — ngoài phạm vi được phép; import + resource + tương đương byte là bằng chứng thay thế, không suy ra gesture PASS). Không có blocker còn lại cho việc xoá vendor.
- Commit: `refactor: simplify uiautomator2 vendor dependency` trên `lvmai/custom-ui-fixes` (xem mục 14).

### M5: kiểm chứng độc lập trên MEmu

Phiên **2026-12-12 (UTC+07)**, nhánh `lvmai/custom-ui-fixes`, HEAD thực tế `786f8e752e030dbf16b9fc1f54a713ecda6871bc`, trùng với mốc yêu cầu. Các kết quả dưới đây là phép chạy mới, không dùng PASS của đợt M5 trước.

| Hạng mục | Trạng thái | Kết quả và bằng chứng |
|---|---|---|
| Môi trường | **PASS** | Python **3.12.10** từ `.venv`; MEmu và MEmuHeadless đang chạy; ADB **127.0.0.1:21523** ở trạng thái `device`; kích thước **860×732 / 160 DPI**, không sửa cấu hình hiển thị. |
| Origin UIAutomator2 | **PASS** | Loader production `emulator.ui2_zoom` nạp **3.5.0** từ `.venv/Lib/site-packages/uiautomator2/__init__.py`; không có thư mục vendor cũ `runtime/Tools/uiautomator2_data/`. |
| APK/JAR | **PASS** | Đọc bằng `with_package_resource` từ gói đã cài; kiểm CRC thành công cho `app-uiautomator.apk` (**1.873.729 B**) và `u2.jar` (**3.707.643 B**). Probe package/OCR exit **0**. |
| `validate.bat` | **PASS** | Exit **0**: audit **106 module / 1.354 symbol**, **0 cycle / 0 upward / 0 blocker mới hoặc nặng hơn**; compile và import production đạt. Cảnh báo baseline vẫn còn, không cập nhật baseline. |
| `validate_runtime.bat --port 21523 --samples 6` | **PASS** | Exit **0**, **6/6** PNG thật giải mã đúng **860×732**. Vision xác nhận làng chính; Gold/Elixir đạt gate. Debug Log có event `capture`; RAW giống frame theo từng pixel, Overlay đúng kích thước và có đánh dấu. Batch này không chấm Dark riêng. |
| Vision và template matching | **PASS** | Probe bổ sung **6/6** frame thật xác nhận làng chính; cả 4 mẫu `attack_button`, `build_button`, `shop_button_home`, `magic_items` khớp ở ngưỡng **0,80** và qua lọc độ sáng HUD. |
| OCR Gold / Elixir / Dark | **PASS** | `Vision.read_loot` đọc **6/6** cho cả 3 kho: **8.133.082 / 7.092.608 / 310.000**. Đối chiếu bằng mắt trên ảnh HUD frame đầu và cuối; cả hai đều khớp. |
| Kết nối UI2 thật | **PASS** | `ui2_zoom._get_device()` kết nối đúng serial; RPC `deviceInfo` trả **860×732**, rotation **0**, SDK **28**, màn hình bật. Thời gian kết nối và đọc info **3.125 ms**. |
| Gesture UI2 ngoài game | **PASS** | **1 lần vuốt thực tế được xác minh** trong Android Settings, exit **0**: RPC trả `True`, danh sách cuộn và xuất hiện mục như `Storage`, `Accessibility`; quay lại foreground ban đầu. Không đổi cài đặt/tài khoản hay gửi input vào game. Lượt thăm dò trước exit **1** ở assertion của probe, chưa có bằng chứng vuốt; lần xác nhận chờ Settings tải, xác minh package và lấy vùng cuộn từ hierarchy thật. |
| GUI startup và Close idle | **PASS** | Chạy `runtime/run_bot.py` với instance tạm và ADB thật: **3/3** form native hiển thị (`form ready`), lần lượt **2,95 / 4,02 / 4,38 giây**; hai lượt `pythonw.exe`, một lượt `python.exe`. Đóng đúng cửa sổ của PID GUI; cả GUI con và launcher mỗi lượt đều exit **0 / 0x00000000**. Không cần terminate, không còn cửa sổ thử, không khởi động worker. |
| Diagnostics và native teardown idle | **PASS** | **3/3** có `[LAUNCH]`; mỗi file faults đều **0 byte**, không có uncaught/thread crash. Có **4 QtWarningMsg/lượt** về stylesheet của `QTextEdit`; chuỗi stylesheet Activity Log tại `source/crb/form_window.py:284–285` thừa một dấu `}` ở đoạn literal. Không chặn GUI hay exit; không sửa source trong đợt kiểm chứng. |
| Gesture pinch/zoom trong game | **NOT_RUN** | Vuốt Android Settings chỉ chứng minh UI2 inject và UI phản hồi; không chứng minh pinch trong game hay đường fallback zoom của bot. |
| Start/Pause/Resume/Stop, Close active, auto-restart | **NOT_RUN** | Không có môi trường được cô lập khỏi gameplay một cách an toàn khi khởi động worker production. Không bấm Start, không đánh trận, không chuyển tài khoản. |

**Đo thời gian mới** (mỗi hàng 6 mẫu; median và khoảng min–max, không so tốc độ với M5 trước):

| Phép đo | Median | Min–max |
|---|---:|---:|
| ADB `exec-out screencap -p` + OpenCV decode, batch chính thức | 1.421,42 ms | 1.313,49–1.762,59 ms |
| Capture + decode, probe bổ sung | 1.347,18 ms | 1.167,53–1.718,09 ms |
| `Vision.read_loot` cho cả 3 kho, không gồm capture/khởi tạo Vision | 15,16 ms | 14,43–34,18 ms |

**Lỗi trong đợt chạy:** probe cửa sổ ban đầu exit **1** cả 3 lượt, dù stdout có `form ready`: dò HWND trên PID Python venv launcher thay vì PID tiến trình Qt con; instance TEMP cũng không tự tìm thấy ADB trong repo. Các exit **1** là do công cụ thử terminate sau timeout, không phải native crash. Ba lượt xác nhận ở trên tìm HWND trong cây tiến trình, lấy exit riêng từ PID GUI và chỉ thêm thư mục ADB thật vào PATH của tiến trình thử. Không xác nhận lỗi hồi quy UI2 từ kết quả này; không khôi phục vendor.

Chỉ cập nhật báo cáo này. Không sửa source, không tạo test/fixture, không cập nhật baseline, không ghi đè cấu hình người dùng, không thực hiện M6.

### Main & Core Logic Refactor M6.1

- **Bug thật đã sửa:** `_switch_after_battle_quota()` dùng `global_config` chưa từng được gán làm biến module trong `main.main()` → `NameError` mỗi lần quota chuyển tài khoản. Nay `global_config` là module global được `main()` gán lúc load config; đã kiểm chứng bằng mô phỏng switch thật (index tăng sau switch thành công, handoff `ready`, config merge giữ marker của global). Ngoài phạm vi bug này không đổi chính sách chuyển tài khoản hay quota.
- **Trùng lặp đã bỏ:** danh sách popup của local fallback trong watchdog nay dùng chung `ERROR_POPUPS` với subprocess detector (cùng thứ tự/độ nhạy/phân loại hard-soft); `_check_compact_display` gọi `_inactivity_dialog` một lần thay vì hai; chuỗi swipe/tap về làng từ Builder Base dùng chung `_return_home_from_builder_base()` ở cả hai điểm trong vòng lặp chính (đã đối chiếu: khác với `builder_base.go_home()` vốn tìm thuyền bằng pans/template khác — không thay thế bằng hàm đó); hai khối `if clan_games:` liên tiếp trong `check_and_switch_profile_if_needed` gộp làm một.
- **Giữ nguyên có chủ ý:** các capture thừa trong vòng lặp chính (một grab bị bỏ kết quả mỗi vòng) không bị xoá vì chúng có side effect qua `vision.grab` đã được bọc bởi popup watcher; hai cơ chế recovery (worker-level và `recovery.run`) khác trách nhiệm nên không hợp nhất trong M6.1.
- **Auto-restart còn lại (M4):** callback cũ tồn tại qua một lần Start thủ công đã được guard lúc bắn ở M4 (`user_stop`/`_stopping`/đang chạy/cửa sổ hiện tại) — kiểm chứng tĩnh PASS, chạy thật vẫn **NOT_RUN**. File handle `faulthandler` trong `run_bot.py`: đã kiểm chứng bằng tiến trình con — CPython giữ file sau khi local ref bị drop, traceback vẫn ghi đầy đủ; không phải lỗi, không đổi code.
- **Hygiene:** `scratch_unittest.log` bỏ khỏi Git (vẫn giữ bản local, thêm vào `.gitignore`); `runtime/templates_860x732/maintenance_break.png` giữ nguyên — Vision loader nạp nó (275 template, có key `maintenance_break`) và `main.py` dùng key này ở startup/settle/maintenance.
- Số đo: `main.py` **1.259 → 1.251 LOC**, `main()` **628 → 609 LOC** (nhánh đo bằng AST 118 → 116), toàn first-party **29.932 → 29.924 LOC** so với sau M5; hàm **+1** (helper BB-return dùng chung). Audit sau M6.1: **106 module / 1.354 symbol, 0 cycles / 0 upward / 0 blocker mới** như trước khi sửa (ngoài phần M5). Không `--update-baseline`.
- **PASS:** `validate.bat` exit 0; `validate_runtime.bat` exit 0 (860×732/160 DPI, HUD + OCR + Debug Log + RAW/Overlay); GUI idle Close **3/3 exit 0** ở lượt đo M6.1 (xem mục 11).
- **NOT_RUN:** worker thật Start/Pause/Resume/Stop, Close khi worker active, auto-restart thật, startup/handoff/watchdog trên game thật — không suy từ idle/ADB read-only. Không đổi gameplay, state machine hay thứ tự thao tác.
- Commit: `refactor: simplify main orchestration and core logic` + commit hygiene riêng trên `lvmai/custom-ui-fixes` (xem mục 14).

### M6.2: Vision, OCR và Template Matching

- **Mốc:** HEAD preflight `477cea796515cbcb9bee69b874bac6d8c9e3dbd9` trên `lvmai/custom-ui-fixes`, nối tiếp M6.1 `787d9cd`. Working tree sạch lúc bắt đầu. M6.2 nằm trong commit `refactor: simplify vision and OCR processing`.
- **Template HUD:** `is_home_village` và `village_covered` dùng lại ảnh ROI grayscale, mẫu grayscale và vị trí cực đại từ cùng một lần `TM_CCOEFF_NORMED`. Bỏ phép đổi màu và match thứ hai trong `_marker_lit`; vẫn giữ ngưỡng match và tỉ lệ sáng **0,80**, điều kiện hai dấu, tính riêng dấu tối và debug bounding box/score. Trên cả 8 RAW làng chính, mỗi lần gọi detector xét 4 dấu giảm từ **8 xuống 4** phép match và từ **8 xuống 4** chuyển BGR→GRAY cho ROI. Không thay đổi tọa độ, cách cắt ROI, offset hay kết quả API công khai.
- **Template/OCR:** dùng chung vòng đọc PNG grayscale + threshold **180** của bộ số UI/battle và fallback battle, giữ thứ tự root, thứ tự mẫu, bỏ khóa `b` và lọc chữ số ở fallback như cũ. Không gộp đường `DigitOCR`, AutoIt luma, OCR HUD/battle, OpenCV grayscale hoặc HSV. Bỏ `np.pad` không thể chạy sau `bincount(minlength=16)` và regex thợ xây hẹp hơn, trùng với nhánh đã thử. Pixel check dùng chung sai số lớn nhất theo kênh; tương đương kiểm cả ba kênh không quá ngưỡng. Không đổi mã màu, kho sticky hoặc điều kiện Dark Elixir.
- **Giữ nguyên có chủ ý:** matcher region/multiscale/đa điểm/Clan Games có khác biệt về màu, nội suy, điểm trả về, chọn điểm, biên hoặc debug, nên không gộp. Không thêm cache đọc template (native/legacy override, mode tải và reload GUI giữ nguyên). Không ghi lên RAW; Debug OFF/ON, lock, cap, rate limit và session giữ nguyên. Không đụng ADB backend, OCR samples/ONNX, template, Win32, UIAutomator2, cấu hình hay gameplay.

#### Kiểm kê capture và Dune

- AST trên `source/` và entry runtime: **185** lời gọi `.grab()`, **2** `.grab_full()`, **2** lời gọi trực tiếp qua `_error_popup_original_grab()`, **9** `.screenshot()` (2 trong Vision, 7 ở GUI/tool/debug/web), **1** `.capture_region()`. Đây là điểm gọi, không phải số ảnh trong một trận.
- **0 capture bỏ hoặc thêm.** Fresh và temporal: startup, hai frame ổn định loot, xác nhận sau tap/swipe/đóng popup, giao trận và đổi hồ sơ. Debug/preview/live evidence vẫn lấy frame riêng. Frame đã có vẫn được chuyền ở cùng lượt nhận diện HUD/OCR/AllTroops. `main._watched_grab` cập nhật logic/full frame và submit cho watchdog; giữ lượt grab bỏ kết quả, initial/full-shape capture và nhánh kiểm popup trực tiếp bằng frame mới. Không cache ảnh hay làm mới bằng cách thay đổi thời điểm.
- LOC vật lý / số hàm AST: `vision.py` **1.845/76 → 1.830/77**; toàn `source/vision/` **3.468/137 → 3.445/139**; first-party `source/` + `runtime/run_bot.py` **29.924/1.387 → 29.901/1.389**.
- CC theo audit: `Vision.__init__` **30→27**, `load_digit_templates` **7→4** (helper **5**), `is_home_village` **16→14**, `village_covered` **8→7**, `read_builders_free` **26→25**, `check_pixel` **8→2**, `pixel_distance` **6→1** (helper chung **6**). Matcher công khai **15→1**, thân dùng chung mới **17**, thay cho matcher cũ + `_marker_lit` **4**; không tính việc chuyển thân hàm là giảm CC.
- Dune **106 module**, symbol **1.355→1.357**; **0 cycles / 0 upward / 0 blocker mới hoặc nặng hơn**; duplicate exact/renamed/near **2/3/18**, unused imports **4**, dead **7 (6 documented)** giữ nguyên. Báo cáo state ownership trùng sau khi bỏ số dòng dịch chuyển. Cảnh báo kích thước Vision không còn; các cảnh báo cũ khác giữ nguyên. Không cập nhật baseline.

#### Trước/sau trên cùng MEmu native 860×732 / 160 DPI

Vision/OCR dùng **cùng 8 PNG RAW thật** chụp ở preflight; ảnh được lặp cho các mẫu xử lý. Capture + decode đo live riêng, không dùng lại dữ liệu PNG cũ. Thời gian ms, p95 nearest-rank; kho là một mẫu gồm 128 lần gọi để tránh nhiễu đồng hồ.

| Phép đo | n / warmup mỗi lượt | Trước: median · p95 · min–max | Sau: median · p95 · min–max |
|---|---:|---:|---:|
| ADB PNG capture + decode | 8 / 1 | 1200,45 · 1643,45 · 1009,01–1643,45 | 1411,84 · 1577,40 · 1005,24–1577,40 |
| Template loading (Vision init, gồm nạp OCR) | 8 / 2 | 322,50 · 455,36 · 290,66–455,36 | 358,83 · 462,73 · 297,16–462,73 |
| Template matching 4 dấu | 32 / 4 | 2,172 · 3,665 · 1,780–3,802 | 2,340 · 3,474 · 1,448–3,760 |
| Home detection | 32 / 4 | 4,963 · 7,730 · 3,477–8,002 | 2,987 · 4,415 · 2,148–5,995 |
| OCR Gold/Elixir/Dark | 32 / 4 | 12,396 · 19,013 · 8,608–19,855 | 12,001 · 16,425 · 9,551–23,161 |
| Storage instant ×128 | 32 / 4 | 3,393 · 4,772 · 2,557–4,831 | 3,327 · 5,380 · 2,477–5,871 |
| Home detection + OCR, Debug OFF | 8 / 2 | 19,307 · 21,183 · 16,773–21,183 | 15,835 · 17,830 · 13,955–17,830 |
| Home detection + OCR, Debug ON, RAW/Overlay | 8 / 2 | 218,454 · 226,405 · 206,073–226,405 | 222,048 · 250,301 · 196,488–250,301 |

Home detection giảm median trong phép đo này, phù hợp số phép match thực tế giảm một nửa. Chênh lệch capture **INCONCLUSIVE**: probe riêng đi lên trong khi median batch 6 ảnh đi xuống (**1272,26→1033,19 ms**); capture backend không đổi. Các chênh lệch còn lại chưa đủ để kết luận tăng tốc, không suy ra tốc độ toàn bot.

#### Kết quả kiểm chứng và giới hạn

- **PASS:** `validate.bat`, `validate_runtime.bat --port 21523 --samples 6` đều exit **0** trước/sau. ADB thật `127.0.0.1:21523`, **6/6** frame native mỗi lượt, Vision nhận làng chính, Debug Log + RAW/Overlay đạt; `git diff --check` exit **0**.
- **PASS:** JSON trước/sau trùng toàn bộ trên **8/8** RAW: Gold **8.133.082**, Elixir **7.092.608**, Dark **310.000** (đối chiếu HUD bằng mắt); builder free **1**; kho instant **false/false/true**; 94 pixel checks, bar ratios, kích thước và trạng thái làng/không che không đổi. Bốn mẫu `attack_button`, `build_button`, `shop_button_home`, `magic_items` khớp tọa độ **(64,707)/(797,675)/(810,369)/(700,694)** ở frame đầu, bốn điểm NCC khoảng **0,99996–0,99998**, từng điểm và tọa độ giống nhau trước/sau. Hash **275** template chung, **25** mẫu UI digit và **20** mẫu battle digit giống nhau; **40/40** PNG debug RAW/Overlay mỗi lượt đo (gồm warmup) khớp checksum trước/sau. Không đưa ảnh/log/JSON generated vào Git.
- **PASS:** GUI production mở và Close idle **3/3** bằng `runtime/run_bot.py` (2 `pythonw.exe`, 1 `python.exe`), cả launcher và GUI đều exit **0** mỗi lượt. Có `form ready`, diagnostics `[LAUNCH]`, faults **0 byte**; worker không chạy. Stylesheet Activity Log ngoài phạm vi M6.2.
- **NOT_RUN:** trận đấu, Builder Base, popup thực và storage tooltip chưa quan sát trong đợt này; Close khi worker chạy, watchdog live, auto-restart và phân biệt timer từ phiên worker cũ/mới chưa được kiểm chứng. Không suy từ HUD sang các detector khác. Không có lỗi chặn trong phạm vi đã chạy; không làm M6.3.

### M6.3: GUI PySide6, checkbox và Activity Log

- **Mốc:** `d0036cde85b955688be86f521a9809ad287c51db` trên `lvmai/custom-ui-fixes`; working tree sạch lúc preflight. Commit phase: `refactor: simplify GUI widgets and settings binding` (chỉ push khi đủ gate).
- **Activity Log:** bỏ đúng một dấu `}` thừa trong literal của `QTextEdit`, giữ nguyên màu và theme; không tắt cảnh báo Qt. Rà 32 lời gọi `setStyleSheet` trong form/widgets, không thấy lỗi cân bằng ngoặc khác. Biến màu không dùng trong renderer log đã bỏ; chuỗi log, giới hạn, scrollbar và đường đi tín hiệu không đổi.
- **Hai cây checkbox:** Building/Hero và Clan Games dùng chung hàm tạo category và đồng bộ checkbox con. Giữ nguyên widget, lưới hai cột, khoảng cách, chữ, tab, signal blocking và một callback sau thao tác Select All. Giữ riêng tính parent và serializer: Building/Hero còn `other`, có category không có con, encode chọn rỗng bằng `none`; Clan Games giữ xử lý `all(empty)` và quy ước chuỗi rỗng hiện có. Widget không đổi sang tri-state. Không đổi default, schema, config timing, profile hoặc locking.
- **Timer:** lần refresh SharedPrefs sau 600 ms gắn với QObject cửa sổ; timer poll dừng và giải phóng bằng `deleteLater()` khi hoàn thành, không đổi chu kỳ 150 ms; timer thống kê 1 giây dừng khi Close được chấp nhận. Không thêm signal, timer hay thread runtime. Giữ `_remote_bridge` queued, ownership của worker, Stop latch, `user_stop`, `_stopping`, `_close_pending`, Qt shutdown và diagnostics. Hai đường báo Stopped không tương đương vì một đường có thể chạy khi QThread vẫn báo đang chạy. Không mở rộng sang auto-restart, Debug Attack hoặc runtime teardown active.
- **Ngoài phạm vi thay đổi:** factories cấu hình chung, `BOT_CONFIG_LOCK`, coercion/inheritance, kết xuất stats, screenshot/preview/ROI, Template Tool lưu file, ONNX/OCR, ADB backend, gameplay và cập nhật ứng dụng giữ nguyên. Các công cụ chụp vốn dùng chung đường lấy ảnh, nhưng có handling lỗi/vòng đời khác nhau, không gộp.

| Đo trước → sau | Kết quả |
|---|---|
| `form_window.py` LOC / hàm | **1.946 / 104 → 1.893 / 103** |
| `crb/` LOC / hàm | **7.441 / 307 → 7.388 / 306** |
| `ui/` LOC / hàm | **238 / 15 → 238 / 15** |
| First-party `source/` + `runtime/run_bot.py` | **29.901 / 1.389 → 29.848 / 1.388** |
| CC form | Hai builder **3 + 3 → 3**; hai sync **14 + 12 → 6 + 4**, helper sync **7**; Close **6→6**, poll **3→3** |
| Điểm gọi `connect` tĩnh | form **43→41**, `crb/` **111→109**, first-party **114→112**; số kết nối runtime của từng cây giữ nguyên theo construction |
| Điểm tạo timer form | Hai `QTimer`, một `singleShot`, giữ nguyên; timer hoàn thành/Close được dọn |
| Widget con thực ở cùng trạng thái | **745→745**, số theo từng class, label và hình học control nhìn thấy ở **8/8 tab chính** trùng trong đối chiếu Qt |
| Audit Dune | **106 module / 1.357 symbol**, **0 cycles / 0 upward / 0 blocker mới/nặng hơn**; duplicate exact/renamed/near **2/3/18→2/3/17**, unused **4**, dead **7** (6 documented); state ownership trùng sau khi bỏ số dòng; không đổi baseline. Kết quả nhóm layout giống nhau vẫn có thể hiện dạng info `GUI_BOILERPLATE`. |

#### Kiểm tra ứng dụng

- **PASS gate tĩnh:** `validate.bat` exit **0** trước/sau, `git diff --check` exit **0**.
- **PASS production `runtime/run_bot.py`:** trước/sau đều **3/3** cửa sổ native hiển thị và WM_CLOSE khi idle; mỗi lượt chạy hai `pythonw.exe` và một `python.exe`; GUI lẫn launcher đều exit **0**. Có `form ready`, diagnostics `[LAUNCH]`, faults **0 byte**, không khởi động worker. Cảnh báo stylesheet Activity Log **4→0 mỗi lần mở**.
- **PASS so ảnh mặc định:** chụp cửa sổ production đang hiển thị, trước/sau đều **536×789**, **0/422.904 pixel đổi**. Đối chiếu Qt bổ sung chuyển 8 tab, cùng class/label/geometry. Hai cây khớp kết quả nạp lựa chọn rỗng, `none`, category, child và token lạ, các thao tác Select All/child và giá trị lưu trên instance tạm. Sau Close, stats timer từ active trên bản cũ thành inactive trên bản mới.
- **Đo startup/RSS, INCONCLUSIVE:** 3 lượt mỗi bên. Từ launch đến cửa sổ hiện (ms): **1627 / 1719 / 1938 → 1924 / 2675 / 2333**; median **1719→2333 ms**. Idle RSS median **117,6→117,5 MiB**. Không tuyên bố tăng tốc; startup sau chậm hơn trong mẫu nhỏ này.
- **PASS GUI tương tác 13/13, exit 0:** QTest trên cửa sổ PySide6 production, không mock, chạy instance tạm. Mở/chuyển đủ 8 tab cả VI và EN; cả hai cây Select All/child + dependency; chọn profile tạm, checkbox tường bật spin, spin **91→96**, Attack Directions **2**; Save và đổi profile rồi nạp lại đúng JSON, Global không đổi. Activity Log append đúng; 13 nhãn thống kê idle bằng 0; Debug enabled/log và cap **201** lưu đúng. Template Tool mở/đóng không capture. Đổi **VI→EN→VI** qua GUI dựng 3 cửa sổ, timer stats cũ dừng. **14/14** callback nền an toàn hoàn thành, QObject timer con **2→2**, không tích tụ. Không có cảnh báo Qt.
- **PASS MEmu/OCR:** kiểm lại sau khi HUD làng chính hiển thị, `validate_runtime.bat --port 21523 --samples 6` exit **0**. ADB thật `127.0.0.1:21523`, **6/6** ảnh **860×732 / 160 DPI**, median chụp + giải mã **1.394,64 ms**; Vision nhận làng chính, Debug Log và RAW/Overlay đạt. Đọc trực tiếp `Vision.read_loot` trên RAW của batch và đối chiếu HUD: Gold **7.402.063**, Elixir **6.526.884**, Dark **303.424**; cả ba khớp. Ba lượt trước exit **3** do chưa có HUD làng chính đủ điều kiện OCR; đã thấy popup “Anyone there?” trong lượt đầu. Không gửi thao tác vào game.
- **NOT_RUN có chủ ý:** Start/Pause/Resume/Stop, Close khi worker active, Debug Attack thật, auto-restart/phiên worker cũ-mới, đánh trận và đổi tài khoản. Không dùng idle Close thay thế các phép kiểm này.

## 13. Lộ trình còn lại

1. Giữ gate tĩnh sau M3 và kiểm output không làm `reports/` bẩn.
2. Chỉ chạy lifecycle Start/Pause/Resume/Stop/Close worker active khi phạm vi an toàn được duyệt.
3. Đo riêng auto-restart đang chờ và Stop/Close; ghi exit từng tiến trình, không suy từ idle.
4. Kiểm package Unix và vendor fallback trên môi trường sạch khi cần; không thay runtime contract.
5. Muốn tiếp tục Win32 phải có matrix host/giả lập thật ở nhiều DPI/state, freshness và soak; không gắn production trước khi đủ chứng cứ.
6. M3 đã xong; nếu có phase sau, chỉ bắt đầu khi người dùng yêu cầu riêng.
7. Với các phase tiếp theo, tiếp tục giữ `runtime/run_bot.py`, path, profile, tài nguyên, tọa độ, OCR, ONNX và vendor ngoài scope.
8. Không tự merge, force-push hay mở rộng sang gameplay.

## 14. Commit và cách đọc bằng chứng lịch sử

| Commit | Nội dung |
|---|---|
| `4206fb2`, `63def14` | Engineering Harness và Phase 2 |
| `7df7fb7`, `7d52cdc`, `d002da7` | Audit verification, Dune/state ownership và vòng đời cũ |
| `57d488b`, `c684113`, `dddb0c5` | Quality gate checker, lifecycle và config safety |
| `cc598b6`, `ae791ff`, `6e52b57`, `f0f92ea`, `1dac7ac` | ONNX/AllTroops, safety và phân bố |
| `de96fa2`, `b611b67` | Native 860×732 và vòng làng chính |
| `389395f`, `66a8d39`, `85c34e0`, `b5d2853`, `d88d832` | MyBot đối chiếu và Migration M1 |
| `4dd428c` | Migration M2 emulator |
| `9fe0d26` | Unified Debug |
| `15b7022`, `0b88d9b`, `0538ab9`, `52ff090` | Nghiên cứu Win32 và module standalone |
| `c424627` | Làng chính, game flow, OCR kho/tường, quà trận và các template |
| `95939cb` | Full Repository Audit ngoài phạm vi source |
| `6a25798` | M2.5 recovery, W5 correctness, sửa phân loại bằng chứng |
| `010b178` | Test Cleanup, ADB đọc-only và native Close idle |
| `e41155c` | M4: đơn giản hoá runtime lifecycle và recovery ownership |
| `db2d0e4` | M5: bỏ vendor uiautomator2, dùng gói pip |
| `245d6f9` | M6.1: bỏ scratch log khỏi Git (giữ bản local) |
| `787d9cd` | M6.1: đơn giản hoá điều phối main và logic lõi |

Mốc `010b178` giữ 37 báo cáo Markdown trước hợp nhất. Dùng `git ls-tree -r --name-only 010b178 -- reports` để liệt kê.
Ví dụ đọc bản gốc từ lịch sử mà không phục hồi snapshot vào checkout:

```text
git show 010b178:reports/FULL_REPOSITORY_INVENTORY.md
git show 010b178:reports/FULL_REPOSITORY_MIGRATION_PLAN.md
git show 010b178:reports/RUNTIME_CODE_AUDIT.md
git show 010b178:reports/VENDOR_DEPENDENCY_AUDIT.md
git show 010b178:reports/QUALITY_GATE_RECOVERY_M2_5.md
git show 010b178:reports/LIVE_VALIDATION_TRANSITION.md
```

Tên file trong các lệnh trên là **đường dẫn ở commit lịch sử**, không phải tài liệu còn nằm trong checkout.
