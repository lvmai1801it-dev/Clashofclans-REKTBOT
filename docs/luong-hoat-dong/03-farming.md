# 03. Vòng farming

[Về tổng thể](../LUONG_HOAT_DONG.md)

`main.main()` gọi `farming.run_farming()` sau khi ổn định game và kiểm tra hồ sơ. Vòng farming giữ các biến tạm như đội quân đã chọn, menu Battle đã mở, số đối thủ đã bỏ qua và số lần retry. Vòng ngoài xử lý đổi tài khoản, phục hồi và kết thúc phiên.

| Trạng thái | Bot làm gì | Chuyển tiếp thường gặp |
| --- | --- | --- |
| `HOME` | Xác minh làng, xử lý lệch màn hình, kiểm tra lịch/Smart, làm việc trong làng và xét đổi tài khoản | `UPGRADE_WALLS`, `CHOOSE_ARMY` hoặc `READY_TO_ATTACK` |
| `UPGRADE_WALLS` | Đọc kho, tìm tường và xác nhận nâng khi đủ điều kiện | Chọn quân hoặc tiến tới Battle |
| `CHOOSE_ARMY` / `ARMY_DROPDOWN` / `ARMY_BARS` | Mở chọn đội quân, chọn slot/preset nếu cần | `READY_TO_ATTACK` |
| `READY_TO_ATTACK` | Kiểm tra vàng, mở Battle, xử lý nhánh Ranked nếu cần, bấm Find a Match, xử lý My Army và bấm Attack | `SEARCHING` |
| `SEARCHING` | Đọc loot đối thủ, đánh hoặc bấm Next | `ATTACKING`, tiếp tục tìm hoặc quay về làng |
| `ATTACKING` | Chọn và chạy chiến thuật, thử triển khai quân còn sót hoặc thẻ khuất | `IN_BATTLE` hoặc `RECOVERY` |
| `IN_BATTLE` | Đợi kết quả, xem điều kiện kết thúc sớm và xử lý tình huống chờ quá lâu | `BATTLE_END`, về làng hoặc phục hồi |
| `BATTLE_END` | Đọc loot/sao, cập nhật Stats, xử lý thưởng hay Return Home | `HOME` hoặc `PROFILE_SWITCH` |

## Tại sao bot dừng ở bước vàng

Hàm nội bộ `s()` đọc vàng ở làng trước khi mở Battle. Nó thử tối đa ba frame mỗi đợt và có thể xử lý màn thưởng che HUD. Vàng dưới **1.700** kích hoạt nhánh tìm mẫu collector và đọc lại. Nếu vẫn thấp, bot đợi **180 giây** trước lần kiểm tra tiếp. Lỗi nhận diện làng có thể trả `None`. Nếu nhận diện được làng nhưng vàng OCR liên tục trống, hàm đọc con có thể trả 0. Xem các log `raw_gold` để phân biệt.

Hiện tại hai vị trí mở Battle gọi `s()` rồi bỏ qua giá trị trả về. Do đó `RECOVERY` từ riêng hàm này không tự chuyển quyền phục hồi lên vòng ngoài. Cờ `low_gold_recovery`, nếu còn bật khi đọc được loot đối thủ, cho phép đánh trận đó mà bỏ qua bộ lọc.

## Thứ tự chọn đối thủ

1. Đọc loot ổn định. Nếu lần đọc thất bại, thử Next. Nếu cả ba khoản bằng 0, đợi và kiểm tra popup.
2. Nếu còn cờ phục hồi thiếu vàng, chấp nhận trận và xóa cờ.
3. Cho Smart quyền đề xuất bỏ qua. Sau đó xét XP farming.
4. So cả ba khoản với `ATTACK_MIN_GOLD`, `ATTACK_MIN_ELIXIR`, `ATTACK_MIN_DARK`. Mã còn chấp nhận khi riêng vàng hoặc elixir của đối thủ đạt **2 triệu**, kể cả khi bộ lọc ba khoản chưa đạt.
5. Nếu không đạt, bấm Next. Khi tìm trận bị treo trên màn mây, bot thử nút Return Home có mẫu nhận diện trước khi chuyển sang recovery. Popup không thể tấn công lúc này có nhánh đóng popup và chờ riêng.

Mã chính: [farming](../../source/farming.py), [main](../../source/main.py), [Vision](../../source/vision.py), [thống kê](../../source/stats.py).
