# crb/translations_vi.py - Vietnamese translations for the Clash Rekt Bot UI.
#
# Keys are the exact English source strings used by crb.settings_catalog (labels + help),
# crb.schema (TITLES, page subtitles, card titles/hints), strategy help and choice display
# names. crb.i18n.t(s) looks the key up here when the language is 'vi' (the default).
# A missing key simply falls back to English, so the app never breaks because of a typo here.

VI_SETTINGS = {
    # ------------------------------------------------------------------ navigation pages
    'Dashboard': 'Bảng điều khiển',
    'Attack': 'Tấn công',
    'Village': 'Làng',
    'Village & Builders': 'Làng & Thợ',
    'Clan & Events': 'Hội & Sự kiện',
    'Clan & Schedule': 'Hội & Lịch',
    'Schedule': 'Lịch trình',
    'Statistics': 'Thống kê',
    'System': 'Hệ thống',
    'Smart': 'Thông minh',
    'Accounts': 'Tài khoản',
    'Emulator': 'Giả lập',
    'Logs': 'Nhật ký',
    'Appearance & Help': 'Giao diện & Trợ giúp',
    'Smart goal': 'Mục tiêu thông minh',
    'Shared_prefs (Push / Pull)': 'Chuyển acc Shared_prefs (Root / SU)',
    'Profile name:': 'Tên tài khoản:',
    'Account name (e.g. acc1)': 'Tên tài khoản (vd: acc1)',
    'Pull (Save acc)': 'Pull (Lưu acc)',
    'Push (Load acc)': 'Push (Nạp acc)',
    'Check root': 'Kiểm tra quyền',
    'Pulling current account...': 'Đang lưu tài khoản hiện tại...',
    'Pushing account into game...': 'Đang nạp tài khoản vào game...',
    'Saved account: {}': 'Đã lưu tài khoản: {}',
    'Loaded account: {}': 'Đã nạp tài khoản: {}',
    'Please select an account first.': 'Vui lòng chọn hoặc nhập tên tài khoản trước.',

    # ------------------------------------------------------------------ page subtitles (schema PAGES)
    'Choose how the bot attacks and which bases are worth it.':
        'Chọn cách bot tấn công và loại căn cứ nào đáng đánh.',
    'Chores the bot does in your home village between attacks.':
        'Những việc bot làm ở làng chính giữa các lần tấn công.',
    'Builder Base battles and upgrades.': 'Chiến đấu và nâng cấp Căn cứ Thợ xây.',
    'Donations, Clan Games and the Clan Capital.': 'Ủng hộ, Trò chơi Hội và Kinh đô Hội.',
    'When the bot plays, rests and stops.': 'Khi nào bot chơi, nghỉ và dừng.',

    # ------------------------------------------------------------------ Attack page cards
    '50% Loot Maxxing': 'Tối đa hóa loot 50%',
    'Fast 1-star loot attacks: 50% gives the star, the star gives the loot bonus, and the battle '
    'ends after ~15 s. Replay army: 11 Electro Dragons; Queen, King, Warden, Minion Prince '
    '(+ pets); 11 Earthquake, 2 Freeze, 1 Totem. Other armies work too.':
        'Tấn công cướp tài nguyên nhanh 1 sao: 50% phá hủy cho Sao, Sao cho Thưởng sao, và trận '
        'kết thúc sau ~15 giây. Quân replay: 11 Rồng điện; các Tướng (King, Queen, Warden, '
        'Minion Prince + linh thú); 11 Thần chú Động đất, 2 Thần chú Đóng băng, 1 Totem. '
        'Quân khác cũng chạy tốt.',
    'Strategy': 'Chiến lược',
    'Pick the attack plan that matches your army.': 'Chọn kế hoạch tấn công phù hợp với quân của bạn.',
    'Which bases to attack': 'Đánh căn cứ nào',
    'Bases with less loot than this are skipped (Next).':
        'Căn cứ có loot ít hơn mức này sẽ bị bỏ qua (Next).',
    'End battles early': 'Kết thúc trận sớm',
    'Leave a battle once it has done enough, to save time.':
        'Rời trận khi đã đủ mục tiêu, để tiết kiệm thời gian.',
    'Fine tuning': 'Tinh chỉnh',
    'Advanced: only change these if attacks need adjusting.':
        'Nâng cao: chỉ nên chỉnh khi cách tấn công cần điều chỉnh.',
    'Ranked tournaments': 'Giải đấu xếp hạng',
    'Uses tournament attacks (no loot). Sign-up stays off unless you turn it on.':
        'Dùng lượt tấn công của giải đấu (không có loot). Chỉ tự đăng ký khi bạn bật.',
    'Clan War and CWL': 'Hội chiến và Giải đấu Hội chiến',
    'Uses your real war attacks on the recommended target. Off unless you turn it on.':
        'Dùng lượt Hội chiến thật của bạn đánh mục tiêu được đề xuất. Mặc định tắt cho đến khi bạn bật.',

    # ------------------------------------------------------------------ Village page cards
    'Resources': 'Tài nguyên',
    'Upgrades': 'Upgrades',
    'Village & Resources': 'Village & Resources',
    'Auto Upgrades': 'Auto Upgrades',
    'Building and Hero': 'Building & Hero',
    'Building & Hero': 'Building & Hero',
    'Army Upgrades': 'Army Upgrades',
    'Hero Equipment': 'Hero Equipment',
    'Pet': 'Pet',
    'These spend your resources: each one is off until you turn it on.':
        'Những mục này tiêu tài nguyên của bạn: mỗi mục đều tắt cho đến khi bạn bật.',
    'Helper Hut': 'Lều người hỗ trợ',
    'Super Troops': 'Quân siêu cấp',

    # ------------------------------------------------------------------ Builder page cards
    'Battles': 'Chiến đấu',
    'Spend Builder Base resources on visits.': 'Tiêu tài nguyên Căn cứ Thợ xây trong các lần ghé thăm.',

    # ------------------------------------------------------------------ Clan page cards
    'Donations': 'Ủng hộ',
    'Clan Games': 'Trò chơi Hội',
    'Clan Capital': 'Kinh đô Hội',

    # ------------------------------------------------------------------ Schedule page cards
    'Play hours': 'Giờ chơi',
    'Outside these hours the game is closed.': 'Ngoài khung giờ này game sẽ bị đóng.',
    'Breaks': 'Nghỉ giải lao',
    'Random breaks, like putting the phone down.': 'Nghỉ ngẫu nhiên, như kiểu cất điện thoại xuống.',
    'Stop automatically': 'Dừng tự động',
    '0 means "no limit".': '0 nghĩa là "không giới hạn".',

    # ------------------------------------------------------------------ schema.TITLES (friendly row titles)
    # Keys are the ENGLISH TITLE VALUES (schema.title() passes these to t()), not config keys.
    'Attack strategy': 'Chiến lược tấn công',
    'Attack script': 'Script tấn công',
    'Drop troops on the detected red line': 'Thả quân theo đường ranh giới phát hiện được',
    'Army to use': 'Quân đội sử dụng',
    'Minimum gold': 'Vàng tối thiểu',
    'Minimum elixir': 'Tiên dược tối thiểu',
    'Minimum dark elixir': 'Tiên dược hắc ám tối thiểu',
    'XP farming: attack every base': 'Cày XP: đánh mọi căn cứ',
    'Custom hero ability delay': 'Độ trễ kỹ năng tướng tùy chỉnh',
    'Hero ability delay (seconds)': 'Độ trễ kỹ năng tướng (giây)',
    'Custom air troop spread': 'Độ dàn quân không quân tùy chỉnh',
    'Air troop spread (pixels)': 'Độ dàn quân không quân (pixel)',
    'End battles early': 'Kết thúc trận sớm',
    'End at this many stars': 'Kết thúc khi đạt số sao này',
    'End at this damage %': 'Kết thúc ở mức phá hủy % này',
    'End when nothing changes for (s)': 'Kết thúc khi không có gì thay đổi trong (giây)',
    'Attack in Ranked tournaments': 'Đánh giải đấu Xếp hạng',
    'Ranked attacks per day': 'Số trận Xếp hạng mỗi ngày',
    'Sign up for tournaments automatically': 'Tự động đăng ký giải đấu',
    'Attack in Clan War / CWL': 'Đánh Hội chiến / Giải đấu Hội chiến',
    'War attacks per war': 'Số lượt đánh mỗi Hội chiến',
    'War strategy': 'Chiến lược chiến tranh',
    'War script': 'Script chiến tranh',
    'Collect resources': 'Thu thập tài nguyên',
    'Collect the loot cart too': 'Thu cả xe chiến lợi phẩm',
    'Claim free event rewards': 'Nhận phần thưởng sự kiện miễn phí',
    'Remove obstacles': 'Dọn chướng ngại vật',
    'Upgrade buildings and heroes': 'Upgrade buildings and heroes',
    'Keep builders free': 'Keep builders free',
    'Laboratory research': 'Laboratory research',
    'Pet House upgrades': 'Pet House upgrades',
    'Hero equipment upgrades': 'Hero equipment upgrades',
    'Upgrade Walls': 'Upgrade walls',
    'Upgrade walls': 'Upgrade walls',
    'Use the Helper Hut': 'Dùng Lều người hỗ trợ',
    'Builder Apprentice': 'Thợ xây học việc',
    'Lab Assistant': 'Trợ lý phòng thí nghiệm',
    'Keep Super Troops boosted': 'Giữ quân siêu cấp được cường hóa',
    'Super Troops to boost (max 2)': 'Quân siêu cấp cần cường hóa (tối đa 2)',
    'Use Super Potions first': 'Dùng Thuốc siêu cấp trước',
    'Builder Base battles': 'Chiến đấu Căn cứ Thợ xây',
    'Battles per visit': 'Số trận mỗi lần ghé',
    'Visit every (minutes)': 'Ghé thăm mỗi (phút)',
    'Builder Base ONLY mode': 'Chỉ Căn cứ Thợ xây (không đánh làng chính)',
    'Upgrade Builder Base buildings': 'Nâng cấp công trình Căn cứ Thợ xây',
    'Star Laboratory research': 'Nghiên cứu Phòng thí nghiệm Sao',
    'Request troops from the clan': 'Xin quân từ Hội',
    'Donate to clan requests': 'Ủng hộ cho yêu cầu của Hội',
    'What to donate': 'Ủng hộ quân gì',
    'Play Clan Games': 'Chơi Trò chơi Hội',
    'Prefer Super Troop challenges': 'Ưu tiên thử thách quân siêu cấp',
    'Clan Capital raids': 'Đột kích kinh đô Hội',
    'Raid attacks per visit': 'Số đợt đột kích mỗi lần ghé',
    'Only play during set hours': 'Chỉ chơi trong khung giờ định sẵn',
    'Start hour (0-23)': 'Giờ bắt đầu (0-23)',
    'End hour (0-23)': 'Giờ kết thúc (0-23)',
    'Take random breaks': 'Nghỉ ngẫu nhiên',
    'Play at least (minutes)': 'Chơi ít nhất (phút)',
    'Play at most (minutes)': 'Chơi nhiều nhất (phút)',
    'Shortest break (minutes)': 'Nghỉ ngắn nhất (phút)',
    'Longest break (minutes)': 'Nghỉ dài nhất (phút)',
    'Stop automatically': 'Dừng tự động',
    'After this many attacks': 'Sau số trận tấn công này',
    'After this many hours': 'Sau số giờ này',
    'After gaining this much gold': 'Sau khi cày được lượng vàng này',
    'After gaining this much elixir': 'Sau khi cày được lượng elixir này',
    'After gaining this much dark elixir': 'Sau khi cày được lượng Tiên dược hắc ám này',
    'Switch between accounts': 'Luân phiên giữa các tài khoản',
    'Start with account': 'Bắt đầu với tài khoản',
    'Number of accounts': 'Số lượng tài khoản',
    'Switch every (minutes)': 'Chuyển mỗi (phút)',
    'Switch when storages are full': 'Chuyển khi kho đã đầy',
    'Switch when all builders are busy': 'Chuyển khi mọi thợ xây đang bận',

    # ------------------------------------------------------------------ catalogue labels without a TITLES override
    'Army slot for this strategy': 'Khung quân dùng cho chiến lược này',
    'End at about this damage %': 'Kết thúc ở khoảng mức phá hủy % này',
    'Use hero abilities': 'Dùng kỹ năng tướng',
    'Vary every attack (human-like)': 'Ngẫu nhiên hóa mỗi trận đánh (giống người chơi)',

    # ------------------------------------------------------------------ catalogue help texts
    'Each home-village cycle spends spare gold/elixir upgrading walls (walls.upgrade_walls); '
    'skipped for 1 h once no wall is left to upgrade.':
        'Mỗi chu trình ở làng chính, dùng phần vàng/elixir dư để nâng cấp tường '
        '(walls.upgrade_walls); tạm bỏ qua 1 giờ khi không còn tường nào để nâng.',
    'Only attack a searched base whose gold is at least this much (ignored by XP farming).':
        'Chỉ đánh căn cứ tìm được khi vàng của nó đạt tối thiểu mức này (bỏ qua khi cày XP).',
    'Only attack a searched base whose elixir is at least this much (ignored by XP farming).':
        'Chỉ đánh căn cứ tìm được khi Tiên dược của nó đạt tối thiểu mức này (bỏ qua khi cày XP).',
    'Only attack a searched base whose dark elixir is at least this much (ignored by XP farming).':
        'Chỉ đánh căn cứ tìm được khi Tiên dược hắc ám của nó đạt tối thiểu mức này (bỏ qua khi cày XP).',
    'Before each search, taps the Clan Castle request button when available and sends the request.':
        'Trước mỗi lần tìm căn cứ, bấm nút xin quân ở Lâu đài Hội khi có sẵn và gửi yêu cầu.',
    'Each home cycle opens Clan Games, picks/handles challenges (army edits, CG troop requests).':
        'Mỗi chu trình làng chính, mở Trò chơi Hội, chọn/xử lý thử thách (chỉnh quân, xin quân Trò chơi Hội).',
    'Prefer super-troop (cgsuper_*) Clan Games challenges, falling back to regular ones.':
        'Ưu tiên thử thách quân siêu cấp (cgsuper_*) trong Trò chơi Hội, không có thì dùng thử thách thường.',
    'Use a custom delay before re-tapping heroes to fire their ability (instead of the built-in delay).':
        'Dùng độ trễ tùy chỉnh trước khi bấm lại tướng để kích hoạt kỹ năng (thay cho độ trễ mặc định).',
    'Seconds to wait before the hero ability re-tap.':
        'Số giây chờ trước khi bấm lại để kích hoạt kỹ năng tướng.',
    'Override the width (px) of the line along which air troops are dropped.':
        'Ghi đè độ rộng (px) của hàng dọc theo đó quân không quân được thả.',
    'Drop-line width in screen pixels used for air troops.':
        'Độ rộng hàng thả quân (theo pixel màn hình) dùng cho quân không quân.',
    'Strategy used for multiplayer attacks (also the fallback for war/ranked).':
        'Chiến lược dùng khi đánh multiplayer (cũng là dự phòng cho chiến tranh/giải đấu).',
    'CSV attack script (basename in CSV/Attack) run by the Custom Script strategy; '
    'unset = PHMOD-DragLoon.':
        'Script tấn công CSV (tên file trong CSV/Attack) được chạy bởi chiến lược Script tùy chỉnh; '
        'chưa đặt = PHMOD-DragLoon.',
    'Detects the dashed deploy border while scouting and starts every script vector there '
    '(MyBot style); off = outer map edges.':
        'Phát hiện đường ranh giới thả quân (nét đứt) khi do thám và bắt đầu mọi vector script từ đó '
        '(kiểu MyBot); tắt = theo viền bản đồ bên ngoài.',
    'Saved army (quick-train) slot selected before attacking; Current Army = keep whatever is trained.':
        'Khung quân đã lưu (huấn luyện nhanh) được chọn trước khi đánh; Quân hiện tại = dùng đúng quân đang huấn luyện.',
    'Every attack: dragons round three sides, heroes on the fourth, all Earthquakes on the Town Hall, '
    'then End Battle once 1 star and the target damage are reached (~15 s per attack, star bonus '
    'included). Overrides the attack strategy above.':
        'Mỗi trận: rồng bao quanh ba phía, các Tướng ở phía thứ tư, toàn bộ Thần chú Động đất dồn '
        'vào Nhà Chính, rồi Kết thúc trận khi đủ 1 Sao và đạt mức phá hủy mục tiêu (~15 giây mỗi '
        'trận, đã kèm Thưởng sao). Ghi đè chiến lược tấn công phía trên.',
    'Save the replay army in an in-game army slot (11 Electro Dragons, Queen, King, Warden, Minion '
    'Prince + pets, 11 Earthquake, 2 Freeze, 1 Totem) and pick that slot: the bot trains it before '
    'attacking. "Current Army" = use whatever is trained (other troops work too).':
        'Lưu quân của replay vào một khung quân trong game (11 Rồng điện, King, Queen, Warden, '
        'Minion Prince + linh thú, 11 Thần chú Động đất, 2 Thần chú Đóng băng, 1 Totem) rồi chọn '
        'khung đó: bot sẽ tự huấn luyện trước khi đánh. "Quân hiện tại" = dùng đúng quân đang có '
        '(quân khác cũng chạy tốt).',
    'The battle is ended once this damage (plus a random 0-6 %) and 1 star are reached.':
        'Trận được kết thúc khi đạt mức phá hủy này (cộng thêm 0-6 % ngẫu nhiên) và đã đủ 1 Sao.',
    'Fire each hero ability a few seconds after the Earthquakes, in a random order.':
        'Kích hoạt kỹ năng của từng Tướng vài giây sau khi thả Thần chú Động đất, theo thứ tự ngẫu nhiên.',
    'Randomises tap spots, spacing, sweep direction, hero sides and order, every pause and the exit '
    'point, so no two attacks look the same.':
        'Ngẫu nhiên hóa vị trí bấm, khoảng cách, hướng quét, phía và thứ tự tướng, mọi độ trễ và điểm '
        'thoát trận, để không hai trận nào giống nhau.',
    "On war Battle Day, attacks the game's \"Recommended target\" using real war attacks.":
        'Vào Ngày chiến đấu của Hội chiến, đánh "mục tiêu được đề xuất" bằng lượt Hội chiến thật.',
    'Maximum war attacks the bot spends per war.':
        'Số lượt Hội chiến tối đa bot dùng cho mỗi Hội chiến.',
    'Strategy used for war attacks (falls back to SELECTED_ATTACK_STRATEGY if unset).':
        'Chiến lược dùng cho lượt chiến tranh (nếu chưa đặt thì dùng lại chiến lược tấn công thường).',
    'CSV script for war attacks when the war strategy is Custom Script; unset = CSV_ATTACK_SCRIPT.':
        'Script CSV cho lượt chiến tranh khi chiến lược chiến tranh là Script tùy chỉnh; chưa đặt = dùng script tấn công thường.',
    'Periodically sails to the Builder Base, fights battles, then returns home.':
        'Định kỳ qua Căn cứ Thợ xây, đánh vài trận, rồi trở về làng chính.',
    'Builder Base battles per visit (also per loop in BB-only mode).':
        'Số trận Căn cứ Thợ xây mỗi lần ghé (cũng là mỗi vòng lặp trong chế độ chỉ Căn cứ Thợ xây).',
    'Minutes between Builder Base visits.': 'Số phút giữa các lần ghé Căn cứ Thợ xây.',
    'Skips the home village entirely: stays on the Builder Base battling back to back '
    '(scheduler/end conditions still apply).':
        'Bỏ hẳn làng chính: ở lại Căn cứ Thợ xây đánh liên tục từng trận '
        '(lịch trình/điều kiện dừng vẫn áp dụng).',
    'When the Battle menu shows "Sign Up!/Join Tournament" on the Ranked card, signs up '
    '(once per session).':
        'Khi menu Battle hiện "Sign Up!/Join Tournament" trên thẻ Xếp hạng, bot tự đăng ký '
        '(một lần mỗi phiên).',
    'Every 10 min on the home village taps full collectors, gem box and gem mine '
    '(also collects on BB visits).':
        'Cứ 10 phút, thu tài nguyên từ các mỏ đã đầy cùng Hộp ngọc và Mỏ ngọc ở làng chính '
        '(cũng thu khi ghé Căn cứ Thợ xây).',
    'During resource collection also opens and collects the loot cart.':
        'Khi thu thập tài nguyên, đồng thời mở và lấy cả Xe chở chiến lợi phẩm.',
    'Every 3 h opens the Events window and claims free rewards.':
        'Cứ 3 giờ, mở cửa sổ Sự kiện và nhận các phần thưởng miễn phí.',
    'Every 30 min finds obstacles (templates/obstacles) and removes them with a free builder.':
        'Cứ 30 phút, tìm chướng ngại vật (templates/obstacles) và dọn bằng một thợ xây đang rảnh.',
    'Every 30 min starts the first affordable building/hero upgrade(s) in the Build menu with free '
    'builders (max 3 per run).':
        'Cứ 30 phút, bắt đầu nâng cấp công trình/Tướng đầu tiên đủ điều kiện trong menu Xây bằng '
        'các thợ xây rảnh (tối đa 3 mỗi lượt).',
    'Builders reserved (not used) by building auto-upgrades.':
        'Số thợ xây được giữ lại (không dùng đến) cho việc nâng cấp công trình tự động.',
    'Every 30 min starts the first affordable Laboratory research.':
        'Cứ 30 phút, bắt đầu nghiên cứu Phòng thí nghiệm đầu tiên đủ điều kiện.',
    'Every 30 min starts the first affordable Pet House upgrade.':
        'Cứ 30 phút, bắt đầu nâng cấp Nhà linh thú đầu tiên đủ điều kiện.',
    'Every 30 min upgrades one affordable hero equipment at the Blacksmith (spends ores).':
        'Cứ 30 phút, nâng cấp một trang bị Tướng đủ điều kiện ở Lò rèn (tiêu Quặng).',
    'On Builder Base visits starts affordable BB building/hero/wall upgrades.':
        'Khi ghé Căn cứ Thợ xây, bắt đầu các nâng cấp công trình/Tướng/tường ở đó đủ điều kiện.',
    'On Builder Base visits starts an affordable Star Laboratory upgrade.':
        'Khi ghé Căn cứ Thợ xây, bắt đầu nâng cấp Phòng thí nghiệm Sao đủ điều kiện.',
    'When a ranked tournament is running and attacks remain, attacks via the Ranked card '
    '(strategy = RANKED_ATTACK_STRATEGY or SELECTED_ATTACK_STRATEGY).':
        'Khi giải xếp hạng đang diễn ra và còn lượt đánh, tấn công qua thẻ Xếp hạng '
        '(chiến lược = RANKED_ATTACK_STRATEGY hoặc chiến lược tấn công thường).',
    'Daily cap on ranked attacks made by the bot (counter resets at local midnight).':
        'Giới hạn số trận xếp hạng bot được đánh mỗi ngày (bộ đếm reset lúc nửa đêm theo giờ máy).',
    'Every 5 min opens clan chat and fills requests with the troops/spells listed in DONATE_TROOPS.':
        'Cứ 5 phút, mở chat Hội và điền các yêu cầu bằng quân/thần chú đã liệt kê trong DONATE_TROOPS.',
    "Comma list of 'tab_key:count' (count defaults to 1, min 1) to donate per request.":
        'Danh sách cách nhau bằng dấu phẩy, dạng "tab_key:số_lượng" (mặc định 1, tối thiểu 1) để quyên góp cho mỗi yêu cầu.',
    'Every 4 h checks for a raid weekend and uses Clan Capital raid attacks.':
        'Cứ 4 giờ, kiểm tra Đột kích Cuối tuần và dùng các lượt Đột kích kinh đô Hội.',
    'Maximum raid attacks attempted per capital visit.':
        'Số lượt đột kích tối đa được thử mỗi lần ghé thủ đô.',
    'Outside START..END hours closes Clash of Clans and idles until the start hour.':
        'Ngoài khung giờ BẮT ĐẦU..KẾT THÚC, đóng Clash of Clans và chờ đến giờ bắt đầu.',
    'Local hour at which play starts.': 'Giờ địa phương bắt đầu chơi.',
    'Local hour at which play stops (exclusive); may be earlier than start to wrap midnight.':
        'Giờ địa phương dừng chơi (không tính); có thể nhỏ hơn giờ bắt đầu để chạy qua nửa đêm.',
    'After a random play period closes CoC for a random break length, then relaunches.':
        'Sau một khoảng chơi ngẫu nhiên, đóng CoC để nghỉ một khoảng ngẫu nhiên, rồi mở lại.',
    'Lower bound (minutes) of random play time between breaks.':
        'Cận dưới (phút) của thời gian chơi ngẫu nhiên giữa hai lần nghỉ.',
    'Upper bound (minutes) of random play time between breaks.':
        'Cận trên (phút) của thời gian chơi ngẫu nhiên giữa hai lần nghỉ.',
    'Lower bound (minutes) of a break.': 'Cận dưới (phút) của một lần nghỉ.',
    'Upper bound (minutes) of a break.': 'Cận trên (phút) của một lần nghỉ.',
    'Stops the bot (END_CONDITION) as soon as any non-zero target below is reached.':
        'Dừng bot (END_CONDITION) ngay khi đạt bất kỳ mục tiêu khác 0 nào dưới đây.',
    'Stop after this many attacks this session (0 = off; BB-only battles count).':
        'Dừng sau số trận tấn công này trong phiên (0 = tắt; trận ở chế độ chỉ Căn cứ Thợ xây cũng tính).',
    'Stop after this many hours (0 = off).': 'Dừng sau số giờ này (0 = tắt).',
    'Stop once gold gained this session reaches this (0 = off).':
        'Dừng khi vàng cày được trong phiên đạt mức này (0 = tắt).',
    'Stop once elixir gained this session reaches this (0 = off).':
        'Dừng khi Tiên dược cày được trong phiên đạt mức này (0 = tắt).',
    'Stop once dark elixir gained this session reaches this (0 = off).':
        'Dừng khi Tiên dược hắc ám cày được trong phiên đạt mức này (0 = tắt).',
    'Every random 2-4 h opens the Helper Hut and assigns the enabled helpers to the longest '
    'running upgrade.':
        'Cứ 2-4 giờ ngẫu nhiên, mở Lều người hỗ trợ và phân các Người hỗ trợ đang bật vào nâng cấp '
        'đang chạy lâu nhất.',
    'Assign the Builder Apprentice.': 'Phân công Thợ xây học việc.',
    'Assign the Lab Assistant.': 'Phân công Trợ lý phòng thí nghiệm.',
    'Every 6 h opens the Super Troop barrel and boosts the listed troops that are not active.':
        'Cứ 6 giờ, mở khu quân siêu cấp và cường hóa các quân đã liệt kê mà chưa được kích hoạt.',
    'Comma list of super troop names (lower-cased, spaces -> underscores), at most 2 used.':
        'Danh sách tên quân siêu cấp cách nhau bằng dấu phẩy (viết thường, khoảng trắng -> dấu gạch dưới), dùng tối đa 2.',
    'Boost with a Super Potion when one is available instead of paying dark elixir.':
        'Cường hóa bằng Thuốc siêu cấp khi có sẵn, thay vì trả Tiên dược hắc ám.',
    'Attacks the first base found, bypassing the Min Gold/Elixir/Dark filter.':
        'Đánh căn cứ đầu tiên tìm được, bỏ qua bộ lọc Vàng/Tiên dược/Tiên dược hắc ám tối thiểu.',
    'After deployment, checks every 2 s and taps End Battle/Surrender when a non-zero condition '
    'below is met.':
        'Sau khi thả quân, kiểm tra mỗi 2 giây và bấm Kết thúc/Xóa bỏ khi thỏa bất kỳ điều kiện khác 0 nào dưới đây.',
    'End the battle once this many stars are earned (0 = off).':
        'Kết thúc trận khi đạt được số sao này (0 = tắt).',
    'End the battle once destruction reaches this percent (0 = off).':
        'Kết thúc trận khi mức phá hủy đạt phần trăm này (0 = tắt).',
    'End the battle when damage and loot have not changed for this many seconds (0 = off).':
        'Kết thúc trận khi phá hủy và loot không đổi trong số giây này (0 = tắt).',
    'Rotates between calibrated CoC accounts (profiles); at Start calibrates profiles if needed, '
    'then loads each profile config on switch.':
        'Luân phiên giữa các tài khoản CoC đã hiệu chỉnh (profile); lúc Start sẽ hiệu chỉnh profile '
        'nếu cần, rồi nạp config của từng profile mỗi khi chuyển.',
    'Enabled profile the bot switches to first at Start.':
        'Profile đang bật mà bot chuyển tới đầu tiên lúc Start.',
    'Number of accounts to calibrate; at Start, re-calibrates when larger than the calibrated '
    'profile count.':
        'Số tài khoản cần hiệu chỉnh; lúc Start, sẽ hiệu chỉnh lại khi số này lớn hơn số profile đã hiệu chỉnh.',
    'Minutes on a village before switching to the next enabled profile (minimum play time with '
    'Switch when Builders Busy).':
        'Số phút ở một làng trước khi chuyển sang profile đang bật tiếp theo (thời gian chơi tối thiểu '
        'khi bật Chuyển khi thợ xây bận).',
    'Switch village only when all storages are full; the bot STOPS when every enabled profile has '
    'been full.':
        'Chỉ chuyển làng khi mọi kho đã đầy; bot sẽ DỪNG khi mọi profile đang bật đều đã đầy.',
    'Switch village once every builder is working and Switch Every minutes have passed.':
        'Chuyển làng khi mọi thợ xây đang bận và đã trôi qua số phút "Chuyển mỗi".',
    "Template-match score needed to find this account's card on the Supercell ID profile screen "
    'when switching.':
        'Điểm khớp mẫu cần thiết để tìm thẻ tài khoản này trên màn hình profile Supercell ID khi chuyển.',
    'Emulator preset: drives launch/restart/process detection and the default ADB port.':
        'Cài đặt giả lập: quyết định việc mở/khởi động lại/phát hiện tiến trình và cổng ADB mặc định.',
    'Host part of the ADB target (host:port).': 'Phần host của địa chỉ ADB (host:cổng).',
    'Port part of the ADB target; digits only.': 'Phần cổng của địa chỉ ADB; chỉ nhập chữ số.',

    # ------------------------------------------------------------------ depends_on reason wording
    'on': 'bật',
    'off': 'tắt',
    ' or ': ' hoặc ',
    '(Needs: {})': '(Cần: {})',

    # ------------------------------------------------------------------ choice display names
    'Custom Script (CSV)': 'Script tùy chỉnh (CSV)',
    'Electric Dragon/Loon': 'Rồng điện/Khinh khí cầu',
    'Dragon/Loon': 'Rồng/Khinh khí cầu',
    'Valkyrie + Quake': 'Valkyrie + Động đất',
    'Super Minion + Quake': 'Minion siêu cấp + Động đất',
    'Super Barbarian': 'Man di siêu cấp',
    'BArch / Goblin': 'BArch / Yêu tinh',
    'Current Army': 'Quân hiện tại',
    'Slot 1': 'Khung 1', 'Slot 2': 'Khung 2', 'Slot 3': 'Khung 3', 'Slot 4': 'Khung 4',
    'Slot 5': 'Khung 5', 'Slot 6': 'Khung 6', 'Slot 7': 'Khung 7', 'Slot 8': 'Khung 8',
    '(first enabled account)': '(tài khoản đang bật đầu tiên)',
    'Other': 'Khác',

    # ------------------------------------------------------------------ TextField placeholders (catalog labels)
    'What to donate, e.g. troop_edragon:1, troop_balloon:5, spell_rage:1':
        'Quân cần ủng hộ, ví dụ troop_edragon:1, troop_balloon:5, spell_rage:1',
    'Troops to boost (max 2), e.g. sneaky_goblin, super_wall_breaker':
        'Quân cần cường hóa (tối đa 2), ví dụ sneaky_goblin, super_wall_breaker',

    # ------------------------------------------------------------------ strategy help (army suggestions)
    '• Any # Electro Dragons\n• Any # Balloons\n• Up to 5 Rage +  4 Freeze\n• Funnel with up to '
    '4 heroes\n• Any siege machine (preferably Stone Slammer)\n• CC: Any troop with 1 Rage + '
    '1 Freeze':
        '• Rồng điện tùy số lượng\n• Khinh khí cầu tùy số lượng\n• Tối đa 5 Thần chú Thịnh nộ + '
        '4 Thần chú Đóng băng\n• Mở đường (funnel) với tối đa 4 Tướng\n• Vũ khí phá thành bất kỳ '
        '(nên dùng Stone Slammer)\n• Lâu đài Hội: quân bất kỳ kèm 1 Thịnh nộ + 1 Đóng băng',
    '• Any # Dragons\n• Any # Balloons\n• Up to 5 Rage +  4 Freeze\n• Funnel with up to 4 '
    'heroes\n• Any siege machine (preferably Stone Slammer)\n• CC: Any troop with 1 Rage + 1 Freeze':
        '• Rồng tùy số lượng\n• Khinh khí cầu tùy số lượng\n• Tối đa 5 Thần chú Thịnh nộ + '
        '4 Thần chú Đóng băng\n• Mở đường (funnel) với tối đa 4 Tướng\n• Vũ khí phá thành bất kỳ '
        '(nên dùng Stone Slammer)\n• Lâu đài Hội: quân bất kỳ kèm 1 Thịnh nộ + 1 Đóng băng',
    '• Any # Valkyries\n• 11x Earthquake\n• Funnel with up to 4 heroes\n• Any siege machine '
    '(preferably Wall Wrecker or Log Launcher)\n• CC: Super Valkyrie & Super Yeti with Totem '
    'Spells(Will drop on th)':
        '• Valkyrie tùy số lượng\n• 11 Thần chú Động đất\n• Mở đường (funnel) với tối đa 4 Tướng\n'
        '• Vũ khí phá thành bất kỳ (nên dùng Wall Wrecker hoặc Log Launcher)\n'
        '• Lâu đài Hội: Valkyrie siêu cấp & Yeti siêu cấp kèm Totem (sẽ thả vào Nhà Chính)',
    '• Any #Super Minions\n• 11x Earthquake\n• Funnel with up to 4 heroes\n• Any siege machine '
    '(preferably Wall Wrecker or Log Launcher)\n• CC: Super Valkyrie & Super Yeti with Totem '
    'Spells(Will drop on th)':
        '• Minion siêu cấp tùy số lượng\n• 11 Thần chú Động đất\n• Mở đường (funnel) với tối đa 4 Tướng\n'
        '• Vũ khí phá thành bất kỳ (nên dùng Wall Wrecker hoặc Log Launcher)\n'
        '• Lâu đài Hội: Valkyrie siêu cấp & Yeti siêu cấp kèm Totem (sẽ thả vào Nhà Chính)',
    '• Super Barbarians (any count)\n• Wall Breakers optional\n• 2+ Rage\n• Heroes and any siege\n'
    '• Script: CSV\\Attack\\ACBot-Super Barb.csv':
        '• Man di siêu cấp (số lượng tùy ý)\n• Có thể thêm Kẻ phá tường\n• 2 Thần chú Thịnh nộ trở lên\n'
        '• Tướng và vũ khí phá thành bất kỳ\n• Script: CSV\\Attack\\ACBot-Super Barb.csv',
    '• Barbarians, Archers and/or Goblins (normal or super)\n• No spells needed\n• Spreads all '
    'around the base to farm outside collectors\n• Script: CSV\\Attack\\ACBot-BArch Goblin.csv':
        '• Man di, Cung thủ và/hoặc Yêu tinh (thường hoặc siêu cấp)\n• Không cần thần chú\n'
        '• Dàn quanh căn cứ để cướp các mỏ tài nguyên vòng ngoài\n• Script: CSV\\Attack\\ACBot-BArch Goblin.csv',
    '• Throwers with the army in the script NOTE lines\n• Script: CSV\\Attack\\PHMOD-Thrower '
    'Smash.csv':
        '• Thrower với quân đội ghi trong các dòng NOTE của script\n• Script: CSV\\Attack\\PHMOD-Thrower Smash.csv',
    '• Runs a MyBot/PHMOD-format attack script from CSV\\Attack\n• Train the army listed in the '
    'script (TRAIN lines / NOTE header)\n• Troops missing from your bar are skipped\n• Add your '
    'own scripts by dropping .csv files into CSV\\Attack':
        '• Chạy script tấn công định dạng MyBot/PHMOD từ CSV\\Attack\n• Huấn luyện quân được liệt kê '
        'trong script (dòng TRAIN / phần NOTE)\n• Quân không có trong thanh quân sẽ bị bỏ qua\n'
        '• Thêm script của riêng bạn bằng cách đặt file .csv vào CSV\\Attack',

    # ------------------------------------------------------------------ Compact Form (NEW_UI.md)
    'Loot 50% & base filter': 'Loot 50% & Lọc nhà',
    'Strategy & fine tuning': 'Chiến lược & Tinh chỉnh',
    'Ranked & Clan War': 'Xếp hạng & Hội chiến',
    'Collect & upgrade': 'Thu thập & Nâng cấp',
    'Helpers & Super Troops': 'Trợ lý & Quân siêu cấp',
    'Clan & Schedule': 'Hội & Lịch',
    'Schedule & Stop': 'Lịch & Điều kiện dừng',
    'Session stats & quick switches': 'Thống kê phiên & Bật nhanh',
    'Bot control': 'Điều khiển Bot',
    'Activity log': 'Nhật ký hoạt động',
    'Stars & farm per hour': 'Kết quả sao & farm/giờ',
    'Find emulators': 'Tìm giả lập',
    'Test connection': 'Thử kết nối',
    'Clear log': 'Xóa log',
    'Open log file': 'Mở file log',
}

