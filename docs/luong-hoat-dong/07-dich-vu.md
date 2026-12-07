# 07. Smart, điều khiển từ xa và cập nhật

[Về tổng thể](../LUONG_HOAT_DONG.md)

## Smart được gọi ở đâu

| Hook | Tác dụng khi tính năng tương ứng bật |
| --- | --- |
| `on_home()` | Đọc tình trạng kho, cập nhật sổ tài nguyên, chạy kiểm tra mẫu sau khi game đổi phiên bản và có thể yêu cầu chờ khi kho đầy |
| `on_search_loot()` | Ghi nhận loot được chào, xét khả năng tiêu tài nguyên, dữ liệu đánh trước đó và chi phí Next để quyết định bỏ qua |
| `on_battle_end()` | Ghi kết quả và dữ liệu học, cập nhật thống kê kinh tế, lưu replay hoặc gửi thông báo theo cấu hình |
| `entry_point()` | Đề xuất điểm tham chiếu để chọn hướng vào nếu bật đọc biên đỏ |
| `on_lost()` / `heal()` | Thử tìm lại đường về làng hoặc sửa một template khi chức năng tương ứng được bật |

Các hook được gọi tại điểm cụ thể trong luồng chính. Cấu hình quyết định hook nào có tác dụng. Ví dụ lọc Smart được xét trước XP farming trong nhánh tìm đối thủ thông thường.

## Telegram, Web và nhiều giả lập

Khi Form khởi tạo, nó đăng ký các thao tác Start/Stop/Pause/Resume, hàm đọc cấu hình và trạng thái worker vào `smart.service`. Telegram và Web đi qua lớp điều khiển này. Signal của Qt chuyển lệnh về thread giao diện để gọi cùng thao tác như các nút trên Form. Form cập nhật dịch vụ khi lưu thay đổi liên quan.

Telegram phụ thuộc cấu hình token/chat. Web mặc định phục vụ trên localhost, chỉ cho mở LAN theo điều kiện mật khẩu đã cấu hình. `--headless` chạy Form qua Qt offscreen và yêu cầu bật Web. `smart.farm` có đường chuẩn bị và mở tiến trình riêng cho từng tên instance/cổng ADB. Mỗi tiến trình dùng thư mục dữ liệu riêng qua `CRB_INSTANCE_DIR`. Đây là khác biệt với Multi Village, nơi một bot thay phiên tài khoản trên một giả lập.

## Cập nhật và khôi phục phiên bản

1. `updates.client` tìm phiên bản và tải gói. Sau kiểm tra gói và manifest, nội dung được giải nén vào staging.
2. Client chuẩn bị yêu cầu và mở tiến trình updater riêng. Engine đợi ứng dụng cũ đóng, lưu backup và áp dụng các file mới. Nếu requirements đổi, lượt cập nhật có thể chuẩn bị lại phụ thuộc.
3. Engine mở ứng dụng mới và kiểm tra tín hiệu khởi chạy. Nếu khởi chạy thất bại, bản trước có thể được khôi phục. Ở lần mở app tiếp theo, `startup_hook()` xử lý cập nhật dang dở trước khi GUI được import.
4. Cấu hình hồ sơ, log và dữ liệu ngoài phạm vi manifest thuộc runtime riêng. Các file ứng dụng bị thay thế hoặc xóa có bản backup để hỗ trợ Undo.

## Công cụ hỗ trợ đọc và kiểm tra luồng

- **Template Tool** dùng ảnh ADB hoặc ảnh đã lưu để cắt mẫu, đo vùng và đọc thử DigitOCR. Nó hữu ích khi cần xác minh ROI chính xác ở 860.
- **Upgrade Debug/Crop** giúp xem mục trên menu nâng cấp; **Debug Attack** hỗ trợ quan sát luồng tấn công tách khỏi phiên farming thông thường.
- **CI smoke** mở Form ngoài màn hình và kiểm tra import, khả năng mở cửa sổ và nối lệnh remote ở mức mô phỏng. Bài kiểm tra đó không xác nhận OCR, luân phiên tài khoản hay trận đánh trên giả lập thật.

Mã chính: [hook Smart](../../source/smart/__init__.py), [điều khiển chung](../../source/smart/service.py), [Telegram](../../source/smart/remote.py), [Web](../../source/smart/webdash.py), [nhiều instance](../../source/smart/farm.py), [client cập nhật](../../source/updates/client.py), [engine cập nhật](../../source/updates/engine.py), [CI smoke](../../tools/ci_smoke.py).
