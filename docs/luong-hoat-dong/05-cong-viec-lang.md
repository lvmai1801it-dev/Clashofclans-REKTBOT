# 05. Công việc trong làng và chế độ phụ

[Về tổng thể](../LUONG_HOAT_DONG.md)

## Thứ tự trong làng chính

1. `HOME` kiểm tra chế độ đặc biệt, xác nhận đúng làng và chạy cổng scheduler/Smart.
2. Sau khi zoom, bot xét việc thu tài nguyên, Helper Hut, Super Troops, vật cản, thưởng và donate theo `due()`. Trong startup hiện tại, `_disable_unmigrated_chores()` tắt các cặp `due()/run()` của sáu nhóm này vì chưa chuyển đủ tọa độ/template sang 860. Các lối gọi riêng như `donate.run_only()`, xử lý popup thưởng hoặc kiểm tra collector khi thiếu vàng là những nhánh khác.
3. Bot chạy nâng cấp nếu đến lịch, rồi kiểm tra đổi tài khoản. Sau đó lần lượt xét Clan Games, War/CWL, Clan Capital, Builder Base, tường và đội quân. Nhánh nào chiếm lượt có thể quay lại HOME trước khi multiplayer bắt đầu.

## Nâng công trình, tướng, lab, pet và trang bị

`upgrades.run()` xét từng tab theo cấu hình và lịch. Bot mở menu, đọc trạng thái thợ/slot, tìm các thẻ có thể nâng và kiểm tra loại mục được phép. Với công trình/tướng, tên và mẫu thẻ giúp xác minh đúng mục. Bot kiểm tra khả năng chi trả, cửa sổ xác nhận và dấu hiệu giá gem trước khi bấm. Một số lựa chọn Smart sắp lại ưu tiên và có thể bảo vệ tướng khi đang War. Các công cụ debug/dry run giúp kiểm tra nhận diện mà không mua nâng cấp.

## Nâng tường

- `walls.upgrade_walls()` đọc vàng/elixir với menu đã đóng. Bot dùng dung lượng kho và `WALL_START_FILL_PERCENT` / `WALL_STOP_FILL_PERCENT` để xét điều kiện bắt đầu và mức tài nguyên muốn giữ. Khi cả hai đủ điều kiện, vàng được ưu tiên.
- Bot tìm Wall trong menu, xác minh thẻ/nút, chọn tài nguyên và kiểm tra cửa sổ xác nhận trước khi mua. Nhánh hiện tại đo chênh lệch tài nguyên sau lần nâng để theo dõi chi phí, do font giá trên nút tường chưa đọc ổn định. Có giới hạn số lượt mỗi lần ghé và thời gian chờ trước khi tìm lại nếu không còn tường.
- Đây là một trạng thái riêng trước khi chọn quân/tìm trận. Nếu OCR hoặc thao tác xác minh thất bại, theo dõi log `[WALL]` để biết bước nào bị bỏ qua.

## Chế độ và sự kiện

| Nhánh | Vai trò |
| --- | --- |
| Clan Games | Chọn/quản lý thử thách, có thể chỉnh tạm quân hoặc yêu cầu quân để đáp ứng thử thách. Farming có nhánh phục hồi đội quân gốc. |
| Builder Base | Ghé theo lịch hoặc chạy `BB_ONLY`. Nhận diện làng phụ, vào battle, xử lý trận nhiều giai đoạn và đọc kết quả. Chuyến ghé thường quay về làng chính. |
| Ranked | Được xét khi mở Battle. Có thể đăng ký hoặc vào trận Ranked, có cấu hình chiến thuật riêng và quay lại HOME sau trận. |
| War / CWL | Được xét ở HOME khi cấu hình và lịch phù hợp. Nhánh War có bộ chọn mục tiêu và dùng các module chiến thuật đã đăng ký. |
| Clan Capital | Nhánh raid cuối tuần với điều kiện kích hoạt riêng. |
| Donate only | Chạy nhánh donate chuyên biệt tại HOME qua scheduler, không qua tìm đối thủ multiplayer. |

Mã chính: [upgrades](../../source/upgrades.py), [walls](../../source/walls.py), [Clan Games](../../source/clangames.py), [Builder Base](../../source/builder_base.py), [Ranked](../../source/ranked.py), [War](../../source/war.py), [Capital](../../source/capital.py), [Donate](../../source/donate.py).
