# crb/translations_vi_smart.py - Vietnamese translations for strings added in Clash Rekt Bot 2.1.x
# (the Smart page, the in-app Updates UI, the donation-only mode and the "Another device" schedule
# card). Keys are the exact English source strings; merged into crb.i18n.VI.
# Intentionally left untranslated (falls back to English): CSV script file names, emulator brand
# names, the Rekt Night / Rekt Day scheme names and the community strategy name "Thrower Smash".

VI_SMART = {
    # ------------------------------------------------------------------ navigation / Smart page
    'Smart': 'Thông minh',
    'Extra brains, no AI needed. Everything here is optional and off until you switch it on.':
        'Thêm "óc" cho bot, không cần AI. Mọi thứ ở đây đều tùy chọn và tắt cho đến khi bạn bật.',
    'Game updates': 'Cập nhật game',
    'Keep working when Supercell redraws a screen.':
        'Vẫn chạy được khi Supercell vẽ lại một màn hình.',
    'Economy': 'Kinh tế',
    'Loot per hour instead of loot per base, and a check that the numbers add up.':
        'Tính loot theo giờ thay vì theo từng căn cứ, kèm kiểm tra số liệu khớp nhau.',
    'Smarter attacks': 'Tấn công thông minh hơn',
    'Choose bases by what you can actually use and what your army beats.':
        'Chọn căn cứ theo thứ bạn thực sự dùng được và thứ quân đội của bạn khắc chế.',
    'Upgrade planner': 'Bộ kế hoạch nâng cấp',
    'Works with the upgrade switches on the Village page.':
        'Làm việc cùng các công tắc nâng cấp ở trang Làng.',
    'Goals in plain words': 'Mục tiêu bằng lời thường',
    'Tell the bot what you want; confirm the settings it proposes.':
        'Nói cho bot biết bạn muốn gì; xác nhận các cài đặt nó đề xuất.',
    'Phone remote': 'Điều khiển từ xa',
    'Start, stop and check the bot from Telegram; attack messages to Discord.':
        'Bật, tắt và theo dõi bot qua Telegram; tin nhắn trận đánh gửi lên Discord.',
    'Session replay': 'Xem lại phiên',
    'A timeline of what the bot did and why.':
        'Dòng thời gian về bot đã làm gì và tại sao.',
    'Web dashboard': 'Bảng điều khiển web',
    'The bot as a web page; also used by headless mode.':
        'Bot dưới dạng trang web; cũng dùng cho chế độ headless.',
    'Farm': 'Nhiều bot',
    'Run several emulators at once, one bot each.':
        'Chạy nhiều giả lập cùng lúc, mỗi giả lập một bot.',

    # ------------------------------------------------------------------ Smart: game updates
    'Check the screens after a game update': 'Kiểm tra các màn hình sau bản cập nhật game',
    'When the game version changes, walk Battle menu > army screen > saved armies once without '
    'attacking, and report which pictures still match (logs/canary_report_<version>.txt).':
        'Khi phiên bản game thay đổi, đi qua menu Battle > màn hình quân > các khung quân đã lưu '
        'một lần mà không đánh, rồi báo ảnh nào vẫn khớp (logs/canary_report_<phiên bản>.txt).',
    'Repair button pictures by itself': 'Tự sửa ảnh các nút bấm',
    'When a game update redraws a button and the bot stops finding it, read the button text from '
    'the screen, save a new picture and carry on. The old picture is kept in logs/selfheal_backup.':
        'Khi một bản cập nhật game vẽ lại nút mà bot không tìm thấy nữa, bot đọc chữ trên nút từ '
        'màn hình, lưu ảnh mới và tiếp tục. Ảnh cũ được giữ trong logs/selfheal_backup.',
    'Try to get home before restarting': 'Cố về làng trước khi khởi động lại',
    'On a screen the bot does not know, try up to 5 safe moves before restarting the game: tap '
    'Return Home / Continue / Reload / Close / Cancel when the screen shows one, tap a red X, or '
    'press Back. Never taps Okay, Confirm, Use or anything with a price.':
        'Trên một màn hình bot không nhận ra, thử tối đa 5 nước đi an toàn trước khi khởi động lại '
        'game: bấm Return Home / Continue / Reload / Close / Cancel khi màn hình có, bấm dấu X đỏ, '
        'hoặc bấm Back. Không bao giờ bấm Okay, Confirm, Use hay bất cứ gì có giá.',

    # ------------------------------------------------------------------ Smart: economy
    'Pick bases by loot per hour': 'Chọn căn cứ theo loot mỗi giờ',
    'A Next costs seconds, an attack costs minutes. The bot remembers what bases offer here, times '
    'its own attacks and Nexts, learns the league bonus, and works out the break-even: the loot '
    'below which searching on earns more per hour than attacking. Bases under it get Next. Watches '
    '20 bases before it starts skipping. Works on top of the minimum loot on the Attack page.':
        'Một lần Next tốn vài giây, một trận tốn vài phút. Bot ghi nhớ các căn cứ ở đây đưa gì, đo '
        'thời gian các trận và các lần Next của mình, học thưởng giải đấu, và tính điểm hòa vốn: '
        'mức loot mà dưới đó cứ tìm tiếp sẽ kiếm nhiều hơn mỗi giờ so với đánh. Căn cứ dưới mức đó '
        'bị Next. Quan sát 20 căn cứ trước khi bắt đầu bỏ qua. Chạy trên nền mức loot tối thiểu ở '
        'trang Tấn công.',
    'One dark elixir counts as this much gold': '1 Tiên dược hắc ám tính bằng lượng Vàng này',
    'How much dark elixir matters when a base is valued. 60 is roughly the ratio of the storage '
    'sizes.':
        'Tiên dược hắc ám quan trọng bao nhiêu khi định giá một căn cứ. 60 gần đúng theo tỉ lệ '
        'dung tích các kho.',
    'Most bases to skip in a row': 'Bỏ qua tối đa từng ấy căn cứ liên tiếp',
    'Upper limit on searching: after this many Nexts the next base is attacked whatever it '
    'offers.':
        'Giới hạn trên của việc tìm: sau từng ấy lần Next, căn cứ tiếp theo sẽ bị đánh bất kể nó '
        'có gì.',
    'Do not farm what is already full': 'Không cày thứ đã đầy rồi',
    'When a storage is full its loot is wasted. A full resource stops counting: bases must then '
    'offer enough of the other resource, or dark elixir when gold and elixir are both full.':
        'Khi một kho đã đầy, loot của nó bị bỏ phí. Tài nguyên đã đầy không còn được tính: căn cứ '
        'khi đó phải đưa đủ tài nguyên còn lại, hoặc Tiên dược hắc ám khi Vàng và Tiên dược đều đầy.',
    'Wanted from the resource that still fits': 'Mức tối thiểu của tài nguyên còn chỗ',
    'With gold OR elixir full, a base needs at least this much of the other one (or enough dark '
    'elixir).':
        'Khi Vàng HOẶC Tiên dược đầy, căn cứ cần tối thiểu lượng tài nguyên kia (hoặc đủ Tiên dược '
        'hắc ám).',
    'Wanted dark elixir when both are full': 'Tiên dược hắc ám tối thiểu khi cả hai đã đầy',
    'With gold AND elixir full, a base needs at least this much dark elixir.':
        'Khi Vàng VÀ Tiên dược đều đầy, căn cứ cần tối thiểu lượng Tiên dược hắc ám này.',
    'Rest when every storage is full': 'Nghỉ khi mọi kho đã đầy',
    'With gold, elixir and dark elixir all full, more attacks earn nothing. Close the game and '
    'wait instead. Turn on "Upgrade walls" on the Village page if you would rather spend the '
    'overflow.':
        'Khi Vàng, Tiên dược và Tiên dược hắc ám đều đầy, đánh thêm không kiếm được gì. Đóng game '
        'và chờ thay thế. Bật "Nâng cấp Tường" ở trang Làng nếu bạn muốn tiêu phần dư ấy.',
    'Rest for (minutes)': 'Nghỉ trong (phút)',
    'Then the game is opened and the storages are looked at again.':
        'Sau đó game được mở lại và các kho được xem lại một lần nữa.',
    'Check every attack\'s numbers': 'Kiểm tra số liệu mỗi trận',
    'After each attack: does loot won equal loot offered plus the league bonus, and did the '
    'village counters move by that much? A failed check is logged, the result screen is saved to '
    'logs/ledger/, and loot lost to full storages is counted (logs/ledger.jsonl).':
        'Sau mỗi trận: loot nhận được có bằng loot hiển thị cộng thưởng giải đấu không, và các bộ '
        'đếm trong làng có tăng đúng bằng đó không? Kiểm tra sai sẽ được ghi lại, màn hình kết quả '
        'lưu vào logs/ledger/, và loot mất vì kho đầy được đếm (logs/ledger.jsonl).',

    # ------------------------------------------------------------------ Smart: attacks
    'Skip bases this army keeps failing on': 'Bỏ qua căn cứ mà quân này cứ thua',
    'Attacks needed before judging': 'Số trận cần có trước khi đánh giá',
    'A Town Hall level is only skipped once this many attacks against it were logged.':
        'Một cấp Nhà Chính chỉ bị bỏ qua sau khi đã ghi lại nhiều như thế này trận đánh vào cấp đó.',
    'Average stars wanted': 'Sao trung bình mong muốn',
    'Skip a Town Hall level when the average is below this.':
        'Bỏ qua một cấp Nhà Chính khi trung bình thấp hơn mức này.',
    'Before attacking, look at the enemy Town Hall level and press Next when the chosen strategy '
    'has averaged too few stars against it.':
        'Trước khi đánh, xem cấp Nhà Chính của địch và bấm Next khi chiến lược đã chọn trung bình '
        'đạt quá ít sao khi đánh cấp đó.',
    'Keep an attack log': 'Ghi log các trận đánh',
    'Write every attack (strategy, enemy Town Hall, loot offered, stars, loot won) to '
    'logs/attacks.jsonl. Used by the summary and by the switch below.':
        'Ghi lại mọi trận (chiến lược, Nhà Chính địch, loot hiển thị, sao, loot nhận được) vào '
        'logs/attacks.jsonl. Dùng cho bản tóm tắt và cho công tắc bên dưới.',
    'Stars and loot of each attack.': 'Sao và loot của mỗi trận đánh.',
    'Entry side for dragon attacks': 'Hướng vào cho tấn công rồng',
    'Nearest edge': 'Cạnh gần nhất',
    'Shortest real path': 'Đường ngắn nhất thực tế',
    'Nearest edge: start from the outer edge whose middle is nearest the Town Hall. Shortest real '
    'path: measure from where troops can actually be dropped (the red line) and take the edge with '
    'the shortest flight to the Town Hall. Dragon and Electro Dragon strategies only.':
        'Cạnh gần nhất: bắt đầu từ mép ngoài có trung điểm gần Nhà Chính nhất. Đường ngắn nhất '
        'thực tế: đo từ nơi quân thực sự thả được (đường ranh giới) và lấy cạnh có đường bay ngắn '
        'nhất tới Nhà Chính. Chỉ dùng cho chiến lược Rồng và Rồng điện.',

    # ------------------------------------------------------------------ Smart: upgrades
    'Never leave a builder or the lab idle': 'Không để thợ xây hay phòng thí nghiệm ngồi không',
    'Look for something to upgrade every 5 minutes instead of every 30. Only acts on the upgrade '
    'switches you turned on on the Village page.':
        'Tìm thứ để nâng cấp mỗi 5 phút thay vì mỗi 30 phút. Chỉ tác động lên các công tắc nâng '
        'cấp bạn đã bật ở trang Làng.',
    'Which upgrade first': 'Nâng cấp gì trước',
    'Order among the affordable upgrades visible in the Build menu: the game\'s own list order, '
    'the cheapest first, or the most expensive first.':
        'Thứ tự trong số các nâng cấp đủ điều kiện thấy trong menu Xây: theo thứ tự danh sách của '
        'game, rẻ nhất trước, hay đắt nhất trước.',
    'List order': 'Theo thứ tự danh sách',
    'Cheapest': 'Rẻ nhất',
    'Priciest': 'Đắt nhất',
    'No hero upgrades during a war': 'Không nâng cấp Tướng trong Hội chiến',
    'While the war button shows a countdown, upgrades of the King, Queen, Warden, Champion and '
    'Prince are left alone so the heroes can fight.':
        'Khi nút Hội chiến đang đếm ngược, các nâng cấp của King, Queen, Warden, Champion và Prince '
        'được bỏ qua để các Tướng còn ra trận.',

    # ------------------------------------------------------------------ Smart: goals
    'Describe what you want, then press "Turn goal into settings". Keyword rules turn it into '
    'setting changes that you confirm. Understands stopping points, wanted loot, play hours and '
    'the on/off switches; parts it does not understand are listed back.':
        'Mô tả điều bạn muốn, rồi bấm "Biến mục tiêu thành cài đặt". Quy tắc từ khóa sẽ chuyển nó '
        'thành các thay đổi cài đặt để bạn xác nhận. Hiểu các điểm dừng, loot mong muốn, giờ chơi '
        'và các công tắc bật/tắt; phần nào không hiểu sẽ được liệt kê lại cho bạn.',
    'e.g. at least 5k dark, stop after 3 hours, only play at night':
        'ví dụ: tối thiểu 5k hắc ám, dừng sau 3 giờ, chỉ chơi ban đêm',
    'Turn goal into settings': 'Biến mục tiêu thành cài đặt',
    'Apply these settings?': 'Áp dụng các cài đặt này?',
    'Nothing was changed.': 'Chưa thay đổi gì.',
    'No settings need to change for that goal.': 'Mục tiêu đó không cần thay đổi cài đặt nào.',
    'That failed: ': 'Thất bại: ',
    'setting(s) changed: ': 'cài đặt đã đổi: ',

    # ------------------------------------------------------------------ Smart: Telegram / Discord
    'Telegram remote': 'Điều khiển qua Telegram',
    'Control the bot from Telegram: /status, /screenshot, /start, /pause, /resume, /stop, '
    '/backoff 20, /summary. Sends status and screenshots to Telegram.':
        'Điều khiển bot qua Telegram: /status, /screenshot, /start, /pause, /resume, /stop, '
        '/backoff 20, /summary. Gửi trạng thái và ảnh chụp về Telegram.',
    'Bot token from @BotFather': 'Token bot lấy từ @BotFather',
    'Create a bot with @BotFather in Telegram and paste its token here.':
        'Tạo bot với @BotFather trong Telegram rồi dán token của nó vào đây.',
    'Your chat id': 'ID chat của bạn',
    'Only this chat is obeyed. Leave empty, send your bot any message, and it replies with the id '
    'to paste here.':
        'Chỉ nghe theo chat này. Để trống, gửi bot bất kỳ tin nhắn nào, nó sẽ trả lời kèm id để '
        'dán vào đây.',
    'Message after every attack': 'Tin nhắn sau mỗi trận đánh',
    'Stars and loot of each attack, posted to the webhook above.':
        'Sao và loot của mỗi trận, đăng lên webhook bên trên.',
    'Daily summary': 'Tóm tắt hằng ngày',
    'One summary message per day at the hour below.':
        'Mỗi ngày một tin tóm tắt vào giờ bên dưới.',
    'Summary hour (0-23)': 'Giờ tóm tắt (0-23)',
    'Local hour of the daily summary.': 'Giờ địa phương của bản tóm tắt hằng ngày.',
    'Discord message after every attack': 'Tin nhắn Discord sau mỗi trận đánh',
    'Discord webhook address (https://discord.com/api/webhooks/...)':
        'Địa chỉ webhook Discord (https://discord.com/api/webhooks/...)',
    'Channel settings > Integrations > Webhooks > New webhook > Copy URL. Used for the messages '
    'below; commands stay in Telegram.':
        'Cài đặt kênh > Tích hợp > Webhooks > New webhook > Copy URL. Dùng cho các tin nhắn bên '
        'dưới; lệnh vẫn ở trong Telegram.',

    # ------------------------------------------------------------------ Smart: replay / web / farm
    'Record a session replay': 'Ghi lại phiên để xem lại',
    'Save a timeline of every attack and recovery with a thumbnail, the result and what the bot '
    'was doing (logs/replay/<session>/index.html).':
        'Lưu dòng thời gian của mọi trận đánh và khôi phục kèm ảnh nhỏ, kết quả và bot đang làm gì '
        '(logs/replay/<phiên>/index.html).',
    'Open session replay': 'Mở bản xem lại phiên',
    'No replay yet: switch on "Record a session replay" and run the bot.':
        'Chưa có phiên nào: bật "Ghi lại phiên để xem lại" rồi chạy bot.',
    'Opened ': 'Đã mở ',
    'Port': 'Cổng',
    'The page is at http://127.0.0.1:<port>/': 'Trang nằm ở http://127.0.0.1:<cổng>/',
    'Password for the page': 'Mật khẩu của trang',
    'Added to the address as ?t=<password>. Required before the page is opened to the network.':
        'Được thêm vào địa chỉ dạng ?t=<mật khẩu>. Bắt buộc trước khi mở trang ra mạng.',
    'Reachable from my network': 'Truy cập được từ mạng của tôi',
    'Also answer other devices on your network (your phone on Wi-Fi). Needs the password below.':
        'Cũng nhận các thiết bị khác trong mạng của bạn (điện thoại qua Wi-Fi). Cần mật khẩu bên '
        'dưới.',
    'Open web dashboard': 'Mở bảng điều khiển web',
    'Show status, the emulator screen, the log and Start / Pause / Stop as a web page on this '
    'computer.':
        'Hiện trạng thái, màn hình giả lập, log và Bật / Tạm dừng / Dừng dưới dạng trang web trên '
        'máy này.',
    'Switch on "Web dashboard" first.': 'Bật "Bảng điều khiển web" trước đã.',
    'The web page could not start; see the Logs page.':
        'Không khởi động được trang web; xem trang Nhật ký.',
    'Dashboard: ': 'Bảng điều khiển: ',
    'Extra emulators, e.g. second=5565, third=5575':
        'Các giả lập thêm, ví dụ second=5565, third=5575',
    'One extra bot per emulator instance: name=ADB port, separated by commas. Each gets its own '
    'settings and logs in runtime/instances/<name>.':
        'Mỗi bot thêm ứng một instance giả lập: tên=cổng ADB, cách nhau bằng dấu phẩy. Mỗi bot có '
        'cài đặt và log riêng trong runtime/instances/<tên>.',
    'Run the extra bots without a window': 'Chạy các bot thêm không cửa sổ',
    'Each extra bot then shows as a web page instead (ports 8766, 8767, ...).':
        'Mỗi bot thêm khi đó hiển thị dưới dạng trang web (các cổng 8766, 8767, ...).',
    'Start the farm': 'Bắt đầu farm nhiều bot',
    'Stop the farm': 'Dừng farm nhiều bot',
    'Farm: ': 'Farm: ',
    'on port': 'ở cổng',
    'started': 'đã khởi động',
    'Extra bots stopped.': 'Các bot thêm đã dừng.',
    'List the extra emulators first, for example: second=5565, third=5575':
        'Liệt kê các giả lập thêm trước đã, ví dụ: second=5565, third=5575',
    'Economy and ledger report': 'Báo cáo kinh tế và sổ cái',
    'Run update check': 'Chạy kiểm tra cập nhật',
    'Checking the screens... (about 15 seconds, do not touch the emulator)':
        'Đang kiểm tra các màn hình... (khoảng 15 giây, đừng chạm vào giả lập)',
    'Stop the bot first: the update check uses the game by itself.':
        'Dừng bot trước đã: bước kiểm tra cập nhật tự dùng game.',
    'Stop the bot first: settings are locked while it runs.':
        'Dừng bot trước đã: cài đặt bị khóa trong lúc nó chạy.',
    'Type your goal in "Goals in plain words" first.':
        'Gõ mục tiêu của bạn vào "Mục tiêu bằng lời thường" trước đã.',
    'Tools': 'Công cụ',
    'Buttons for the features above.': 'Các nút cho những tính năng phía trên.',

    # ------------------------------------------------------------------ Schedule: another device
    'Another device': 'Thiết bị khác',
    'When you open the game on your phone, the bot steps aside, then comes back.':
        'Khi bạn mở game trên điện thoại, bot nhường chỗ, rồi quay lại sau.',
    'Wait before reconnecting (minutes)': 'Chờ trước khi kết nối lại (phút)',
    'When the game says "Another device is connecting to this Village" (you opened it on your '
    'phone), the bot waits this many minutes and then reconnects by itself. 0 reconnects at '
    'once.':
        'Khi game hiện "Another device is connecting to this Village" (bạn mở game trên điện '
        'thoại), bot chờ bấy nhiêu phút rồi tự kết nối lại. 0 là kết nối lại ngay.',

    # ------------------------------------------------------------------ Donations (2.1.x)
    'Give what the request asks for': 'Đúng theo yêu cầu xin quân',
    'When a request names the troops and spells it wants (the "Requested:" row in the chat), the '
    'bot gives exactly those: the game shows them in colour in the donation window. A request '
    'that names nothing gets what is listed in "What to donate". Turn this off to give the "What '
    'to donate" list to every request.':
        'Khi một yêu cầu nêu rõ quân và thần chú nó muốn (dòng "Requested:" trong chat), bot cho '
        'đúng những thứ đó: game hiện chúng bằng màu trong cửa sổ ủng hộ. Yêu cầu không nêu gì sẽ '
        'nhận theo danh sách "Ủng hộ quân gì". Tắt mục này nếu muốn cho mọi yêu cầu theo danh '
        'sách "Ủng hộ quân gì".',
    'Donation-only mode': 'Chỉ ủng hộ (không tấn công)',
    'No attacks at all: the bot keeps the clan chat open and donates the moment a request '
    'appears. Gives what a request asks for, otherwise what is listed in "What to donate"; '
    'requests it cannot fill are left alone. Play hours, breaks and stop conditions still apply.':
        'Hoàn toàn không tấn công: bot giữ chat Hội mở và ủng hộ ngay khi có yêu cầu. Cho đúng thứ '
        'yêu cầu xin, nếu không thì theo danh sách "Ủng hộ quân gì"; yêu cầu nào không thể điền thì '
        'bỏ qua. Giờ chơi, nghỉ giải lao và điều kiện dừng vẫn áp dụng.',
    'Look at the chat every (seconds)': 'Soi chat mỗi (giây)',
    'How often the open chat is checked for a new request. 1 is the fastest.':
        'Bao lâu thì soi chat đang mở một lần xem có yêu cầu mới. 1 là nhanh nhất.',
    'What to donate, e.g. troop_edragon:1, troop_balloon:5, spell_rage:1, troop_valkyrie:max':
        'Ủng hộ quân gì, ví dụ troop_edragon:1, troop_balloon:5, spell_rage:1, troop_valkyrie:max',
    'Comma list of \'tab_key:count\' to donate per request. The count is 1 when left out; \'max\' '
    'gives as many as the request takes (castles differ in size).':
        'Danh sách cách nhau bằng dấu phẩy dạng \'tab_key:số_lượng\' để ủng hộ cho mỗi yêu cầu. '
        'Bỏ trống thì số lượng là 1; \'max\' cho bằng đúng số lượng yêu cầu cần (mỗi Lâu đài Hội '
        'kích cỡ khác nhau).',
    'Every 5 min opens clan chat and fills requests: what a request asks for (see "Give what the '
    'request asks for"), otherwise the troops/spells listed in DONATE_TROOPS.':
        'Cứ 5 phút mở chat Hội và điền các yêu cầu: theo đúng thứ yêu cầu xin (xem "Đúng theo yêu '
        'cầu xin quân"), nếu không thì theo quân/thần chú liệt kê trong DONATE_TROOPS.',

    # ------------------------------------------------------------------ AllTroops strategy (2.1.x port)
    'AllTroops (any army)': 'Toàn quân (mọi army)',

    # ------------------------------------------------------------------ Auto-upgrade type filter (2.1.x)
    'Only upgrade these types': 'Chỉ nâng cấp các loại này',
    'Tick whole groups, or single buildings inside them (for example only the King and the '
    'Queen under Heroes). Everything ticked off = every building. Walls are upgraded by the '
    'separate wall switch below, not by this tree.':
        'Tích cả nhóm, hoặc từng công trình riêng lẻ bên trong (ví dụ chỉ Vua và Nữ hoàng trong '
        'nhóm Tướng). Bỏ hết tích = nâng cấp mọi công trình. Tường được nâng bằng công tắc '
        '"Nâng cấp Tường" riêng bên dưới, không qua cây này.',
    'Choose upgrade types': 'Chọn công trình được nâng cấp',
    'All types': 'Mọi công trình',
    'Select all': 'Chọn tất cả',
    'Clear all': 'Bỏ chọn hết',
    'Defense': 'Phòng thủ',
    'Resource': 'Tài nguyên',
    'Army': 'Quân đội',
    'Trap': 'Bẫy',
    'Hero': 'Tướng',
    'Wall': 'Tường',
    'Other': 'Khác',
    'Cannon': 'Pháo', 'Archer Tower': 'Tháp Cung thủ', 'Mortar': 'Cối',
    'Air Defense': 'Phòng không', 'Wizard Tower': 'Tháp Pháp sư', 'Air Sweeper': 'Máy Quét không',
    'Hidden Tesla': 'Tesla ẩn', 'Bomb Tower': 'Tháp Bom', 'X-Bow': 'Nỏ X',
    'Inferno Tower': 'Tháp Địa ngục', 'Eagle Artillery': 'Pháo Đại bàng', 'Scattershot': 'Pháo Tán xạ',
    'Monolith': 'Monolith', 'Ricochet Cannon': 'Pháo Dội ngược', 'Multi-Gear Tower': 'Tháp Bánh răng',
    'Flask Tower': 'Tháp Lọ thuốc',
    'Barbarian King': 'Vua Man di', 'Archer Queen': 'Nữ hoàng Cung thủ', 'Grand Warden': 'Đại Hộ vệ',
    'Royal Champion': 'Royal Champion', 'Minion Prince': 'Minion Prince', 'Duke': 'Duke',
    'Walls': 'Tường',
    'Gold Mine': 'Mỏ vàng', 'Elixir Collector': 'Máy bơm Tiên dược', 'Dark Elixir Drill': 'Máy khoan Tiên dược hắc ám',
    'Gold Storage': 'Kho vàng', 'Elixir Storage': 'Kho Tiên dược', 'Dark Elixir Storage': 'Kho Tiên dược hắc ám',
    'Army Camp': 'Trại lính', 'Barracks': 'Doanh trại', 'Dark Barracks': 'Doanh trại Hắc ám',
    'Laboratory': 'Phòng thí nghiệm', 'Spell Factory': 'Nhà máy Thần chú',
    'Dark Spell Factory': 'Nhà máy Thần chú Hắc ám', 'Clan Castle': 'Lâu đài Hội',
    'Workshop': 'Xưởng chế tạo', 'Blacksmith': 'Lò rèn', 'Pet House': 'Nhà linh thú',
    'Bomb': 'Bom', 'Spring Trap': 'Bẫy Lò xo', 'Giant Bomb': 'Bom khổng lồ',
    'Air Bomb': 'Bom không', 'Seeking Air Mine': 'Mìn không tự tìm', 'Skeleton Trap': 'Bẫy Bộ xương',
    'Tornado Trap': 'Bẫy Lốc xoáy',
    'Town Hall': 'Nhà Chính', "Builder's Hut": 'Túp lều thợ xây',

    # ------------------------------------------------------------------ Compact MyBot form (NEW_UI.md)
    'Log': 'Nhật ký',
    'Village & Builders': 'Làng & Thợ',
    'Clan & Schedule': 'Hội & Lịch',
    'Statistics': 'Thống kê',
    'System': 'Hệ thống',
    'This tab is not built yet (see NEW_UI.md).':
        'Tab này đang được xây dựng theo NEW_UI.md — bắt đầu từ TAB 1.',
    'Activity log': 'Nhật ký hoạt động',
    'Clear log': 'Xóa log',
    'Open log file': 'Mở file log',
    'Stars & farm per hour': 'Kết quả sao & farm/giờ',
    'Bot control': 'Điều khiển Bot',
    'Start': 'Khởi động',
    'Resume': 'Tiếp tục',
    'Pause': 'Tạm dừng',
    'Stop': 'Dừng Bot',
    'ADB screenshot': 'Chụp ADB',
    'Lock settings while running': 'Khóa cài đặt khi đang chạy',
    'Session stats & quick switches': 'Thống kê phiên & bật nhanh',
    'Run': 'Chạy',
    'Walls': 'Tường',
    'Idle': 'Nhàn rỗi',
    'Stopping': 'Đang dừng',
    'Ready': 'Sẵn sàng',
    'Saved: {}': 'Đã lưu: {}',
    'Screenshot failed': 'Chụp màn hình thất bại',

    # ------------------------------------------------------------------ TAB 2: attack
    'Strategy & Loot 50%': 'Chiến lược & Loot 50%',
    'Base filter & early exit': 'Lọc nhà & Kết thúc',
    'Fine tuning & tournaments': 'Tinh chỉnh & Giải đấu',
    'Loot 50% maxxing': 'Tối đa hóa loot 50%',
    'Loot 50%': 'Loot 50%',
    'Army slot': 'Khung quân',
    'Destroy %': 'Phá hủy %',
    'Hero skills': 'Kỹ năng tướng',
    'Randomize': 'Ngẫu nhiên hóa',
    'Attack strategy': 'Chiến lược tấn công',
    'Strategy': 'Chiến lược',
    'Army': 'Quân',
    'CSV script': 'Script CSV',
    'ONNX red line': 'Ranh giới ONNX',
    'Attack directions': 'Số hướng tấn công',
    '1 Direction (Random)': '1 hướng (ngẫu nhiên)',
    '2 Directions (Random)': '2 hướng (ngẫu nhiên)',
    '3 Directions (Random)': '3 hướng (ngẫu nhiên)',
    'All Directions': 'Tất cả hướng',
    'Drop troops along the deploy border from models/deploy_zone.onnx (off: the outer map '
    'edges are used).':
        'Thả quân theo ranh giới từ models/deploy_zone.onnx (tắt: dùng viền bản đồ bên ngoài).',
    'Native 860x732 home core: AllTroops only. Walls, upgrades, chores, clan war '
    'and multi-village are detached while they are rebuilt.':
        'Core Home Village 860x732: chỉ chạy Toàn quân (AllTroops). Tường, nâng cấp, việc phụ, '
        'clan war và đa làng đang tạm tách để dựng lại.',
    'Min dark': 'Hắc ám tối thiểu',
    'Min gold': 'Vàng tối thiểu',
    'Min elixir': 'Tiên dược tối thiểu',
    'Farm XP: hit every base': 'Cày XP: đánh mọi nhà',
    'Early exit': 'Kết thúc sớm',
    'Stars': 'Sao',
    'Damage %': 'Phá hủy %',
    'No change (s)': 'Không đổi (giây)',
    'Deploy fine tuning': 'Tinh chỉnh thả quân',
    'Hero delay': 'Trễ kỹ năng tướng',
    'Delay (s)': 'Trễ (giây)',
    'Air spread': 'Dàn quân không',
    'Spread (px)': 'Độ rộng (px)',
    'Ranked & Clan War': 'Xếp hạng & Hội chiến',
    'Ranked': 'Giải Xếp hạng',
    'Ranked/day': 'Trận Xếp hạng/ngày',
    'Auto signup': 'Tự đăng ký',
    'Clan war': 'Hội chiến',
    'Base filter': 'Lọc nhà',
    'Fine tuning': 'Tinh chỉnh',
    'Loot 50% & base filter': 'Loot 50% & Lọc nhà',
    'Strategy & fine tuning': 'Chiến lược & Tinh chỉnh',
    'Ranked tournaments': 'Giải đấu Xếp hạng',
    'Clan War and CWL': 'Chiến tranh Bộ lạc và CWL',
    'War attacks': 'Số lượt đánh',
    'War strategy': 'Chiến lược chiến tranh',
    'War script': 'Script chiến tranh',

    # ------------------------------------------------------------------ TAB 3-6
    'Collect & upgrade': 'Thu thập & Nâng cấp',
    'Helpers & Super Troops': 'Trợ lý & Quân siêu cấp',
    'Collecting': 'Thu thập',
    'Loot cart too': 'Thu cả xe loot',
    'Event rewards': 'Thưởng sự kiện',
    'Auto upgrades': 'Tự nâng cấp',
    'Buildings & heroes': 'Công trình & Tướng',
    'Only these types': 'Chỉ các loại này',
    'Equipment': 'Trang bị',
    'BB battles': 'Đánh Làng Builder',
    'Battles/visit': 'Trận/lượt ghé',
    'Visit every (min)': 'Ghé mỗi (phút)',
    'BB only': 'Chỉ Làng Builder',
    'BB buildings': 'Công trình Làng Builder',
    'Star lab': 'Lab sao',
    'Use helpers': 'Dùng trợ lý',
    'Keep boosted': 'Luôn cường hóa',
    'Troops': 'Quân',
    'Potions first': 'Dùng bình trước',
    'Clan': 'Hội',
    'Schedule & stops': 'Lịch & Điều kiện dừng',
    'Donate': 'Ủng hộ',
    'Give what is asked': 'Đúng theo yêu cầu',
    'Donate list': 'Danh sách ủng hộ',
    'Games & capital': 'Sự kiện & Kinh đô',
    'Clan games': 'Sự kiện Hội',
    'Super challenges': 'Thử thách siêu cấp',
    'Raids/visit': 'Đột kích/lượt',
    'Only these hours': 'Chỉ các giờ này',
    'Take breaks': 'Nghỉ giữa phiên',
    'Enabled': 'Bật',
    'Hours': 'Giờ',
    'Session': 'Phiên',
    'Run time': 'Thời gian chạy',
    'Gold gained': 'Vàng cày được',
    'Elixir gained': 'Tiên dược cày được',
    'Dark elixir gained': 'Hắc ám cày được',
    'Farm per hour': 'Farm mỗi giờ',
    'Find emulators': 'Tìm giả lập',
    'Switch accounts': 'Chuyển tài khoản',
    'When loot full': 'Khi kho đầy',
    'When builders busy': 'Khi thợ bận',
    '✗ not installed.': '✗ chưa cài.',
    'Builder Base upgrades': 'Nâng cấp Làng Builder',
    'Builder apprentice': 'Thợ xây học việc',
    'Capital raids': 'Đột kích kinh đô Hội',
    'End hour': 'Giờ kết thúc',
    'Keep builders': 'Giữ thợ xây rảnh',
    'Lab assistant': 'Trợ lý phòng thí nghiệm',
    'Longest break': 'Nghỉ dài nhất',
    'Play at least': 'Chơi ít nhất',
    'Play at most': 'Chơi nhiều nhất',
    'Random breaks': 'Nghỉ ngẫu nhiên',
    'Request troops': 'Xin quân',
    'Shortest break': 'Nghỉ ngắn nhất',
    'Start hour': 'Giờ bắt đầu',
    'Start with': 'Bắt đầu với',
    'Switch every (min)': 'Chuyển mỗi (phút)',
    'Test connection': 'Thử kết nối',
    '• Works with any army, no script needed\n• Wave 1: tanks and wall breakers, siege machine '
    'first\n• Wave 2: healers, then every other troop and event card\n• Wave 3: heroes, then '
    'their abilities\n• Spells are never used\n• Drop points come from the deploy-zone model '
    '(models/deploy_zone.onnx): just outside the red zone, all around the base':
        '• Chạy với mọi quân đội, không cần script\n• Đợt 1: tanker và kẻ phá tường, cỗ máy công '
        'thành đi đầu\n• Đợt 2: Healer, rồi tới toàn bộ quân và thẻ event còn lại\n• Đợt 3: các '
        'Tướng, rồi kích hoạt kỹ năng\n• Không bao giờ dùng thần chú\n• Điểm thả lấy từ model '
        'vùng thả (models/deploy_zone.onnx): ngay ngoài vùng đỏ, quanh toàn bộ căn cứ',

    # ------------------------------------------------------------------ Updates UI (2.1.x)
    'A new version of Clash Rekt Bot is available': 'Đã có phiên bản mới của Clash Rekt Bot',
    'Updates': 'Cập nhật',
    'New versions come from the Releases page on GitHub.':
        'Các phiên bản mới đến từ trang Releases trên GitHub.',
    'Look for new versions': 'Tự tìm phiên bản mới',
    'When the app starts and every 6 hours. Only the release information is downloaded from '
    'GitHub; nothing about you is sent.':
        'Khi app mở và cứ sau 6 giờ. Chỉ thông tin bản phát hành được tải từ GitHub; không gửi bất '
        'cứ gì về bạn.',
    'Install updates by themselves': 'Tự cài cập nhật',
    'Downloads a new version in the background and installs it after a {n}-second notice. Never '
    'while the bot is running: then it waits until the bot stops.':
        'Tải phiên bản mới ở nền rồi cài sau {n} giây báo trước. Không bao giờ cài khi bot đang '
        'chạy: khi đó nó chờ bot dừng lại.',
    '  Check now': '  Kiểm tra ngay',
    "  What's new": '  Có gì mới',
    'Not looking for new versions.': 'Không tự tìm phiên bản mới nữa.',
    'This is version {}.': 'Đây là phiên bản {}.',
    ' This copy is a git checkout: update it with "git pull".':
        ' Bản này là bản checkout git: cập nhật bằng "git pull".',
    '  Update ready: {}': '  Sẵn sàng cài: {}',
    '  Update to: {}': '  Cập nhật lên: {}',
    '  Go back to {}': '  Quay về {}',
    'Clash Rekt Bot {} is out: click for details':
        'Clash Rekt Bot {} đã ra mắt: bấm để xem chi tiết',
    'This is an extra bot started by the main app: the main app handles updates.':
        'Đây là bot thêm được app chính khởi động: app chính lo việc cập nhật.',
    'Looking for a new version…': 'Đang tìm phiên bản mới…',
    'Could not look for a new version: ': 'Không tìm được phiên bản mới: ',
    'Could not look for a new version.': 'Không tìm được phiên bản mới.',
    'You have the newest version ({}).': 'Bạn đang dùng phiên bản mới nhất ({}).',
    'You have the newest version, {}.': 'Bạn đang dùng phiên bản mới nhất, {}.',
    'Version {} is out (you chose to skip it).':
        'Phiên bản {} đã ra mắt (bạn đã chọn bỏ qua).',
    'Version {} is out, but it did not start on this computer: Check now offers it again.':
        'Phiên bản {} đã ra mắt, nhưng nó không chạy được trên máy này: "Kiểm tra ngay" sẽ đề nghị '
        'lại.',
    'Version {} is out.': 'Phiên bản {} đã ra mắt.',
    'Update available': 'Có bản cập nhật',
    'Clash Rekt Bot {} is out': 'Clash Rekt Bot {} đã ra mắt',
    'You have {cur}. Update now closes the app, installs {v} and opens it again, usually in '
    'under a minute. Settings, accounts, logs and your own attack scripts are kept, and if {v} '
    'does not start, {cur} comes back by itself.':
        'Bạn đang dùng {cur}. "Cập nhật ngay" sẽ đóng app, cài {v} rồi mở lại, thường dưới một '
        'phút. Cài đặt, tài khoản, log và các script tấn công của bạn được giữ nguyên, và nếu {v} '
        'không chạy, {cur} sẽ tự quay lại.',
    ' The bot is running: it is stopped first and started again after the update.':
        ' Bot đang chạy: nó sẽ được dừng trước và bật lại sau khi cập nhật.',
    'You have {cur}. This release cannot be installed from inside the app: download the '
    'installer for your system from the release page.':
        'Bạn đang dùng {cur}. Bản phát hành này không cài được từ trong app: hãy tải bộ cài cho '
        'hệ thống của bạn từ trang phát hành.',
    'You have {cur}, which is too old to update itself to {v}. Install {v} once with the '
    'installer from the release page; after that, updates install from inside the app.':
        'Bạn đang dùng {cur}, quá cũ để tự cập nhật lên {v}. Cài {v} một lần bằng bộ cài từ trang '
        'phát hành; sau đó các bản cập nhật sẽ cài được ngay trong app.',
    'You have {}. This copy is a git checkout: update it with "git pull".':
        'Bạn đang dùng {}. Bản này là bản checkout git: cập nhật bằng "git pull".',
    '_No release notes._': '_Không có ghi chú phát hành._',
    'Skip this version': 'Bỏ qua phiên bản này',
    'Later': 'Để sau',
    'Update now': 'Cập nhật ngay',
    'Open the release page': 'Mở trang phát hành',
    'Version {} skipped: it is not offered again by itself.':
        'Đã bỏ qua phiên bản {}: nó sẽ không tự đề nghị nữa.',
    'The bot is running. Stop it, install the update, and start it again afterwards?':
        'Bot đang chạy. Dừng bot, cài bản cập nhật, rồi bật lại sau?',
    'Stopping the bot for the update…': 'Đang dừng bot để cập nhật…',
    'Downloading the update…': 'Đang tải bản cập nhật…',
    'Cancel': 'Hủy',
    'Updating Clash Rekt Bot': 'Đang cập nhật Clash Rekt Bot',
    'Downloading version {}…': 'Đang tải phiên bản {}…',
    'Checking the update…': 'Đang kiểm tra bản cập nhật…',
    'Downloading the update… {} of {} MB': 'Đang tải bản cập nhật… {} / {} MB',
    'Downloading the update… {} MB': 'Đang tải bản cập nhật… {} MB',
    'Update cancelled.': 'Đã hủy cập nhật.',
    'The update could not be downloaded: ': 'Không tải được bản cập nhật: ',
    'The update could not be downloaded.': 'Không tải được bản cập nhật.',
    'Try again later, or download the installer from the release page.':
        'Thử lại sau, hoặc tải bộ cài từ trang phát hành.',
    'The update could not be started.': 'Không bắt đầu được bản cập nhật.',
    'Installing version {}: the app closes and opens again by itself.':
        'Đang cài phiên bản {}: app tự đóng rồi mở lại.',
    'Installing Clash Rekt Bot {}…': 'Đang cài Clash Rekt Bot {}…',
    'Updating': 'Đang cập nhật',
    'The app closes now and opens again by itself in a moment.':
        'App sẽ đóng ngay bây giờ và tự mở lại sau một lát.',
    'Version {} is out: downloading it in the background…':
        'Phiên bản {} đã ra mắt: đang tải ở nền…',
    'Version {} is ready: it installs when the bot stops.':
        'Phiên bản {} đã sẵn sàng: nó sẽ cài khi bot dừng.',
    'Update ready': 'Bản cập nhật đã sẵn sàng',
    'Install now': 'Cài ngay',
    'Not now': 'Để sau',
    'Clash Rekt Bot {} is ready.': 'Clash Rekt Bot {} đã sẵn sàng.',
    'It installs in {} s: the app closes and opens again by itself. Settings, accounts and logs '
    'are kept.':
        'Nó sẽ cài sau {} giây: app tự đóng rồi mở lại. Cài đặt, tài khoản và log được giữ nguyên.',
    'Version {} is ready: it is offered again when the bot stops or the app starts.':
        'Phiên bản {} đã sẵn sàng: sẽ đề nghị lại khi bot dừng hoặc app mở.',
    'Go back to the previous version': 'Quay về phiên bản trước',
    'Go back to version {}? The app closes and opens again by itself. Settings and logs are '
    'kept.':
        'Quay về phiên bản {}? App tự đóng rồi mở lại. Cài đặt và log được giữ nguyên.',
    'Go back': 'Quay về',
    'Could not go back.': 'Không quay về được.',
    'Going back to Clash Rekt Bot {}…': 'Đang quay về Clash Rekt Bot {}…',
    'Updated': 'Đã cập nhật',
    'Clash Rekt Bot is back on version {}.': 'Clash Rekt Bot đã quay về phiên bản {}.',
    'Clash Rekt Bot was updated to version {}.': 'Clash Rekt Bot đã cập nhật lên phiên bản {}.',
    'Update did not work': 'Cập nhật không thành công',
    'The update did not work.': 'Bản cập nhật không thành công.',
    'Details are in .crb/updates/updater.log in the app folder.':
        'Chi tiết nằm trong .crb/updates/updater.log trong thư mục app.',
    'Buildings & heroes': 'Công trình & tướng',
    'Auto upgrades': 'Tự nâng cấp',
    'Keep builders': 'Giữ thợ xây rảnh',
    'Only these types': 'Chỉ các loại này',
    'Laboratory': 'Phòng thí nghiệm',
    'Pet House': 'Nhà linh thú',
    'Equipment': 'Trang bị',
    'Walls': 'Tường',
    'Loot 50%': 'Loot 50%',
    'Army slot': 'Khung quân',
    'Destroy %': 'Phá hủy mục tiêu (%)',
    'Hero skills': 'Dùng kỹ năng tướng',
    'Randomize': 'Ngẫu nhiên hóa mỗi trận',
    'Min gold': 'Vàng tối thiểu',
    'Min elixir': 'Tiên dược tối thiểu',
    'Min dark': 'Hắc ám tối thiểu',
    'Farm XP: hit every base': 'Cày XP: đánh mọi căn cứ',
    'Early exit': 'Kết thúc sớm',
    'Stars': 'Đạt số sao',
    'Damage %': 'Đạt phá hủy (%)',
    'No change (s)': 'Không đổi (giây)',
    'Strategy': 'Chiến lược',
    'Army': 'Quân sử dụng',
    'CSV script': 'Script CSV',
    'Hero delay': 'Trễ kỹ năng tướng',
    'Delay (s)': 'Thời gian trễ (giây)',
    'Air spread': 'Dàn quân không quân',
    'Spread (px)': 'Độ rộng (px)',
    'Ranked': 'Đánh giải Xếp hạng',
    'Ranked/day': 'Trận Xếp hạng / ngày',
    'Auto signup': 'Tự động đăng ký giải',
    'Clan war': 'Đánh Hội chiến / CWL',
    'War attacks': 'Số lượt đánh',
    'War strategy': 'Chiến lược chiến tranh',
    'War script': 'Script chiến tranh',
    'Collect resources': 'Thu thập tài nguyên',
    'Loot cart too': 'Thu cả xe chiến lợi phẩm',
    'Event rewards': 'Thưởng sự kiện',
    'Remove obstacles': 'Dọn chướng ngại vật',
    'BB battles': 'Chiến đấu Căn cứ Thợ xây',
    'Battles/visit': 'Số trận / lần ghé',
    'Visit every (min)': 'Ghé mỗi (phút)',
    'BB only': 'Chỉ Căn cứ Thợ xây',
    'BB buildings': 'Công trình Thợ xây',
    'Star lab': 'Phòng thí nghiệm Sao',
    'Use helpers': 'Dùng người hỗ trợ',
    'Builder apprentice': 'Thợ xây học việc',
    'Lab assistant': 'Trợ lý phòng thí nghiệm',
    'Keep boosted': 'Luôn cường hóa',
    'Troops': 'Quân cần cường hóa',
    'Potions first': 'Dùng bình thuốc trước',
    'Request troops': 'Xin quân từ Hội',
    'Donate': 'Ủng hộ quân',
    'Give what is asked': 'Ủng hộ đúng yêu cầu',
    'Donate list': 'Danh sách ủng hộ',
    'Clan games': 'Trò chơi Hội',
    'Super challenges': 'Ưu tiên thử thách siêu cấp',
    'Selected Clan Games Challenges': 'Chọn nhiệm vụ Trò chơi Hội',
    'Capital raids': 'Đột kích kinh đô Hội',
    'Raids/visit': 'Lượt đột kích / lần ghé',
    'Only these hours': 'Chỉ chơi trong khung giờ này',
    'Start hour': 'Giờ bắt đầu',
    'End hour': 'Giờ kết thúc',
    'Take breaks': 'Nghỉ giải lao ngẫu nhiên',
    'Play at least': 'Chơi ít nhất (phút)',
    'Play at most': 'Chơi nhiều nhất (phút)',
    'Shortest break': 'Nghỉ ngắn nhất (phút)',
    'Longest break': 'Nghỉ dài nhất (phút)',
    'Switch profile on break': 'Đổi acc khi nghỉ giải lao',
    'Enabled': 'Bật tự động dừng',
    'Attacks': 'Số trận tấn công',
    'Hours': 'Số giờ chạy',
    'Gold': 'Lượng vàng',
    'Elixir': 'Lượng tiên dược',
    'Dark elixir': 'Lượng hắc ám',
    'ADB address': 'Địa chỉ ADB',
    'ADB port': 'Cổng ADB',
    'Switch accounts': 'Luân phiên tài khoản',
    'Start with': 'Bắt đầu với',
    'Accounts': 'Số lượng tài khoản',
    'Switch every (min)': 'Chuyển mỗi (phút)',
    'When loot full': 'Khi kho đầy',
    'When builders busy': 'Khi thợ bận',
    'Lock settings while running': 'Khóa cài đặt khi đang chạy',
    'ADB screenshot': 'Chụp ADB',
    'Donation-only mode': 'Chỉ quyên góp (không đánh)',
    'Poll every (s)': 'Kiểm tra chat mỗi (giây)',
    'Phone clash wait (min)': 'Chờ điện thoại (phút)',
    'Detected red line': 'Ranh giới đỏ phát hiện',
    'Run': 'Chạy',
    'Walls': 'Tường',
    'Self-healing buttons': 'Tự sửa ảnh nút',
    'Canary update check': 'Kiểm tra màn hình',
    'Safe rescue home': 'Cố về làng khi kẹt',
    'Econ Next (skip base)': 'Bỏ qua theo loot/h',
    'Dark weight': 'Hệ số hắc ám',
    'Max skips': 'Số lần Next tối đa',
    'Idle when full': 'Nghỉ khi kho đầy',
    'Idle time (min)': 'Thời gian nghỉ (phút)',
    'Ledger audit': 'Kiểm tra sổ sách loot',
    'Fast upgrade check': 'Nâng cấp nhanh (5p)',
    'Upgrade order': 'Thứ tự nâng cấp',
    'War-aware heroes': 'Giữ tướng cho Hội chiến',
    'Spends aware': 'Chọn nhà theo kho chứa',
    'Min other (k)': 'Tài nguyên khác (k)',
    'Min dark': 'Hắc ám tối thiểu',
    'Learn skip TH': 'Học bỏ qua cấp TH',
    'Learn log': 'Ghi log học máy',
    'Min samples': 'Số trận tối thiểu',
    'Min stars': 'Số sao tối thiểu',
    'Dragon path': 'Hướng thả rồng',
    'Telegram remote': 'Điều khiển Telegram',
    'Bot token': 'Token Bot',
    'Chat ID': 'Chat ID',
    'Notify attacks': 'Báo kết quả trận',
    'Daily summary': 'Báo cáo hằng ngày',
    'Summary hour': 'Giờ gửi báo cáo',
    'Discord webhook': 'Discord Webhook',
    'Notify Discord': 'Gửi tin Discord',
    'Session replay': 'Ghi lại trận đánh',
    'Web dashboard': 'Bảng điều khiển Web',
    'Web port': 'Cổng Web',
    'LAN reachable': 'Mở mạng LAN',
    'Web password': 'Mật khẩu Web',
    'Farm instances': 'Danh sách giả lập thêm',
    'Headless farm': 'Chạy ẩn nhiều bot',
    'Auto & Updates': 'Tự động & Cập nhật',
    'Smart Attacks': 'Tấn công thông minh',
    'Remote & Web': 'Từ xa & Web',
}

