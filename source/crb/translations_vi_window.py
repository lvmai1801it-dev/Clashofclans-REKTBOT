# crb/translations_vi_window.py - Vietnamese translations for the hand-written UI strings in
# crb/window.py (sidebar, dashboard, accounts, emulator, logs, appearance, dialogs) and
# crb/widgets.py (accessible names, "needs" hint, status pill states).
# Keys are the exact English literals used at the call sites; crb.i18n merges this with
# translations_vi.VI_SETTINGS.

VI_WINDOW = {
    'Maximum gold storage': 'Dung lượng tối đa kho vàng',
    'Maximum elixir storage': 'Dung lượng tối đa kho elixir',
    'Display mode': 'Chế độ màn hình',
    'Use the emulator’s own 860 × 732, 160 DPI screen':
        'Dùng màn hình 860 × 732, 160 DPI của giả lập',
    'Auto set 860 × 732, 160 DPI (calibration)': 'Tự đặt 860 × 732, 160 DPI (hiệu chuẩn)',
    '✗ set the emulator to 860 × 732 (160 DPI).': '✗ hãy đặt giả lập thành 860 × 732 (160 DPI).',
    'Automatic modes apply when you press Start or Test connection.':
        'Chế độ tự động được áp dụng khi bấm Start hoặc kiểm tra kết nối.',
    '✓ {} · verified screenshot {} × {}, {} DPI.': '✓ {} · đã xác nhận ảnh chụp {} × {}, {} DPI.',
    'Ready to capture templates. Gameplay calibration is pending.':
        'Đã sẵn sàng chụp mẫu. Luồng chơi cần được hiệu chuẩn.',
    'Upgrade templates': 'Mẫu ảnh nâng cấp',
    'Test upgrade templates': 'Test nhận diện nâng cấp',
    'Capture at least one building name template first.': 'Hãy lưu ít nhất một mẫu tên công trình trước.',
    'Build menu could not be identified on page {page}.':
        'Không nhận diện được menu Build ở trang {page}.',
    'Open Build → Buildings & Heroes at the top of the list. Early stop taps the first eligible row without confirming the upgrade.':
        'Mở Build → Buildings & Heroes ở đầu danh sách. Chế độ dừng sớm bấm vào hàng đủ điều kiện đầu tiên và để bạn xem cửa sổ nâng cấp.',
    'Scan emulator': 'Quét giả lập',
    'Test screenshot': 'Test ảnh có sẵn',
    'Stop scan': 'Dừng quét',
    'Stop at the first affordable selected building': 'Dừng ở công trình đã chọn đầu tiên đủ điều kiện',
    'Free builders to test': 'Builder đang rảnh (để test)',
    'Building to test': 'Công trình cần test',
    'Use current upgrade selection': 'Dùng lựa chọn nâng cấp hiện tại',
    'The selected building template is unavailable.': 'Không tìm thấy mẫu của công trình đã chọn.',
    'No builders available after applying the reserve.': 'Hết builder có thể dùng sau khi trừ số giữ lại.',
    'Page {page}: {name} meets the test conditions.': 'Trang {page}: {name} đủ điều kiện test.',
    'Stopped on page {page} and tapped {name}.': 'Đã dừng ở trang {page} và bấm vào {name}.',
    'Scrolls': 'Số lần cuộn',
    'Scanning upgrade rows…': 'Đang quét danh sách nâng cấp…',
    'Stopping scan…': 'Đang dừng quét…',
    'Scan stopped.': 'Đã dừng quét.',
    'Scan finished.': 'Đã quét xong.',
    'Page {page} · {matched}/{rows} matched': 'Trang {page} · khớp {matched}/{rows} hàng',
    'Page {page} · {matched}/{rows} match the selected building':
        'Trang {page} · {matched}/{rows} hàng khớp công trình đã chọn',
    '{name} matched, but no matching row had enough resources.':
        '{name} đã khớp mẫu, nhưng các hàng khớp đều thiếu tài nguyên.',
    '{name} was not the closest template on any scanned row.':
        'Không có hàng nào nhận {name} là mẫu gần nhất.',
    '{name}: best score {score:.3f} is below the required {threshold:.2f}.':
        '{name}: điểm cao nhất {score:.3f}, dưới ngưỡng {threshold:.2f}.',
    '{name} matched ambiguously with another template.': '{name} khớp mơ hồ với mẫu khác.',
    '{pages} pages, {matched}/{rows} rows matched (including repeated rows).':
        '{pages} trang, khớp {matched}/{rows} hàng (tính cả hàng lặp).',
    'For a restricted selection, capture building names in Debug → Upgrade templates.':
        'Khi chỉ chọn một số công trình, hãy cắt tên tương ứng ở Debug → Mẫu ảnh nâng cấp.',
    'Crop upgrade templates': 'Cắt mẫu ảnh nâng cấp',
    'Open Build → Buildings & Heroes and capture or open a 1600 × 900 screenshot. Select only the building name.':
        'Mở Build → Buildings & Heroes rồi chụp giả lập hoặc mở ảnh 1600 × 900. Chỉ khoanh phần tên công trình.',
    'Capture emulator': 'Chụp giả lập',
    'Open screenshot': 'Mở ảnh chụp',
    'Save full screenshot': 'Lưu ảnh gốc',
    'Could not save the screenshot.': 'Không lưu được ảnh chụp.',
    'Screenshot saved': 'Đã lưu ảnh chụp',
    'Save template': 'Lưu mẫu',
    'A 1600 × 900 screenshot is required.': 'Cần ảnh chụp kích thước 1600 × 900.',
    'Capturing emulator…': 'Đang chụp giả lập…',
    'Crop tightly around the building name, leaving out the icon, level and price.':
        'Khoanh sát tên công trình, tránh lấy biểu tượng, cấp độ và giá.',
    'Choose a building or enter a name using letters and numbers.':
        'Chọn công trình hoặc nhập tên không dấu bằng chữ và số.',
    'Template saved': 'Đã lưu mẫu',
    'Stop the bot and Debug Attack before capturing.': 'Dừng bot và Debug Attack trước khi chụp.',
    # ------------------------------------------------------------------ sidebar
    'Clash Rekt Bot logo': 'Logo Clash Rekt Bot',
    '  Start bot': '  Khởi động bot',
    'Start the bot (F5)': 'Khởi động bot (F5)',
    '  Pause': '  Tạm dừng',
    'Pause / resume (F6)': 'Tạm dừng / tiếp tục (F6)',
    '  Resume': '  Tiếp tục',
    '  Stop': '  Dừng',
    'Stop the bot (F7)': 'Dừng bot (F7)',
    'The bot is running: settings are locked. Stop the bot to change them.':
        'Bot đang chạy: cài đặt bị khóa. Dừng bot để thay đổi.',
    '  page': '  (trang)',   # only a comment placeholder; page accessible names are built inline

    # ------------------------------------------------------------------ status pill states
    'Running': 'Đang chạy',
    'Paused': 'Tạm dừng',
    'Stopped': 'Đã dừng',
    'Idle': 'Nhàn rỗi',
    'Error': 'Lỗi',
    'Starting': 'Đang khởi động',
    'Stopping': 'Đang dừng',
    'Bot status: ': 'Trạng thái bot: ',

    # ------------------------------------------------------------------ dashboard
    'Ready when you are.': 'Sẵn sàng khi bạn cần.',
    'Press Start: the bot opens the emulator and Clash of Clans by itself.':
        'Bấm Start: bot tự mở giả lập và Clash of Clans.',
    '  START': '  BẮT ĐẦU',
    '  STOP': '  DỪNG',
    'Start or stop the bot': 'Khởi động hoặc dừng bot',
    'Runtime': 'Thời gian chạy',
    'Attacks': 'Trận tấn công',
    'Gold': 'Vàng',
    'Elixir': 'Tiên dược',
    'Dark elixir': 'Tiên dược hắc ám',
    'Walls upgraded': 'Tường đã nâng',
    ' / hour': ' / giờ',
    'Stars per attack': 'Sao mỗi trận',
    'How the attacks this session went.': 'Kết quả các trận đánh trong phiên này.',
    '0 stars': '0 sao', '1 star': '1 sao', '2 stars': '2 sao', '3 stars': '3 sao',
    'Quick switches': 'Công tắc nhanh',
    'The most used options. Everything else is on the other pages.':
        'Các tùy chọn hay dùng nhất. Những tùy chọn khác nằm ở các trang khác.',
    'Recent activity': 'Hoạt động gần đây',
    'Recent activity log': 'Nhật ký hoạt động gần đây',
    'Start the bot and watch how it is doing.': 'Khởi động bot và theo dõi hoạt động của nó.',
    'The bot is playing.': 'Bot đang chơi.',
    'Settings are locked while it runs. Stop it to change them.':
        'Cài đặt bị khóa trong lúc bot chạy. Dừng bot để thay đổi.',
    'Stopping the bot, then closing…': 'Đang dừng bot rồi mới đóng cửa sổ…',

    # ------------------------------------------------------------------ accounts page
    'Multiple accounts': 'Nhiều tài khoản',
    'Rotate between several Clash of Clans accounts (Supercell ID). At the first Start the bot '
    'learns your accounts from the switch-account screen.':
        'Luân phiên giữa nhiều tài khoản Clash of Clans (Supercell ID). Ở lần Start đầu tiên, bot tự '
        'học các tài khoản của bạn từ màn hình chuyển tài khoản.',
    'Your accounts': 'Tài khoản của bạn',
    'Ticked accounts are played, in this order. Select one and press "Edit its settings" to give '
    'it its own settings; otherwise all accounts share the main settings.':
        'Các tài khoản được tick sẽ được chơi theo đúng thứ tự này. Chọn một tài khoản rồi bấm '
        '"Sửa cài đặt riêng" để đặt cài đặt riêng cho nó; nếu không, mọi tài khoản dùng chung cài đặt chính.',
    'Move up': 'Chuyển lên',
    'Move down': 'Chuyển xuống',
    'Edit its settings': 'Sửa cài đặt riêng',
    'Rename / match': 'Đổi tên / khớp',
    'Back to main settings': 'Về cài đặt chính',
    'Forget all accounts': 'Xóa hết tài khoản',
    'Accounts list': 'Danh sách tài khoản',
    'Play several accounts one after another.': 'Chơi nhiều tài khoản, lần lượt từng cái.',
    '(editing)': '(đang sửa)',
    'No accounts yet: turn on "Switch between accounts" and press Start.':
        'Chưa có tài khoản nào: bật "Luân phiên giữa các tài khoản" rồi bấm Start.',
    'Editing settings of account: ': 'Đang sửa cài đặt tài khoản: ',
    'Editing the main settings': 'Đang sửa cài đặt chính',
    'Account: ': 'Tài khoản: ',
    'Account name': 'Tên tài khoản',
    'Match threshold': 'Ngưỡng khớp',
    'Name': 'Tên',
    'How closely the account card must match when switching (0.92 is a good default).':
        'Mức khớp cần đạt của thẻ tài khoản khi chuyển đổi (0.92 là mặc định tốt).',
    'Rename': 'Đổi tên',
    'Save': 'Lưu',
    'Cancel': 'Hủy',
    'This deletes every learned account and its own settings. Your main settings stay. The '
    'accounts are learned again at the next Start.\n\nContinue?':
        'Thao tác này xóa mọi tài khoản đã học cùng cài đặt riêng của chúng. Cài đặt chính vẫn được '
        'giữ. Các tài khoản sẽ được học lại ở lần Start tiếp theo.\n\nTiếp tục?',

    # ------------------------------------------------------------------ emulator page
    'Your emulator': 'Trình giả lập của bạn',
    'Any Android emulator with ADB works. The bot needs a 1600 x 900 (landscape) screen; see the '
    'README for setup steps per emulator.':
        'Bất kỳ trình giả lập Android nào có ADB đều dùng được. Bot cần màn hình 1600 x 900 '
        '(ngang); xem README để biết các bước cài đặt cho từng giả lập.',
    'Pick yours. "Other" works for any emulator: just enter its ADB port.':
        'Chọn của bạn. "Khác" dùng được cho mọi giả lập: chỉ cần nhập cổng ADB của nó.',
    'ADB address': 'Địa chỉ ADB',
    'Usually 127.0.0.1 (this computer).': 'Thường là 127.0.0.1 (chính máy tính này).',
    'ADB port': 'Cổng ADB',
    'Filled in for you when you pick an emulator; change it for a second instance or an emulator '
    'listed as "Other".':
        'Được điền sẵn khi bạn chọn giả lập; hãy đổi nếu chạy instance thứ hai hoặc giả lập thuộc '
        'loại "Khác".',
    'Check the connection': 'Kiểm tra kết nối',
    'Find running emulators and test that the bot can see the game.':
        'Tìm các giả lập đang chạy và kiểm tra bot đã nhìn thấy game chưa.',
    '  Find running emulators': '  Tìm giả lập đang chạy',
    '  Test connection': '  Thử kết nối',
    'Emulators found': 'Các giả lập tìm thấy',
    'Not tested yet.': 'Chưa kiểm tra.',
    'Scenery zoom': 'Thu phóng cảnh quan',
    'Some sceneries zoom out further than others. The bot measures your village and zooms to the '
    'right level by itself; the result per scenery is remembered.':
        'Một số cảnh quan zoom ra xa hơn những cảnh khác. Bot tự đo làng của bạn và zoom đúng mức; '
        'kết quả cho từng cảnh quan sẽ được ghi nhớ.',
    'Forget zoom calibration': 'Xóa hiệu chỉnh thu phóng',
    'Connect the bot to your Android emulator.': 'Kết nối bot với trình giả lập Android của bạn.',
    'Looking for running emulators…': 'Đang tìm giả lập đang chạy…',
    'Could not run adb: ': 'Không chạy được adb: ',
    'No running emulator found. Start your emulator (with ADB enabled) and try again.':
        'Không tìm thấy giả lập nào đang chạy. Hãy mở giả lập (với ADB đã bật) rồi thử lại.',
    'Double-click an entry to use it.': 'Nhấn đúp vào một dòng để dùng nó.',
    'Using {}. Press "Test connection" to check it.':
        'Đang dùng {}. Bấm "Thử kết nối" để kiểm tra.',
    'Testing… (this can take a few seconds)': 'Đang thử… (có thể mất vài giây)',
    'The port must be a number, e.g. 5555.': 'Cổng phải là một con số, ví dụ 5555.',
    '✗ Nothing answering at {}. Seen by adb: ': '✗ Không có gì phản hồi tại {}. adb nhìn thấy: ',
    'nothing': 'không có gì',
    '. Is the emulator running with ADB enabled, and is the port right?':
        '. Giả lập đã chạy với ADB bật chưa, và cổng có đúng không?',
    '✓ Connected to {}.': '✓ Đã kết nối {}.',
    'Screen {} x {}: ': 'Màn hình {} x {}: ',
    '✓ correct.': '✓ đúng.',
    '✗ set the emulator to 1600 x 900 (see README).':
        '✗ hãy đặt giả lập thành 1600 x 900 (xem README).',
    'Density {} DPI: ': 'Mật độ {} DPI: ',
    '✗ set {} DPI (see README).': '✗ hãy đặt {} DPI (xem README).',
    'Clash of Clans: ': 'Clash of Clans: ',
    '✓ installed': '✓ đã cài',
    ' and running.': ' và đang chạy.',
    '✗ not installed (see README).': '✗ chưa cài (xem README).',
    'Calibrated for {} scenery zoom level(s). It recalibrates by itself when you change scenery.':
        'Đã hiệu chỉnh {} mức thu phóng cảnh quan. Bot tự hiệu chỉnh lại khi bạn đổi cảnh quan.',
    'Not calibrated yet: happens automatically the first time it is needed (~1 min).':
        'Chưa hiệu chỉnh: sẽ tự động vào lần đầu tiên cần dùng (~1 phút).',

    # ------------------------------------------------------------------ logs page
    'Everything': 'Tất cả',
    'Important only': 'Chỉ tin quan trọng',
    'Attacks and results': 'Tấn công và kết quả',
    'Problems only': 'Chỉ sự cố',
    'Search the log…': 'Tìm trong nhật ký…',
    'Search the log': 'Tìm trong nhật ký',
    'Copy': 'Sao chép',
    '  Open log folder': '  Mở thư mục nhật ký',
    'Bot log': 'Nhật ký bot',
    'Log filter': 'Bộ lọc nhật ký',
    'Everything the bot does, live. A copy of each session is saved in the log folder.':
        'Mọi việc bot làm, phát trực tiếp. Mỗi phiên đều có một bản lưu trong thư mục nhật ký.',

    # ------------------------------------------------------------------ appearance page
    'Look and feel': 'Vẻ ngoài',
    'High Contrast': 'Tương phản cao',
    'Colour scheme': 'Bảng màu',
    'High Contrast uses pure black and white with thick focus outlines.':
        'Tương phản cao dùng đen trắng thuần với viền tiêu điểm dày.',
    'Text size': 'Cỡ chữ',
    'Also Ctrl + / Ctrl − anywhere in the app.':
        'Cũng dùng Ctrl + / Ctrl − ở bất kỳ đâu trong ứng dụng.',
    'Reduce motion': 'Giảm chuyển động',
    'Switches flip instantly instead of sliding.':
        'Công tắc đổi trạng thái ngay lập tức thay vì trượt.',
    'Language': 'Ngôn ngữ',
    'The window reopens in the chosen language.': 'Cửa sổ sẽ mở lại bằng ngôn ngữ vừa chọn.',
    'Stop the bot before changing the language.': 'Hãy dừng bot trước khi đổi ngôn ngữ.',
    'Keyboard': 'Bàn phím',
    'Everything works without a mouse: Tab moves between controls, Space or Enter flips a switch '
    'or presses a button.':
        'Mọi thứ đều dùng được không cần chuột: Tab di chuyển giữa các điều khiển, Space hoặc Enter '
        'bật/tắt công tắc hoặc bấm nút.',
    'F5  Start': 'F5  Khởi động',
    'F6  Pause / resume': 'F6  Tạm dừng / tiếp tục',
    'F7  Stop': 'F7  Dừng',
    'Ctrl+1 … Ctrl+0  Go to a page': 'Ctrl+1 … Ctrl+0  Chuyển đến một trang',
    'Ctrl + / Ctrl −  Bigger / smaller text': 'Ctrl + / Ctrl −  Chữ to / nhỏ hơn',
    'Version {}. Setup guides and troubleshooting are in the README next to this app.':
        'Phiên bản {}. Hướng dẫn cài đặt và khắc phục sự cố nằm trong README cạnh ứng dụng.',
    '  Open README': '  Mở README',
    'Make the app comfortable to use.': 'Điều chỉnh ứng dụng cho dễ dùng.',

    # ------------------------------------------------------------------ dialogs / popups
    'Profile Calibration': 'Hiệu chỉnh tài khoản',
    'Open the in-game Settings → Supercell ID "switch account" screen, then press Continue.':
        'Trong game, mở Cài đặt → Supercell ID → màn hình "chuyển tài khoản", rồi bấm Tiếp tục.',
    'Continue': 'Tiếp tục',
    'Suggested army:': 'Gợi ý quân đội:',
    'Army suggestion for the selected strategy': 'Gợi ý quân đội cho chiến lược đã chọn',

    # ------------------------------------------------------------------ widgets
    'Decrease': 'Giảm',
    'Increase': 'Tăng',

    'USB device': 'Thiết bị USB',
    'emulator': 'giả lập',
    'LDPlayer / BlueStacks / generic': 'LDPlayer / BlueStacks / khác',
    'Editing profile:': 'Tài khoản đang sửa:',
    'Global / Common': '★ Cấu hình chung',
    'Save config': 'Lưu cấu hình',
    'Apply to all accs': 'Áp dụng tất cả acc',
    'Saved config for [{}]': '✓ Đã lưu cấu hình cho [{}]',
    'Saved config for all accounts': '✓ Đã áp dụng và lưu cho tất cả tài khoản!',
}
