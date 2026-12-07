# 02. Nhận diện màn hình và OCR

[Về tổng thể](../LUONG_HOAT_DONG.md)

## Ảnh đi qua những lớp nào

`adb.screenshot()` lấy frame Android. `Vision.grab()` cung cấp frame cho các tác vụ. `fixed_points.py` giữ vùng màn hình và các điểm bấm, còn `ocr_regions.py` đặt tên vùng OCR kèm model và kiểu hậu xử lý. Một vùng đọc và một điểm bấm có mục đích khác nhau. Đổi kích thước giả lập ảnh hưởng đến cả hai.

| Câu hỏi | Lớp trả lời |
| --- | --- |
| Đang ở làng, màn đối thủ, popup hay kết quả? | Template UI, vùng tìm kiếm và một số kiểm tra pixel |
| Bao nhiêu vàng, elixir, dark, thợ hoặc quân? | Model OCR theo vùng và theo kiểu chữ |
| Kho đã đầy hay chưa? | `storage_checks` và trạng thái theo dõi ở Vision |
| Ô quân là đơn vị gì? | Template thẻ quân, độc lập với bước đọc số lượng |
| Có thể thả quân ở đâu? | Bộ định vị vùng triển khai của chiến thuật |

## Ba đường đọc số cần phân biệt

- **HUD làng** dùng `Vision.read_loot()` và hiện trả về bộ ba vàng, elixir, dark. Mỗi tài nguyên ưu tiên `AutoItOcr` với model `coc-ms`. Nếu trường đó trả `None`, Vision gọi `_read_compact_home_counter()`, dùng `DigitOCR` với mẫu PNG trong `digits/home`. Có thể đọc được hai trường mà trường thứ ba vẫn thiếu.
- **Loot đối thủ** dùng `detect_loot()` qua `stable_loot_read()` trong farming. AutoIt dùng ba model `coc-v-g`, `coc-v-e`, `coc-v-de`. Nếu AutoIt có ít nhất một giá trị khác 0, nhánh này trả về và biểu diễn trường thiếu bằng 0. Nếu không có kết quả hữu ích, nó thử DigitOCR. Mã tách glyph theo mask HSV vẫn là đường dự phòng khi các reader tương ứng không khả dụng.
- **Số sau trận và HUD chuyên biệt** đi qua các hàm riêng như `read_battle_end_loot()`, `read_builders()`, `read_troop_quantity()`, `read_capacity()`. Vùng ảnh, kiểu glyph và cách xử lý thiếu dữ liệu phụ thuộc từng màn hình. Số loot đã thắng khác số loot được chào lúc tìm đối thủ.

AutoIt đối chiếu glyph luma từ `runtime/OcrSamples/`, dùng model theo kiểu chữ và xử lý riêng cho loot màu vàng sự kiện. DigitOCR tìm mẫu PNG bằng OpenCV trên crop grayscale, lọc các vị trí trùng nhau rồi ghép số theo chiều ngang. Template Tool dùng cùng lớp DigitOCR và cho chọn thư mục, vùng và ngưỡng đọc. Có thể dùng nó để đối chiếu crop, nhưng kết quả đó không thay thế kết quả AutoIt đang được ưu tiên trong runtime.

## Điều kiện hiệu chuẩn

1. Xác nhận ảnh đúng 860×732 và đúng màn đang cần đọc.
2. Chụp HUD với menu đóng nếu vùng đọc được lấy ở màn làng. Menu Build làm HUD dịch sang trái.
3. So ảnh gốc, ROI, model và kết quả thô. Phân biệt số 0 thật với `None` hoặc một chuỗi số bị thiếu chữ số.
4. Đối chiếu kết quả ở đúng bước gọi. Ví dụ farming có thể đổi một lần đọc vàng thất bại thành 0, còn điều kiện kho đầy dùng một đường khác.

Mã chính: [Vision](../../source/vision.py), [vùng OCR](../../source/ocr_regions.py), [AutoIt OCR](../../source/autoit_ocr.py), [DigitOCR](../../source/digit_ocr.py), [Template Tool](../../source/crb/template_tool.py), [kiểm tra kho](../../source/storage_checks.py).
