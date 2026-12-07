# 06. Hồ sơ, lịch chạy và phục hồi

[Về tổng thể](../LUONG_HOAT_DONG.md)

## Cấu hình được lấy từ đâu

| Nguồn | Trách nhiệm |
| --- | --- |
| `source/defaults.py` | Giá trị mặc định và các thiết lập runtime |
| `runtime/profiles/config.json` | Cấu hình global, gồm địa chỉ giả lập và các giá trị làm nền cho hồ sơ |
| `runtime/profiles/<tên>/config.json` | Giá trị dành cho tài khoản đang chọn |
| `runtime/profiles/active_profiles.json` | Danh sách hồ sơ và trạng thái bật/tắt để luân phiên |
| `runtime/bot.config` | Tùy chọn ứng dụng như mục giao diện và trạng thái cấu hình emulator |

`ConfigManager.load(profile)` bổ sung mặc định và chồng cấu hình tài khoản lên cấu hình global. `SettingsStore` nối Form với lớp đọc/ghi đó. Hồ sơ đang sửa trên Form và hồ sơ đang chơi trong `main.active_config` là hai trạng thái có thể khác nhau. Đường dẫn runtime có thể thay đổi theo instance.

## Khi nào đổi tài khoản

- Vòng ngoài kiểm tra thời lượng chơi hoặc nhận yêu cầu `PROFILE_SWITCH` từ farming. HOME có thể yêu cầu đổi khi kho đầy hoặc hết thời gian. Quy tắc thợ bận hiện còn xét cờ kho đầy đã tính ở nhánh trước. Nếu sau trận bật `SWITCH_AFTER_ATTACK` và có Multi Village, bot cũng yêu cầu đổi.
- `ProfileManager.switch_to_profile()` thử đường shared preferences khi có bản lưu phù hợp và quyền cần thiết, sau đó có đường dự phòng qua giao diện Supercell ID. `main` chỉ cập nhật chỉ số hồ sơ và thời điểm bắt đầu lượt sau khi đổi thành công.
- Khi mọi hồ sơ đều được xác nhận đầy kho, farming có thể trả `STOP_BOT`. Trong vòng ngoài hiện tại tín hiệu này dẫn tới chờ **30 phút**, xóa trạng thái xác nhận kho đầy rồi thử lại. `END_CONDITION` mới là nhánh kết thúc phiên theo điều kiện chạy.

## Lịch chạy

`scheduler.gate()` xét điều kiện kết thúc theo thống kê trước, rồi xét giờ hoạt động và nghỉ ngẫu nhiên. Nghỉ ngẫu nhiên chỉ được xét khi Multi Village tắt. Khi cần nghỉ, scheduler có thể đóng game và trả `RECOVERY` sau thời gian chờ để mở lại. Cổng scheduler cũng được gọi trong Builder Base only và Donate only.

## Khi mất trạng thái

1. Một số màn có cơ chế tự thoát, ví dụ đóng popup, về nhà từ Builder Base hoặc thoát màn mây trước khi thử tìm lại.
2. Watcher popup và vòng ngoài xử lý các nhóm như mất kết nối, bất hoạt, thiết bị khác vào tài khoản, game đang tải hoặc bảo trì. Nhánh lỗi nặng có thể lưu hồ sơ hiện tại để dùng khi khôi phục.
3. Khi farming trả `RECOVERY`, `main` gọi `recovery.run()`. Tùy màn hình và cấu hình, có thể thử Smart rescue trước. Nếu cần, recovery đóng và mở lại game rồi trả quyền cho vòng ngoài.
4. Nếu worker thoát bất thường, launcher có thể gọi Start lại theo `--auto-restart`. Đây là lớp khác với recovery trong lúc worker vẫn sống.

Mã chính: [ConfigManager](../../source/profiles/config_manager.py), [SettingsStore](../../source/crb/store.py), [ProfileManager](../../source/profiles/profile_manager.py), [shared preferences](../../source/profiles/shared_prefs.py), [scheduler](../../source/scheduler.py), [recovery](../../source/recovery.py), [popup watcher](../../source/error_popup_watcher.py).
