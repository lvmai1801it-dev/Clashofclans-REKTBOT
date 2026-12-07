# 04. Chiến thuật, triển khai và kết quả

[Về tổng thể](../LUONG_HOAT_DONG.md)

## Chọn cách đánh

Trong `ATTACKING`, farming lấy `SELECTED_ATTACK_STRATEGY` và tra module. `LOOTMAX_ENABLED` ghi đè lựa chọn bằng Loot Maxxing. Nếu tên chiến thuật không tìm thấy, fallback là Electro Dragon. Mỗi module có điểm vào `run_attack(adb, vision, active_config)`. Một số chiến thuật trả tên cách đánh thực tế để thống kê đúng.

| Chiến thuật | Cách tìm điểm và thả |
| --- | --- |
| Dragon / Electro Dragon | Hai tên cấu hình gọi chung `run_air_attack()`. Chọn cạnh, dàn quân chính, Rider/Balloon và quân sự kiện, triển khai tướng/máy công thành rồi dùng phép. Có thể chuyển sang loại rồng thực sự có trong thanh quân. |
| AllTroops | Đọc các thẻ, chọn điểm từ vòng triển khai và phân bố quân/tướng theo logic của chiến thuật. Có nhánh kiểm tra thẻ chưa có ảnh mẫu và thẻ nằm ngoài phần thanh đang thấy. |
| Loot Maxxing | Trải quân qua các cạnh, đưa tướng và máy công thành từ hướng khác, chia phép theo đường quân/tướng hoặc vùng Town Hall. Sau khi thả xong, chiến thuật có logic chờ mục tiêu sát thương và sao. |
| CSV / chiến thuật theo script | `csv_script.py` đọc và chạy các lệnh trong kịch bản. `scripted.py` đăng ký thêm các chiến thuật có kịch bản theo cùng điểm vào. |

## Nhận diện và thả quân

1. `detect_tabs()` nhận diện tâm thẻ trên ảnh. Bước đọc số lượng xây snapshot để chiến thuật ra quyết định. Tâm thẻ và điểm thả ngoài bản đồ là hai nhóm tọa độ.
2. Điểm tham chiếu có thể là Town Hall, tâm bản đồ dự phòng hoặc hướng tiếp cận do Smart chọn. Tùy chiến thuật, bot dùng cạnh bản đồ, đường đỏ hoặc vòng điểm triển khai.
3. Ở đường gọi `deploy_zone.deploy_ring()`, bot thử model ONNX cho vùng cấm, che các vùng UI, rồi lấy điểm bên ngoài biên vùng cấm. Nếu thiếu điểm phù hợp, nó thử biên đỏ rồi các cạnh dự phòng. ONNX cung cấp điểm ứng viên. Chiến thuật vẫn quyết định quân nào đi trước, thả bao nhiêu và dàn ra sao.
4. Sau lời gọi chiến thuật, farming thử quét quân còn sót. Với chiến thuật khác Loot Maxxing, nó còn có nhánh thử chơi thẻ khuất. Loot Maxxing xử lý thẻ khuất trong luồng riêng.

## Từ lúc thả xong đến khi trở về làng

`IN_BATTLE` theo dõi màn hình để phát hiện kết quả, xử lý thao tác kết thúc và điều kiện timeout. `battle_end.check()` là điểm tra cứu cho các quy tắc kết thúc chủ động, dựa trên cấu hình và tín hiệu như sát thương, sao hoặc mức thay đổi loot. Sau khi xác nhận kết quả, farming cập nhật `Stats`, gọi hook Smart, nhận thưởng nếu có hoặc bấm Return Home. Luồng sau đó quay lại HOME hoặc đổi tài khoản khi cấu hình yêu cầu.

Mã chính: [air_dragon](../../source/attack/air_dragon.py), [alltroops](../../source/attack/alltroops.py), [lootmax](../../source/attack/lootmax.py), [CSV](../../source/attack/csv_script.py), [điểm thả](../../source/attack/deploy_zone.py), [thao tác thả](../../source/attack/attacklogic.py), [kết thúc trận](../../source/battle_end.py).
