"""Cac phep kiem pixel trang thai man hinh, port tu MyBot ScreenCoordinates.au3.

Nguon: MyBot.run -> COCBot/functions/Config/ScreenCoordinates.au3 (90 entry co mau)

Cach AutoIt lam:
    _CheckPixel($aSomeName)  -> so mau tai (x, y) voi mau ky vong, sai so <= tol

Uu diem so voi template matching:
  * 1 lan GetPixel, khong crop/resize/correlate -> micro giay thay vi mili giay
  * khong phu thuoc file PNG template
  * 10 nam cong dong MyBot da hieu chinh tung mau

Nhuoc diem: mau de lech khi Supercell doi giao dien -> phai cap nhat tay.
Vi vay dung ket hop: pixel mau cho cau hoi nhanh, template cho cau hoi kho.

OFFSET: MyBot cong $g_iBottomOffsetY (=60) va $g_iMidOffsetY (=30) vao truc Y.
Da cong san vao tung toa do duoi day, nen dung truc tiep screen[y, x].
"""

from __future__ import annotations

import numpy as np

BOTTOM_OFFSET_Y = 60   # MyBot: $g_iDEFAULT_HEIGHT(780) - 720
MID_OFFSET_Y = 30      # MyBot: (780 - 720) / 2


# (x, y, rgb, tolerance) â€” rgb la so nguyen 0xRRGGBB nhu AutoIt
PIXEL_CHECKS = {
    'is_main': (840, 53, 0xFF41FF, 20),  # Main Village, Elixir icon
    'is_on_builder_base': (844, 65, 0x992EFC, 15),  # Builder Base, Elixir bar
    'find_match_button': (470, 20 + BOTTOM_OFFSET_Y, 0xD8A420, 10),  # Find Multiplayer Match Button, Attack Screen 860x780 without shield
    'is_attack_shield': (250, 415 + MID_OFFSET_Y, 0xE8E8E0, 10),  # Attack window, white shield verification window
    'no_shield': (524, 18, 0x494C4D, 15),  # Main Screen, charcoal pixel center of shield when no shield is present / BS5.10 March 2023
    'have_shield': (523, 19, 0xEBF7FB, 15),  # Main Screen, Silver pixel top center of shield
    'have_per_guard': (523, 19, 0x7E4CDB, 15),  # Main Screen, Purple Pixel Top of Shield
    'shield_info_button': (515, 10, 0x7ABDE3, 15),  # Main Screen, Blue pixel upper part of 'i'
    'is_shield_info': (675, 155, 0xFF8D95, 20),  # Main Screen, Shield Info window, red pixel right of X
    'surrender_button': (70, 545 + BOTTOM_OFFSET_Y, 0xCE0D0E, 40),  # Surrender Button, Attack Screen (End Battle August 2023)
    'confirm_surrender': (535, 435 + MID_OFFSET_Y, 0x6DBC1F, 30),  # Confirm Surrender Button, Attack Screen, green color on button?
    'cancel_fight': (822, 48, 0xD80408, 20),  # Cancel Fight Scene
    'cancel_fight2': (830, 59, 0xD80408, 20),  # Cancel Fight Scene 2nd pixel
    'end_fight_scene_btn': (430, 535 + MID_OFFSET_Y, 0xCAF16B, 20),  # August 2026 victory or defeat scene button top
    'end_fight_scene_avl': (430, 180 + MID_OFFSET_Y, 0xFEF18F, 20),  # August 2026 normal victory ribbon = gold
    'return_home_button': (430, 545 + MID_OFFSET_Y, 0xDFF883, 15),  # August 2026 Return Home Button
    'return_home_chest': (430, 565 + MID_OFFSET_Y, 0x84CD2C, 10),  # Claim Reward Button, End Battle Screen
    'chat_tab': (392, 290 + MID_OFFSET_Y, 0xF3AB28, 20),  # Chat Window Open, Main Screen
    'chat_tab2': (391, 310 + MID_OFFSET_Y, 0xFFFFFF, 20),  # Chat Window Open, Main Screen
    'chat_tab3': (392, 335 + MID_OFFSET_Y, 0xEA8A3B, 20),  # Chat Window Open, Main Screen
    'is_camp_full': (82, 177 + MID_OFFSET_Y, 0xFFFFFF, 10),  # Training Window, Overview screen White pixel in check mark with camp IS full
    'no_clouds_attack': (25, 546 + BOTTOM_OFFSET_Y, 0xCF0D0E, 20),  # Attack Screen: No More Clouds
    'won_one_star': (714, 538 + BOTTOM_OFFSET_Y, 0xCED8E4, 20),  # Center of 1st Star for winning attack on enemy
    'won_two_star': (739, 538 + BOTTOM_OFFSET_Y, 0xC3CEDF, 20),  # Center of 2nd Star for winning attack on enemy
    'won_three_star': (763, 538 + BOTTOM_OFFSET_Y, 0xC0C8C0, 20),  # Center of 3rd Star for winning attack on enemy
    'is_atk_dark_elixir_full': (698, 103, 0x270D33, 10),  # Attack Screen DE Resource bar is full
    'is_dark_elixir_full': (707, 102 + MID_OFFSET_Y, 0x270D33, 10),
    'is_gold_full': (657, 2 + MID_OFFSET_Y, 0xE7C00D, 10),
    'is_elixir_full': (657, 52 + MID_OFFSET_Y, 0xC027C0, 10),
    'main_storage_dark_full_light': (700, 97, 0x76657E, 20),  # Main Screen DE bar, upper light tone
    'main_storage_dark_full': (700, 103, 0x2A1036, 20),  # Main Screen DE full-limit point, lower dark tone
    'main_storage_gold_full_light': (651, 23, 0xF2D965, 15),  # Main Screen Gold bar, upper light tone
    'main_storage_gold_full': (651, 29, 0xE7C00D, 10),  # Main Screen Gold full-limit point, lower dark tone
    'main_storage_elixir_full_light': (651, 60, 0xD976D9, 15),  # Main Screen Elixir bar, upper light tone
    'main_storage_elixir_full': (651, 66, 0xC027C0, 15),  # Main Screen Elixir full-limit point, lower dark tone
    'perk_btn': (95, 243 + MID_OFFSET_Y, 0x7CD8E8, 10),  # Clan Info Page, Perk Button (blue); 800x780
    'is_gem_window1': (608, 240 + MID_OFFSET_Y, 0xEB1617, 20),  # Main Screen, pixel left of Red X to close gem window
    'is_gem_window2': (610, 246 + MID_OFFSET_Y, 0xCD161A, 20),  # Main Screen, pixel below Red X to close gem window
    'is_gem_window3': (625, 246 + MID_OFFSET_Y, 0xCE1519, 20),  # Main Screen, pixel below Red X to close gem window
    'is_gem_window4': (640, 246 + MID_OFFSET_Y, 0xCD151C, 20),  # Main Screen, pixel below Red X to close gem window
    'is_train_pg_chk1': (785, 146 + MID_OFFSET_Y, 0xFF8D95, 15),  # Main Screen, Train page open - left upper corner of x button. Updated 17.126.6
    'is_train_pg_chk2': (785, 146 + MID_OFFSET_Y, 0x80474B, 15),  # Main Screen, Train page open with Train bars - left upper corner of x button. Updated 17.126.6
    'rtn_home_cloud1': (56, 592 + BOTTOM_OFFSET_Y, 0x0A223F, 15),  # Cloud Screen, during search, blue pixel in left eye
    'rtn_home_cloud2': (72, 592 + BOTTOM_OFFSET_Y, 0x103F7E, 15),  # Cloud Screen, during search, blue pixel in right eye
    'shop_window_open': (804, 54, 0xC00508, 15),  # Red pixel in lower right corner of RED X to close shop window
    'treasury_window': (695, 138 + MID_OFFSET_Y, 0xFF8D95, 20),  # Redish pixel above X to close treasury window
    'attack_for_treasury': (88, 619 + MID_OFFSET_Y, 0xF0EBE8, 5),  # Red pixel below X to close treasury window
    'atk_has_dark_elixir': (33, 143, 0x2D2228, 10),  # Attack Page, Check for DE icon
    'village_has_dark_elixir': (828, 96, 0x4F3C57, 15),  # Main Page, Base has dark elixir storage
    'check_top_profile': (130, 350 + MID_OFFSET_Y, 0x6B7899, 5),
    'check_top_profile2': (160, 455 + MID_OFFSET_Y, 0x4E4D79, 5),
    'is_tab_open': (0, 145 + MID_OFFSET_Y, 0xECECE5, 25),  # Check if specific Tab is opened, X Coordinate is a dummy
    'won_one_star_atk_rprt': (325, 150 + MID_OFFSET_Y, 0xD9E0EA, 25),  # August 2026 normal report 1st star
    'won_two_star_atk_rprt': (398, 150 + MID_OFFSET_Y, 0xD3DCE9, 25),  # August 2026 normal report 2nd star
    'won_three_star_atk_rprt': (534, 150 + MID_OFFSET_Y, 0xD9E0EA, 25),  # August 2026 normal report 3rd star
    'next_btn': (720, 536 + BOTTOM_OFFSET_Y, 0xF57626, 15),  # August 2026 Next Button
    '12_or_more_slots': (850, 662 + BOTTOM_OFFSET_Y, 0x3A396E, 25),  # Attackbar Check if 12+ Slots exist
    'doub_row_attack_bar': (68, 486, 0xFC5D64, 20),
    'troop_is_deployed': (0, 0, 0x404040, 20),  # Attackbar Remain Check X and Y are Dummies
    'is_attack_page': (50, 548 + BOTTOM_OFFSET_Y, 0xD10D0E, 20),  # red button 'end battle' - left portion
    'is_attack_page2': (50, 548 + BOTTOM_OFFSET_Y, 0x5E0606, 20),  # red button 'end battle' hidden by empty siege - left portion
    'atk_rprt_decheck': (478, 396 + MID_OFFSET_Y, 0x312133, 20),  # August 2026 centered attack report
    'atk_rprt_trophy_check': (327, 189 + MID_OFFSET_Y, 0x514224, 30),  # August 23 update
    'atk_rprt_decheck2': (762, 403 + MID_OFFSET_Y, 0x5C4866, 20),  # August 2026 centered attack report
    'rtn_home_check1': (363, 545 + MID_OFFSET_Y, 0xBAE956, 20),
    'rtn_home_check2': (497, 545 + MID_OFFSET_Y, 0xBAE955, 20),
    'profile_report': (594, 456 + MID_OFFSET_Y, 0x4E4D79, 20),  # Dark Purple of Profile Page when no Attacks were made
    'login_with_supercell_id': (280, 640 + MID_OFFSET_Y, 0xDCF684, 20),  # Upper green button section 'Log in with Supercell ID' 0xB1E25A
    'login_with_supercell_id2': (266, 653 + MID_OFFSET_Y, 0xFFFFFF, 10),  # White Font 'Log in with Supercell ID'
    'button_setting': (824, 555 + MID_OFFSET_Y, 0xFFFFFF, 10),  # Setting button, Main Screen
    'is_setting_page': (785, 147, 0xF02227, 20),  # Profile window, Settings page open - red area of X button
    'list_account': (635, 230 + MID_OFFSET_Y, 0xFFFFFF, 20),  # Accounts list google, White
    'button_village_load': (515, 411 + MID_OFFSET_Y, 0x6EBD1F, 20),  # Load button, Green
    'text_box': (320, 160 + MID_OFFSET_Y, 0xFFFFFF, 10),  # Text box, White
    'button_village_okay': (500, 170 + MID_OFFSET_Y, 0x81CA2D, 20),  # Okay button, Green
    'button_connected_scid': (640, 160 + MID_OFFSET_Y, 0x2D89FD, 20),  # Setting screen, Supercell ID Connected button (Blue Part)
    'button_edit_army': (700, 495 + MID_OFFSET_Y, 0xD0F078, 25),
    'button_remove_troops_ok1': (723, 509 + MID_OFFSET_Y, 0xDAF582, 20),
    'button_remove_troops_ok2': (530, 435 + MID_OFFSET_Y, 0x6DBC1F, 20),
    'personal_challenge_open_button1': (149, 631 + BOTTOM_OFFSET_Y, 0xB7D0E4, 20),  # Personal Challenge Button
    'personal_challenge_open_button2': (149, 631 + BOTTOM_OFFSET_Y, 0xFDE575, 20),  # Personal Challenge Button with Gold Pass
    'personal_challenge_open_button3': (164, 606 + BOTTOM_OFFSET_Y, 0xFF1819, 20),  # Personal Challenge Button with red symbol
    'personal_challenge_close_button': (827, 100 + MID_OFFSET_Y, 0xEE1F23, 20),  # Personal Challenge Window Close Button - Jun23 Update
    'personal_challenge_rewards_avail': (450, 61 + MID_OFFSET_Y, 0xFD0B0C, 20),  # Personal Challenge - Red symbol showing available rewards - Jun23 Update
    'personal_challenge_rewards_tab': (385, 105 + MID_OFFSET_Y, 0x698293, 20),  # Personal Challenge - Rewards tab unchecked with Gold Pass - Jun23 Update
    'personal_challenge_perks_tab': (545, 105 + MID_OFFSET_Y, 0xEDB905, 20),  # Personal Challenge - Perks tab Checked - Dec23 Update
    'personal_challenge_left_edge': (30, 385 + MID_OFFSET_Y, 0x29231F, 20),  # Personal Challenge Window - Rewards tab - Black left edge
    'personal_challenge_cancel_btn': (288, 391 + MID_OFFSET_Y, 0xFFC877, 20),  # Personal Challenge Window - Cancel button at Storage Full msg
    'personal_challenge_ok_btn': (500, 391 + MID_OFFSET_Y, 0xDFF887, 20),  # Personal Challenge Window - Okay button at Storage Full msg
    'bbgold_end': (632, 406 + MID_OFFSET_Y, 0xFFE649, 20),  # Gold At the end Of BB attack

    # --- LANG PHU (Builder Base) ---
    # PrepareAttackBB.au3:17 — CheckBBGoldStorageFull, mau VANG o vach gioi han
    'bb_gold_full': (650, 29, 0xE7C00D, 10),
    # PrepareAttackBB.au3:27 — CheckBBElixirStorageFull, mau TIM o vach gioi han
    'bb_elixir_full': (650, 66, 0x8027FF, 10),
    # ScreenCoordinates.au3:24/57 — nhan dien dang o lang phu
    'is_on_builder_base': (844, 65, 0x992EFC, 15),
    'bb_trophies_anchor': (72, 133, 0x000000, 255),  # chi la moc, khong kiem mau
    # ScreenCoordinates.au3:58 — sao BB con lai tren nut Battle
    'bb_stars': (43, 530 + BOTTOM_OFFSET_Y, 0x000000, 255),  # moc toa do, CHUA co mau
}


def _rgb(pixel_bgr):
    """BGR (nhu OpenCV) -> 0xRRGGBB (nhu AutoIt)."""
    b, g, r = int(pixel_bgr[0]), int(pixel_bgr[1]), int(pixel_bgr[2])
    return (r << 16) | (g << 8) | b


def check_pixel(screen, key, capture=None):
    """Kiem tra 1 pixel theo entry trong PIXEL_CHECKS.

    Tuong duong _CheckPixel($aName) cua AutoIt: so tung kenh mau voi
    sai so <= tolerance (AutoIt dung _ColorCheck).

    screen : numpy BGR ca khung hinh
    key    : khoa trong PIXEL_CHECKS
    Tra ve True/False. False neu khong co entry hoac toa do ngoai anh.
    """
    spec = PIXEL_CHECKS.get(key)
    if spec is None or screen is None:
        return False
    x, y, rgb, tol = spec
    h, w = screen.shape[:2]
    if not (0 <= x < w and 0 <= y < h):
        return False
    b, g, r = (int(v) for v in screen[y, x][:3])
    er = abs(r - ((rgb >> 16) & 0xFF))
    eg = abs(g - ((rgb >> 8) & 0xFF))
    eb = abs(b - (rgb & 0xFF))
    return er <= tol and eg <= tol and eb <= tol


def pixel_distance(screen, key):
    """Sai so lon nhat giua mau thuc va mau ky vong (None neu khong co entry).

    Dung de hieu chinh: gia tri cang nho cang gan mau goc.
    """
    spec = PIXEL_CHECKS.get(key)
    if spec is None or screen is None:
        return None
    x, y, rgb, _tol = spec
    h, w = screen.shape[:2]
    if not (0 <= x < w and 0 <= y < h):
        return None
    b, g, r = (int(v) for v in screen[y, x][:3])
    er = abs(r - ((rgb >> 16) & 0xFF))
    eg = abs(g - ((rgb >> 8) & 0xFF))
    eb = abs(b - (rgb & 0xFF))
    return max(er, eg, eb)


def check_all(screen):
    """Tra ve dict {key: True/False} cho moi entry â€” de do tim mau lech."""
    return {k: check_pixel(screen, k) for k in PIXEL_CHECKS}
