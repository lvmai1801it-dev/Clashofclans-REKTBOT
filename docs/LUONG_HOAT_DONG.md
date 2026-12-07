# Luồng hoạt động của Clash Rekt Bot

Tài liệu phản ánh mã trong workspace ngày 06/12/2026, gồm cả thay đổi đang làm. Các nhánh có điều kiện được mô tả theo mã nguồn. Thứ tự và điều kiện dưới đây chưa được xác nhận bằng một lượt chạy toàn bộ trên MEmu.

## Một vòng chạy nhìn từ giao diện

```mermaid
flowchart TD
    A["Launcher mở Form Qt"] --> B["Start tạo phiên BotWorker"]
    B --> C["main: chuẩn bị ADB và màn 860×732"]
    C --> D["Nhận diện làng, xử lý popup, chọn tài khoản"]
    D --> E["HOME: lịch chạy, Smart, công việc trong làng"]
    E --> F["Nâng tường hoặc chọn đội quân nếu cần"]
    F --> G["Battle → Find a Match → My Army → Attack"]
    G --> H{"Đọc loot và chọn đối thủ"}
    H -->|Bỏ qua| H
    H -->|Chấp nhận| I["Chạy chiến thuật và theo dõi trận"]
    I --> J["Đọc kết quả, cập nhật Stats, nhận thưởng"]
    J -->|Vòng tiếp theo| E
    J -->|Đổi tài khoản| D
    E -->|Đổi tài khoản| D
    E -->|Đạt điều kiện dừng| K["Kết thúc phiên"]
    D -->|Lỗi cần phục hồi| L["Recovery"]
    H -->|Tìm trận bị kẹt| L
    I -->|Lỗi trận hoặc chiến thuật| L
    L --> D
```

1. **Mở ứng dụng.** Launcher chuẩn bị Python và phụ thuộc. `runtime/run_bot.py` xử lý cập nhật dở, bật chẩn đoán và nối các tùy chọn khởi chạy vào Form. Chỉ mở Form chưa bắt đầu farming, trừ khi có autostart.
2. **Start.** Form gửi công việc sang `BotWorker`. Worker mở log phiên và gọi `main.main(stats)`. `main` giữ cấu hình đang chạy, hồ sơ hiện tại và vòng ngoài phục hồi.
3. **Chuẩn bị game.** ADB kết nối giả lập, tùy cấu hình xác minh độ phân giải và DPI. Bot nhận diện game, màn tải, popup và làng. `Vision` đọc ảnh, còn các mô-đun tác vụ quyết định bấm gì.
4. **Vòng farming.** `farming.run_farming()` điều phối các trạng thái làng, tường, quân, tìm đối thủ, tấn công và kết quả. Các chế độ như Builder Base only hoặc nhánh War có thể thay hướng khỏi Multiplayer.
5. **Trận đánh.** Bộ lọc ở màn tìm trận quyết định đánh hoặc Next. Chiến thuật chọn quân, mục tiêu và cách thả. Kết quả thực tế cập nhật loot, sao và số trận, rồi bot về làng hoặc đổi tài khoản.
6. **Khi có lỗi.** Nhánh hiện tại có thể tự thử lại, quay về làng hoặc báo `RECOVERY` cho `main`. Lệnh Stop và điều kiện kết thúc phiên được kiểm tra qua tầng điều khiển chung.

## Tài liệu từng phần

| Phần | Nội dung |
| --- | --- |
| [01. Launcher, giao diện và ADB](luong-hoat-dong/01-khoi-dong.md) | Khởi chạy, worker, nút điều khiển, kiểm tra màn hình và log |
| [02. Nhận diện màn hình và OCR](luong-hoat-dong/02-nhan-dien.md) | Frame, template, AutoItOcr, DigitOCR, pixel và vùng ảnh |
| [03. Vòng farming](luong-hoat-dong/03-farming.md) | Máy trạng thái, ngưỡng vàng, tìm trận và kết quả |
| [04. Chiến thuật và kết thúc trận](luong-hoat-dong/04-tan-cong.md) | Chọn chiến thuật, đọc quân, ONNX, thả quân và theo dõi trận |
| [05. Công việc trong làng và chế độ phụ](luong-hoat-dong/05-cong-viec-lang.md) | Nâng cấp, nâng tường, Clan Games, Builder Base, Ranked, War, Capital |
| [06. Hồ sơ, lịch chạy và phục hồi](luong-hoat-dong/06-ho-so-va-phuc-hoi.md) | Cấu hình, Supercell ID, đổi tài khoản, lịch và xử lý treo |
| [07. Smart, điều khiển từ xa và cập nhật](luong-hoat-dong/07-dich-vu.md) | Hook Smart, Web/Telegram, nhiều instance, cập nhật và rollback |

## Đọc log theo điểm dừng

| Dòng log | Đang ở đâu | Xem tiếp |
| --- | --- | --- |
| `form ready` | Form đã mở | Nút Start và log phiên |
| `[STARTUP] +Ns ...` | Mốc thời gian của từng bước Start | Bước nào chậm |
| `Display verified` | ADB đã xác minh màn hình | Nhận diện làng và HUD |
| `Ready after Ns (capture ..., detect ..., ocr ...)` | Làng đã sẵn sàng, kèm chi phí từng bước | Nút thắt là capture hay OCR |
| `Window covering the village detected` | Có menu Build/shop che làng | Bot tự đóng menu |
| `Reward scene handled at startup` | Snack Pack/chest che HUD | Bot tự làm qua màn thưởng |
| `Builder Base detected at startup` | Đang ở làng phụ khi Start | Bot tự về làng chính |
| `Last frame saved to logs/startup_unknown_*.png` | Hết thời gian chờ mà chưa xác định được màn | Xem ảnh để biết đang kẹt ở đâu |
| `[ZOOM] scale X target 0.92 -> confirmed` | Ảnh xác nhận camera đã đúng mốc 860 | Việc cần tọa độ bản đồ được chạy |
| `[ZOOM] zoom not confirmed by the image` | Cử chỉ zoom đã gửi nhưng ảnh không chứng minh | Collect/obstacles bị hoãn vòng này |
| `[PROFILE] <ten> ready: gold=... builders=...` | Đã đổi tài khoản và đọc lại làng mới | Dữ liệu dùng cho quyết định là của tài khoản mới |
| `Home resource counters did not settle` | Đã thấy làng nhưng chưa đọc được hai mẫu tài nguyên liên tiếp giống nhau | OCR và vùng HUD |
| `Loot not full yet` | Đang xét điều kiện đổi tài khoản | Các dòng tác vụ làng hoặc tìm trận sau đó |
| `Gold still below threshold` | Đang chờ kiểm tra lại vàng ở làng | `raw_gold` và mốc chờ 180 giây |
| `[ARMY]HUD unavailable` hoặc `[SEARCH]HUD unavailable` | `s()` trả `RECOVERY` trước khi mở Battle | Bot về luồng phục hồi, không bấm Battle |
| `Searching` hoặc `Loot bad, skipping` | Đang tìm/chọn đối thủ | Kết quả OCR đối thủ và lý do Next |
| `Attack finished, waiting for battle to end` | Chiến thuật đã trả quyền điều khiển | Theo dõi trận và màn kết quả |
| `Battle ended` hoặc `Result:` | Đọc kết quả và chuẩn bị về làng | Thưởng, Return Home hoặc đổi tài khoản |

Các tài liệu [OCR và tọa độ](OCR_AND_COORDINATES.md), [tọa độ 860](860_COORDINATES.md) và [số đo 860](860_MEASURED.md) bổ sung dữ liệu hiệu chuẩn. Khi tài liệu cũ khác workspace hiện tại, ưu tiên nhánh thực thi trong mã.
