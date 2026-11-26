# UI/UX Blueprint: Clash Rekt Bot v2.1.11 (Pure Python • Form MyBot Siêu Gọn)

> **Hướng dẫn sử dụng cho AI (GLM):** File này là đặc tả kiến trúc giao diện (UI Blueprint) dùng để refactor **Clash Rekt Bot** từ giao diện Web/Sidebar rộng sang **100% Python Desktop App (`CustomTkinter` / `ttk`)** theo phong cách cửa sổ nhỏ gọn, mật độ cao của **MyBot.run (`520x750` px)**. Toàn bộ các tab được xây dựng theo mô hình **Catalog-driven** (khai báo dữ liệu trong từ điển `CATALOG`, tự động render control và lưu đồng bộ vào `config.json`).

---

## PHẦN 1: QUY CHUẨN KIẾN TRÚC & BỐ CỤC TỔNG THỂ

### 1.1. Quy tắc thiết kế bắt buộc
- **Công nghệ:** 100% Python (`customtkinter` hoặc `tkinter.ttk`), không dùng Node.js, React hay WebView.
- **Kích thước cửa sổ:** Cố định `520x750` px (`resizable(False, False)`), đặt vừa khít cạnh cửa sổ giả lập MEmu (`860x732`).
- **Tối giản văn bản (Compact UI):** Loại bỏ hoàn toàn các đoạn mô tả dài 2–3 dòng bên dưới từng nút gạt (chuyển thành Tooltip khi di chuột vào nếu cần). Chỉ giữ tên thông số ngắn gọn (`1–4 từ`) đặt cạnh `Checkbox` hoặc `Entry` trên cùng 1 hàng (chia lưới 2 cột trong từng Group Box).
- **Khóa cấu hình an toàn:** Khi `bot_state == "RUNNING"`, tự động khóa (`state="disabled"`) toàn bộ các control cấu hình trong vùng Tab để tránh xung đột luồng.

### 1.2. Sơ đồ khung giao diện cố định (ASCII Wireframe)

```text
┌─ Clash Rekt Bot v2.1.11 (MEmu • 127.0.0.1:21523) ─────────[◄][─][□][×]─┐
│ [Nhật ký] [Tấn công] [Làng & Thợ] [Hội & Lịch] [Thống kê] [Hệ thống]   │
│ ┌────────────────────────────────────────────────────────────────────┐ │
│ │                                                                    │ │
│ │         (NỘI DUNG TỪNG TAB - CHIA GROUP BOX 2 CỘT SIÊU GỌN)        │ │
│ │                                                                    │ │
│ └────────────────────────────────────────────────────────────────────┘ │
├────────────────────────────────────────────────────────────────────────┤
│ ┌─ Điều khiển Bot (Trái) ──────┐ ┌─ Thống kê phiên & Bật nhanh (Phải)┐ │
│ │ Trạng thái: ● Tạm dừng       │ │ Chạy: 01:26:01 | Trận: 24 | * 1.1 │ │
│ │ [ ► Khởi động ] [ ▶ Tiếp ]   │ │ Vàng: 19.8M  | Dầu: 20.1M | DE:197k│ │
│ │ [ ■ Dừng Bot  ] [ Chụp ADB ] │ │ ☑ Loot 50%     ☑ Thu tài nguyên   │ │
│ │ ☑ Khóa cài đặt khi đang chạy │ │ ☑ Cày XP       ☑ Nghỉ ngẫu nhiên  │ │
│ └──────────────────────────────┘ └───────────────────────────────────┘ │
├────────────────────────────────────────────────────────────────────────┤
│ Status: MEmu 127.0.0.1:21523 • Model: deploy_zone.onnx • Ready         │
└────────────────────────────────────────────────────────────────────────┘

1.3. Khu vực cố định phía dưới (Persistent Bottom Deck)
Luôn hiển thị ở mọi tab, chia làm 2 cột:

Cột trái (Điều khiển Bot):

Nhãn trạng thái trực quan: ● Đang chạy (xanh lá) / ● Tạm dừng (vàng) / ● Đã dừng (đỏ).

Hàng 1: Nút [ ► Khởi động ] và [ ▶ Tiếp tục ].

Hàng 2: Nút [ ■ Dừng Bot ] và [ Chụp ADB ] (chụp nhanh màn hình giả lập).

Hàng 3: Checkbox ☑ Khóa cài đặt khi đang chạy.

Cột phải (Thống kê phiên & Công tắc nhanh):

Dòng 1: Chạy: 01:26:01 | Trận: 24 | Tướng nâng: 28

Dòng 2: Vàng: 19.8M (15.9M/h) | Dầu: 20.1M (16.2M/h) | DE: 197k

Lưới 2x2 công tắc nhanh (đồng bộ trực tiếp với cấu hình chính):

☑ Tối đa hóa loot 50% | ☑ Thu thập tài nguyên

☑ Cày XP: đánh mọi nhà | ☑ Nghỉ ngẫu nhiên

Thanh đáy (Status Bar): Hiển thị MEmu • 127.0.0.1:21523 và trạng thái nạp model ONNX (models/deploy_zone.onnx).

PHẦN 2: ĐẶC TẢ CHI TIẾT TỪNG TAB (ĐÃ CẬP NHẬT)
TAB 1: [Nhật ký] (Gộp Bảng điều khiển + Nhật ký hoạt động)
Group 1: Nhật ký hoạt động (Real-time Log)

Khung Textbox nền tối (#0F172A), font Consolas 9pt, chỉ đọc (state="disabled"), tự động cuộn xuống dòng mới nhất.

Định dạng dòng log: HH:MM:SS [TAG] Nội dung chi tiết (ví dụ: [BATTLE] Result: 1 star(s), loot 496035/609440/7605 (alltroops), [UPGRADE] lab: nothing free, [SCHEDULE] Taking a break...).

Có nút nhỏ góc trên khung log: [Xóa log], [Mở file log].

Group 2: Kết quả Sao & Hiệu suất phiên

Hiển thị 4 thẻ đếm sao trên 1 hàng ngang: ☆ 0 SAO: 4 | ★ 1 SAO: 18 | ★ 2 SAO: 1 | ★ 3 SAO: 1.

Hiển thị 3 thẻ sản lượng farm/giờ: Vàng: 15,985,214 / giờ | Tiên dược: 16,236,429 / giờ | Hắc ám: 159,401 / giờ.

TAB 2: [Tấn công] (Chia 3 Sub-tabs để không phải cuộn chuột)
Sub-tab 2.1: [Chiến lược & Loot 50%]
Group 1: Tối đa hóa loot 50% (Lưới 2 cột)

loot50_enabled (Checkbox): Bật Tối đa hóa loot 50% (Ghi đè chiến lược chính, đánh rồng/quân 3 phía + thả động đất vào Nhà Chính, thoát khi đủ 1 sao & mức phá hủy mục tiêu).

loot50_army_slot (Combobox): Khung quân (["Quân hiện tại", "Khung 1", "Khung 2", "Khung 3"]).

loot50_destroy_pct (Number Entry, mặc định 50): Phá hủy mục tiêu (%) (cộng thêm 0–6% ngẫu nhiên).

loot50_hero_skill (Checkbox): Dùng kỹ năng tướng (kích hoạt sau khi thả phép Động đất theo thứ tự ngẫu nhiên).

loot50_randomize (Checkbox, chiếm 2 cột): Ngẫu nhiên hóa mỗi trận đánh (giống người chơi) (random tọa độ, khoảng cách, hướng quét, độ trễ).

Group 2: Chiến lược tấn công chính (Lưới 2 cột)

attack_strategy (Combobox): Chiến lược (["Toàn quân (mọi army)", "Script tùy chỉnh (CSV)", "Rồng điện (EDrag)", "BArch / Goblin"]).

army_slot (Combobox): Quân sử dụng (["Quân hiện tại", "Khung 1", "Khung 2", "Khung 3"]).

csv_script (Combobox): Script CSV (["ACBot-BArch Goblin", "PHMOD-DragLoon", "Default"]) (chỉ bật khi chọn Script tùy chỉnh).

use_onnx_redline (Checkbox): Thả quân theo ranh giới ONNX (dùng models/deploy_zone.onnx thay vì viền ngoài).

Nhãn hướng dẫn 1 dòng (màu xám nhạt): Luồng thả Toàn quân: Đợt 1 Tank/WB/Siege → Đợt 2 Healer + Quân → Đợt 3 Tướng (không dùng phép).
Sub-tab 2.2: [Lọc nhà & Kết thúc]
Group 1: Đánh căn cứ nào (Bộ lọc Loot) (Lưới 2 cột)

min_gold (Number Entry, mặc định 500000): Vàng tối thiểu.

min_elixir (Number Entry, mặc định 500000): Tiên dược tối thiểu.

min_dark (Number Entry, mặc định 0): Tiên dược hắc ám tối thiểu.

farm_xp_all (Checkbox): Cày XP: đánh mọi căn cứ (bỏ qua toàn bộ bộ lọc tài nguyên).

Group 2: Kết thúc trận sớm (Lưới 2 cột)

early_exit_enabled (Checkbox): Bật kết thúc trận sớm (kiểm tra mỗi 2 giây sau khi thả quân).

early_exit_stars (Number Entry, mặc định 0): Đạt số sao (0 = tắt).

early_exit_pct (Number Entry, mặc định 0): Đạt phá hủy % (0 = tắt).

early_exit_no_change (Number Entry, mặc định 0): Không đổi loot (giây, 0 = tắt).

Sub-tab 2.3: [Tinh chỉnh & Giải đấu]
Group 1: Tinh chỉnh thả quân (Lưới 2 cột)

custom_hero_delay_en (Checkbox): Độ trễ kỹ năng tướng tùy chỉnh.

custom_hero_delay_sec (Number Entry, mặc định 1): Thời gian trễ (giây).

custom_air_spread_en (Checkbox): Độ dàn quân không quân tùy chỉnh.

custom_air_spread_px (Number Entry, mặc định 300): Độ rộng hàng thả (px).

Group 2: Giải đấu Xếp hạng & Hội chiến (Lưới 2 cột)

ranked_enabled (Checkbox): Đánh giải đấu Xếp hạng (RANKED_ATTACK_STRATEGY).

ranked_daily_limit (Number Entry, mặc định 14): Số trận Xếp hạng / ngày.

ranked_auto_signup (Checkbox): Tự động đăng ký giải đấu (tự bấm Sign Up!/Join Tournament).

clan_war_enabled (Checkbox): Đánh Hội chiến / CWL đề xuất.

