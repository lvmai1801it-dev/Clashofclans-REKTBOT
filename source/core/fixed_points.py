# Game screen coordinates, OCR regions and input points.
# Unlabelled values use the 860x732 landscape emulator (DPI 160). Legacy values
# are kept at their original resolution for the modules that still use them.
# Conventions:
#   (x, y)                       -> tap point
#   (x1, y1, x2, y2)             -> region (crop(screen, box) => screen[y1:y2, x1:x2])
#   (x1, y1, x2, y2, duration)   -> swipe (passed as adb.swipe(*SWIPE))

# ---------------------------------------------------------------- native resolution contract
# 860x732 (DPI 160) is the ONLY screen the core runtime is calibrated for: every template in
# templates_860x732, every region below (unless marked legacy) and the ONNX deploy zone were
# measured there. Nothing rescales coordinates, so a frame of another size must be refused with
# a clear message instead of being used (see adb.check_screen_size / main's startup check).
GAME_WIDTH = 860
GAME_HEIGHT = 732
GAME_DPI = 160
GAME_SIZE = (GAME_WIDTH, GAME_HEIGHT)


def is_native(size):
    """True when `size` is (w, h) or (h, w) of the native 860x732 screen."""
    return size is not None and tuple(size) in (GAME_SIZE, (GAME_HEIGHT, GAME_WIDTH))


def crop(screen, box):
    x1, y1, x2, y2 = box
    return screen[y1:y2, x1:x2]


HOME_GOLD_REGION = (645, 15, 851, 45)
HOME_ELIXIR_REGION = (645, 52, 851, 82)
# Dark elixir sits one row below elixir (read: 167 655 on a live screen).
HOME_DARK_REGION = (645, 89, 851, 119)
BATTLE_MENU_HEADER_REGION = (0, 0, 185, 72)
INACTIVITY_DIALOG_REGION = (155, 270, 705, 460)
LOADING_LABEL_REGION = (355, 629, 507, 672)
HOME_ATTACK_BUTTON = (64, 669)
HOME_FIND_BATTLE_BUTTON = (65, 670)
HOME_FIND_A_MATCH_BUTTON = (144, 494)
BATTLE_ATTACK_CONFIRM = (717, 536)
BATTLE_NEXT_BUTTON = (776, 577)
BATTLE_END_BUTTON = (65, 595)
TROOP_BAR_Y = 630
TROOP_SLOT_CENTRES = (56, 132, 212, 286, 366, 436, 508, 580, 650, 726, 797)
LOOT_BAR_GOLD_REGION = (650, 22, 825, 28)
LOOT_BAR_ELIXIR_REGION = (650, 70, 825, 76)
LOOT_BAR_DARK_REGION = (705, 95, 828, 102)
ENEMY_GOLD_REGION = (47, 67, 128, 86)
ENEMY_ELIXIR_REGION = (47, 97, 128, 116)
ENEMY_DARK_REGION = (47, 127, 128, 147)
ENEMY_LOOT_ANCHOR_SEARCH_REGION = (0, 30, 220, 160)
DAMAGE_REGION = (780, 587, 846, 607)
END_BATTLE_REGION = (1, 570, 140, 628)
END_BATTLE_CONFIRM_REGION = (240, 250, 630, 645)
HOME_ATTACK_BUTTON_REGION = (10, 595, 120, 730)
HOME_CONFIRM_ATTACK_BUTTON = (717, 536)
HOME_BUILD_BUTTON = (797, 674)
HOME_MENU_BUILDERS_TAB = (545, 685)
HOME_MENU_CLOSE = (837, 25)
HOME_MENU_OPEN_CHECK_REGION = (820, 8, 855, 42)
HOME_BUILDER_COUNT_REGION = (748, 590, 800, 622)
SAFE_CLOSE_POINT = (250, 120)
HOME_ARMY_TAB_CLOSE = (790, 187)
LEAGUE_OVERVIEW_CLOSE = (792, 192)
HOME_BUTTONS_LEFT_REGION = (0, 650, 200, 732)
ERROR_POPUP_CHECK_REGION = (150, 180, 710, 600)
TROOP_BAR_REGION = (0, 632, 860, 732)
TROOP_COUNT_X_OFFSET = 17
TROOP_COUNT_Y_OFFSET = 22
TROOP_COUNT_BOX_WIDTH = 30
TROOP_COUNT_BOX_HEIGHT = 18
TROOP_COUNT_X_OFFSET_SMALL = 17
TROOP_COUNT_Y_OFFSET_SMALL = 22
TROOP_COUNT_BOX_WIDTH_SMALL = 30
TROOP_COUNT_BOX_HEIGHT_SMALL = 18
BATTLE_FASTFORWARD_REGION = (0, 0, 860, 732)
CHEST_CONTINUE_SEARCH_REGION = (0, 0, 860, 732)
COLLECTOR_SEARCH_REGION = (60, 80, 800, 630)
UPGRADE_LIST_REGION = (510, 50, 850, 680)
HOME_UPGRADE_LIST_TOP_REGION = (520, 60, 840, 140)
HOME_UPGRADE_LIST_BOTTOM_REGION = (520, 590, 840, 660)
HOME_UPGRADE_LIST_UP_START_REGION = (520, 60, 840, 140)
WALL_LEVEL_CHECK_REGION = (150, 545, 710, 640)
WALL_BUTTON_REGION = (150, 555, 710, 640)
WALL_UPGRADE_GOLD_BUTTON = (475, 597)
WALL_UPGRADE_ELIXIR_BUTTON = (566, 597)
WALL_UPGRADE_MORE_BUTTON = (382, 597)
WALL_COST_GOLD_REGION = (435, 555, 515, 580)
WALL_COST_ELIXIR_REGION = (525, 555, 605, 580)
TH_ZONE_POLY = [(40, 30), (820, 30), (820, 700), (40, 700)]
BATTLE_RETURN_HOME_BUTTON = (412, 589)
BATTLE_GOLD_TOP_REGION = (350, 330, 465, 352)
BATTLE_ELIXIR_TOP_REGION = (350, 370, 465, 394)
BATTLE_DARK_TOP_REGION = (340, 410, 465, 436)
BATTLE_GOLD_BOTTOM_REGION = (600, 330, 700, 352)
BATTLE_ELIXIR_BOTTOM_REGION = (600, 370, 700, 394)
BATTLE_DARK_BOTTOM_REGION = (600, 410, 700, 436)
BATTLE_STAR_POINTS = [(334, 134), (424, 116), (526, 134)]
HOME_STAR_BONUS_OKAY = (535, 472)
HOME_UPGRADES_BUTTON = (753, 57)
HOME_ATTACK_TIMEOUT_REGION = (42, 480, 265, 610)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
HOME_SEND_TROOP_REQUEST = (529, 508)
HOME_OPEN_SETTINGS = (85, 100)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
HOME_SETTINGS_TAB = (680, 61)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
HOME_OPEN_PROFILES = (567, 140)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
HOME_CLOSE_SETTINGS = (751, 57)
HOME_CLOSE_PROFILES = (54, 60)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
HOME_ACTIVATE_SUPER_REGION = (371, 189, 840, 304)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
HOME_ACTIVATE_SUPER_DARK = (510, 544)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
UPGRADE_ZONE_REGION = (763, 516, 800, 556)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
BUILDER_SWIPE_DOWN = (484, 244, 430, 244, 250)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
BUILDER_SWIPE_LEFT = (322, 244, 322, 366, 150)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
BATTLE_END_CONFIRM_BUTTON = (528, 474)
PICK_BATTLE_REWARD_ENABLED = True
# shortcut: scaled from the old 1600 value, re-measure when used on 860
PICK_BATTLE_REWARD_REGION = (270, 98, 592, 221)
PICK_BATTLE_REWARD_THRESHOLD = 0.85
# shortcut: scaled from the old 1600 value, re-measure when used on 860
PICK_BATTLE_REWARD_TAP = (603, 348)
PICK_END_BATTLE_REWARD_TAP = (466, 464)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
WALL_CHAIN_CONFIRM_BUTTON = (522, 475)
WALL_ADD_BUTTON = (800, 698)
WALL_REMOVE_BUTTON = (444, 698)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
EVENT_CHEST_CONTINUE_BUTTON = (437, 663)
CHEST_CONTINUE_MATCH_THRESHOLD = 0.85
# shortcut: scaled from the old 1600 value, re-measure when used on 860
HOME_BUTTONS_RIGHT_REGION = (685, 378, 856, 725)
HOME_MENU_OPEN_MIN_RED_FRACTION = 0.15
HOME_LIST_SCROLL_UP_SHORTEN_PX = 30
ENEMY_LOOT_ANCHOR_TOP_LEFT = (82, 85)
ENEMY_LOOT_ANCHOR_THRESHOLD = 0.8
# shortcut: scaled from the old 1600 value, re-measure when used on 860
BUILDER_SWIPE_UP = (430, 244, 430, 325, 300)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
CLAN_GAMES_CLOSE = (764, 48)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
CLAN_GAMES_REGION = (270, 115, 776, 556)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
CLAN_GAMES_FINISHED_REGION = (87, 622, 252, 689)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
CLAN_GAMES_SWIPE = (524, 519, 524, 233, 300)
CLAN_GAMES_ACTIVE_REGION = (587, 157, 781, 390)
CLAN_GAMES_COLOR_TEST = (620, 327)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
CC_TRASH = (658, 547)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
CC_REQUEST = (805, 590)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
CC_EDIT = (597, 138)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
CC_CONFIRM = (631, 630)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
CC_SWIPE = (648, 402, 355, 407, 700)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
CC_SWIPE_BACK = (355, 407, 648, 402, 700)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
CC_REQUEST_REGION = (149, 259, 715, 551)
EDIT_ARMY_TROOP = (757, 301)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
EDIT_ARMY_TROOP_SWIPE = (634, 569, 284, 569, 200)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
EDIT_ARMY_TROOP_SWIPE_BACK = (284, 569, 634, 569, 200)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
EDIT_ARMY_TROOP_STEP_SWIPE = (591, 569, 322, 569, 600)
EDIT_ARMY_SEARCH_MAX_SWIPES = 3
EDIT_ARMY_TROOP_REMOVE1 = (797, 265)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
EDIT_ARMY_TROOP_REMOVE2 = (497, 214)
EDIT_ARMY_SPELL = (764, 526)
EDIT_ARMY_SPELL_REMOVE1 = (797, 379)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
EDIT_ARMY_SPELL_REMOVE2 = (497, 309)
EDIT_ARMY_DONE = (322, 91)
# shortcut: scaled from the old 1600 value, re-measure when used on 860
EDIT_ARMY_REGION = (13, 422, 850, 720)
NEW_UI_MATCH_THRESHOLD = 0.85
TROOP_COUNT_MODEL_SMALL = 'coc-t-s'
TROOP_COUNT_MODEL_BIG = 'coc-t-b'

NEW_UI_MATCH_THRESHOLD = 0.85
# Scripted tap/swipe sequence for the new-UI intro (coordinates scaled to 860x732).
NEW_UI_INTRO_STEPS = [
    (3144, 'tap', 804, 651),
    (2189, 'tap', 655, 34),
    (1518, 'tap', 653, 25),
    (1410, 'tap', 777, 699),
    (950, 'tap', 821, 693),
    (1240, 'tap', 590, 564),
    (1043, 'tap', 821, 65),
    (1244, 'tap', 717, 679),
    (1238, 'tap', 670, 115),
    (745, 'tap', 650, 681),
    (1938, 'tap', 814, 464),
    (2307, 'tap', 52, 107),
    (3141, 'tap', 590, 427),
    (1199, 'tap', 753, 61),
    (1882, 'tap', 52, 374),
    (3147, 'tap', 600, 534),
    (1555, 'tap', 359, 327),
    (1134, 'tap', 62, 657),
    (1134, 'tap', 97, 165),
    (654, 'tap', 96, 165),
    (1088, 'tap', 94, 163),
    (1043, 'tap', 794, 34),
    (729, 'tap', 116, 686),
    (948, 'tap', 834, 72),
    (1340, 'tap', 820, 463),
    (1285, 'swipe', 672, 599, 420, 1, 1580),
    (2090, 'tap', 174, 500),
    (1706, 'tap', 479, 573),
    (2311, 'tap', 381, 473),
    (2905, 'tap', 460, 388),
    (1353, 'tap', 461, 373),
]

__all__ = [name for name in globals() if name.isupper()]


# Reward and window controls
RETURN_HOME_REGION = (300, 535, 530, 640)   # Return Home button on the 860 result screen
WINDOW_CLOSE_REGION = (700, 80, 860, 260)
WELCOME_BACK_TITLE_REGION = (180, 120, 700, 220)
WELCOME_BACK_OKAY_REGION = (340, 480, 540, 600)
REWARD_HIT_AREA = (350, 270, 490, 415)      # the reward chest, on the wooden table
STREAK_REWARD_CHEST_REGION = (290, 210, 560, 450)
REWARD_TEXT_REGION = (300, 520, 800, 700)
BATTLE_BAKE_CONTINUE_REGION = (300, 490, 550, 635)
ARMY_LIST_SCROLL_DOWN = (815, 550, 813, 0, 150)
ARMY_LIST_SCROLL_UP = (813, 295, 815, 576, 600)
LEGACY_TREASURE_ANIMATION_TAP_X = (600, 1000)
LEGACY_TREASURE_ANIMATION_TAP_Y = (350, 650)

# End of battle
BATTLE_FINISH_STAR_REGION = (700, 535, 860, 575)
BATTLE_FINISH_END_BUTTON_REGION = (10, 570, 130, 625)
BATTLE_FINISH_END_BUTTON = (70, 596)
BATTLE_FINISH_CONFIRM_REGION = (400, 390, 660, 500)

# Builder Base
BB_BOAT_REGION = (700, 90, 860, 200)          # boat back home, top-right water
BB_BATTLE_REGION = (0, 569, 118, 732)         # bottom-left Battle button
BB_BATTLE_BUTTON = (64, 677)                  # its centre
BB_FIND_NOW_REGION = (500, 390, 800, 500)     # green "Find Now!" in the Start Attack dialog
BB_TIMER_REGION = (330, 5, 540, 60)           # "Battle starts in: Ns"
BB_END_REGION = (330, 550, 530, 630)          # green "Return Home" (centre y=592)
BB_BONUS_REGION = (250, 80, 610, 200)         # "Star Bonus!" title
BB_OKAY_REGION = (330, 420, 530, 520)         # its Okay button
BB_MACHINE_CARD = (53, 690)                      # Battle Machine card
BB_CARD_XS = [138, 214, 290, 365, 441, 517, 593, 669, 745, 821]
BB_CARD_Y = 690
HOME_MAP_CENTRE = (430, 366)                    # centre of the 860x732 map (no Builder Hall template)
# Deploy outside the top-left edge in stage one and the right edge in stage two.
BB_STAGE_LINES = {
    1: ((150, 300), (420, 180)),
    2: ((520, 420), (700, 250)),
}
# Pan toward the shore when the boat is outside the visible map.
BB_HOME_BOAT_PANS = ((215, 366, 430, 122), (215, 366, 430, 122))
BB_BOAT_PANS = ((537, 284, 403, 488), (322, 488, 591, 203))
BB_CORNER_PANS = ((752, 122, 268, 610),) * 3
BB_SAFE_TAP = (830, 470)                 # empty ground: deselect a building
BB_HOME_UI_ZONES = ((0, 0, 215, 260), (661, 0, 860, 268), (0, 309, 86, 537), (0, 569, 183, 732),
                 (183, 634, 441, 732), (683, 309, 860, 732))
BB_BONUS_OKAY_FALLBACK = (800, 700)

# Clan Capital (legacy 1600x900)
CAPITAL_AIRSHIP_PANS = ((400, 600, 1100, 300),)
CAPITAL_TITLE_REGION = (640, 25, 960, 100)
CAPITAL_RAID_MAP_BUTTON = (1495, 815)
CAPITAL_RETURN_HOME_BUTTON = (105, 800)
CAPITAL_MAP_BUTTON = (105, 800)
CAPITAL_ATTACK_REGION = (840, 740, 1050, 860)
# Raid districts in order of attack preference.
CAPITAL_DISTRICTS = [(905, 840), (580, 830), (1130, 790), (770, 650), (975, 565), (410, 870), (760, 380)]
CAPITAL_CARD_XS = [178 + round(126.4 * i) for i in range(11)]      # 20 Nov: the first card is at x=186
CAPITAL_CARD_Y = 815
CAPITAL_DEPLOY_STEP = (200, 90)
CAPITAL_CONFIRM_TITLE_REGION = (500, 80, 1100, 180)
CAPITAL_CONFIRM_ATTACK_REGION = (1150, 440, 1500, 580)
CAPITAL_NEXT_RAID_REGION = (600, 740, 1000, 860)
CAPITAL_ATTACK_CONFIRM_FALLBACK = (1321, 514)
CAPITAL_END_MAP_REGION = (300, 330, 1300, 900)
CAPITAL_DISTRICT_ATTACK_POINT = (944, 797)
CAPITAL_DISTRICT_ATTACK_COLOR_REGION = (870, 765, 1018, 830)
CAPITAL_RAID_BADGE_COLOR_REGION = (35, 645, 195, 695)
CAPITAL_DISTRICT_PANEL_CLOSE = (1590, 400)
CAPITAL_DEPLOY_X_RANGE = (430, 1231)
CAPITAL_DEPLOY_Y_RANGE = (240, 601)
CAPITAL_DEPLOY_CENTRE = (830, 420)

# Collection and home obstacles (legacy 1600x900)
LEGACY_HOME_HUD_REGIONS = ((0, 0, 360, 320), (1230, 0, 1600, 330), (0, 380, 160, 660), (0, 700, 340, 900),
       (340, 780, 820, 900), (1270, 380, 1600, 900))
COLLECT_CART_LABEL_TO_CART_DY = 40
COLLECT_CART_WINDOW_REGION = (500, 500, 1100, 800)
LEGACY_HOME_SAFE_CLOSE_POINT = (1544, 578)        # fixed_points.SAFE_CLOSE_POINT: empty ground, deselects buildings
COLLECT_BB_CART_SEARCH = (300, 60, 1300, 500)      # the cart sits above the base, under the resource bars
COLLECT_BB_CART_BUTTON_REGION = (300, 600, 1300, 800)
LEGACY_COLLECT_WINDOW_CLOSE_REGION = (1100, 0, 1600, 200)
OBSTACLE_REMOVE_REGION = (300, 600, 1300, 800)

# Donations (legacy 1600x900)
DONATE_CHAT_BUTTON = (85, 450)
DONATE_CHAT_PANEL = (0, 90, 610, 800)
DONATE_CHAT_CLOSE = (655, 410)
DONATE_CHAT_SCROLL_DOWN = (300, 650, 300, 250)
DONATE_WINDOW_REGION = (600, 60, 1600, 860)
DONATE_CARD_AREA = (620, 170, 1480, 740)        # the troop and spell rows of the donation window
DONATE_DONATED_STRIP = (640, 770, 1460, 860)    # "Donated Troops and Spells": changes when a tap gave something
DONATE_CARD_PITCH = (114, 143)                  # card spacing, to split cards that touch
DONATE_REQUEST_LABEL_ABOVE = (230, 110)         # the "Requested:" label sits this far above the Donate button
DONATE_WINDOW_BODY = (620, 170, 1480, 870)      # the donation window below its title
DONATE_DIMMED_CHAT_REGION = (330, 200, 600, 800)
DONATE_CARD_GRID_BOUNDS = (630, 180, 1470, 860)

# Farming and opponent search
SEARCH_UNABLE_REGION = (230, 290, 630, 400)
DIALOG_OKAY_REGION = (400, 380, 680, 520)
DIALOG_OKAY_POINT = (534, 445)
SEARCH_CLOUD_REGION = (0, 560, 200, 732)        # "Return Home" on the "Searching..." screen
BATTLE_CARD_REVEAL_POINT = (832, 584)
BATTLE_CARD_CONTINUE_POINT = (832, 784)

# Helper Hut (legacy 1600x900)
HELPER_HUT_WINDOW_CLOSE_REGION = (1300, 20, 1480, 130)
HELPER_HUT_BAR_REGION = (300, 600, 1300, 800)
HELPER_HUT_ASSIGN_REGION = (900, 150, 1500, 800)
HELPER_HUT_CONFIRM_REGION = (500, 500, 1100, 800)
HELPER_HUT_LIST_SCROLL = (1100, 700, 1100, 300)
HELPER_HUT_TITLE_REGION = (600, 560, 1000, 640)

# Startup and transitions
RETURN_BONUS_REGION = (1200, 620, 1360, 740)
RETURN_BONUS_OPEN_POINT = (224, 333)
RETURN_BONUS_CLAIM_POINT = (1304, 701)
RETURN_BONUS_CLOSE_POINT = (1346, 129)
PIGGY_BANK_CONTINUE_POINT = (800, 813)

# OCR screen regions and offsets
OCR_GAME_WIDTH = GAME_WIDTH
OCR_GAME_HEIGHT = GAME_HEIGHT
OCR_DEFAULT_HEIGHT = 780
OCR_BOTTOM_OFFSET_Y = OCR_DEFAULT_HEIGHT - 720          # = 60
OCR_MID_OFFSET_Y = (OCR_DEFAULT_HEIGHT - 720) // 2      # = 30


def _ocr_box(x, y, w, h):
    """AutoIt (x, y, width, height) -> (x1, y1, x2, y2)."""
    return (x, y, x + w, y + h)


# Home and Builder Base HUD.
OCR_HOME_GOLD = _ocr_box(690, 22, 125, 16)          # VillageReport.au3:39
OCR_HOME_ELIXIR = _ocr_box(690, 59, 125, 16)        # VillageReport.au3:40
OCR_HOME_DARK = _ocr_box(690, 96, 125, 16)          # VillageReport.au3:41
OCR_HOME_GEMS = _ocr_box(730, 133, 125, 16)         # VillageReport.au3:42
OCR_HOME_GEMS_NO_DE = _ocr_box(730, 85, 125, 16)    # VillageReport.au3:47 (khi khong co DE)
OCR_HOME_TROPHIES = _ocr_box(69, 86, 50, 16)        # getTrophyMainScreen -> coc-ms 50x16
OCR_BB_GOLD = _ocr_box(690, 22, 125, 16)          # BuilderBaseReport.au3:38
OCR_BB_ELIXIR = _ocr_box(690, 59, 125, 16)        # BuilderBaseReport.au3:39
OCR_BB_GEMS = _ocr_box(730, 133, 125, 16)         # giống làng chính
OCR_BB_TROPHY_ANCHOR = (72, 133)              # ScreenCoordinates.au3:57
OCR_BB_TROPHY_OFFSETS = (0, -2, 2, -4, 4)     # getOcr.au3:95
OCR_BB_TROPHY_CROP = (50, 18)                 # getOcr.au3:98
OCR_BB_TROPHY_X_SHIFT = 2                     # getOcr.au3:98: $x_start + 2

# Opponent search and in-battle counters.
OCR_ENEMY_GOLD = _ocr_box(48, 69, 90, 20)       # getGoldVillageSearch(48, 69)
OCR_ENEMY_ELIXIR = _ocr_box(48, 98, 90, 20)     # getElixirVillageSearch(48, 69+29)
OCR_ENEMY_DARK = _ocr_box(48, 128, 75, 20)      # getDarkElixirVillageSearch(48, 128)
OCR_ENEMY_TROPHY = _ocr_box(48, 69 + 99, 75, 15)  # getTrophyVillageSearch
OCR_EBO_GOLD = _ocr_box(45, 68, 90, 20)
OCR_EBO_ELIXIR = _ocr_box(45, 98, 90, 20)
OCR_EBO_DARK = _ocr_box(45, 128, 75, 20)
OCR_OVERALL_DAMAGE = _ocr_box(780, 527 + OCR_BOTTOM_OFFSET_Y, 66, 20)
OCR_REPORT_GOLD = _ocr_box(325, 350, 160, 22)     # CHUA-DUNG: chua xac minh tren 860
OCR_REPORT_ELIXIR = _ocr_box(325, 380, 160, 22)   # CHUA-DUNG
OCR_REPORT_DARK = _ocr_box(325, 410, 120, 22)     # CHUA-DUNG
OCR_REPORT_BONUS = _ocr_box(325, 440, 98, 20)     # coc-bonus, CHUA-DUNG
OCR_ARMY_CAMP_CURRENT = _ocr_box(374, 204, 55, 12)    # coc-camps, CHUA-DUNG
OCR_ARMY_CAMP_TOTAL = _ocr_box(430, 204, 35, 12)      # coc-camps, CHUA-DUNG
OCR_ARMY_CAMP_LEFTOVER = _ocr_box(374, 221, 40, 16)   # coc-camps, CHUA-DUNG

# Builder counters, army slots and upgrade windows.
OCR_BUILDERS = _ocr_box(750, 540 + OCR_BOTTOM_OFFSET_Y, 45, 24)            # $aBuildersDigits, wide crop
OCR_BUILDERS_BB = _ocr_box(750, 540 + OCR_BOTTOM_OFFSET_Y, 45, 18)         # $aBuildersDigitsBuilderBase
OCR_LAB_BUILDER = _ocr_box(800, 540 + OCR_BOTTOM_OFFSET_Y, 45, 18)         # $aLabBuilderDigits, cropH=18
OCR_BUILDERS_OFFSETS_MAIN = (0, -3, 3, -6, 6)     # getBuilderCount.au3:35
OCR_BUILDERS_OFFSETS_BB = (0, -1, 1)              # getBuilderCount.au3:45
OCR_BUILDERS_OFFSETS_LAB = (0, -1, 1)             # getBuilderCount.au3:90
OCR_GOB_BUILDER_REGION = _ocr_box(735, 510 + OCR_BOTTOM_OFFSET_Y, 65, 30)
OCR_CC_TROOP_AREA = _ocr_box(70, 450 + OCR_MID_OFFSET_Y, 360, 80)   # getArmyCCTroops.au3:35 (70,450 -> 430,530)
OCR_CC_TROOP_QUANTITY_Y = 454 + OCR_MID_OFFSET_Y                # getArmyCCTroops.au3:56
OCR_TROOP_QUANTITY_CROP = (31, 12)          # getOcr.au3:712
OCR_SPELL_QUANTITY_CROP = (22, 10)          # getOcr.au3:717
OCR_CAMPS_CAP_CROP = (55, 12)               # getOcr.au3:317
OCR_SPELLS_CAP_CROP = (35, 12)              # getOcr.au3:360
OCR_SIEGE_CAP_CROP = (40, 16)               # getOcr.au3:365
OCR_CC_SPELL_CAP_CROP = (25, 12)            # getOcr.au3:370
OCR_CC_SIEGE_CAP_CROP = (28, 16)            # getOcr.au3:375
OCR_SPELL_LEVEL_CROP = (20, 14)             # getOcr.au3:253
OCR_PET_LEVEL_CROP = (20, 16)               # getOcr.au3:262
OCR_TROOP_COUNT_SMALL_CROP = (57, 16)
OCR_TROOP_COUNT_BIG_CROP = (55, 17)
OCR_ATTACKBAR_COUNT_Y = (642, 655)          # dải y của "xN"
OCR_ATTACKBAR_COUNT_DX = (-26, 3)           # lệch so với mép phải tile: (x1-26, x1+3)
OCR_ATTACKBAR_LEVEL_Y = (705, 715)          # dải y của level
OCR_ATTACKBAR_LEVEL_DX = (1, 17)            # lệch so với mép trái tile
OCR_REMAIN_LAB = _ocr_box(565, 320 + OCR_MID_OFFSET_Y, 260, 28)   # coc-RemainLaboratory, CHUA-DUNG
OCR_REMAIN_HERO = _ocr_box(716, 300 + OCR_MID_OFFSET_Y, 55, 13)   # coc-remainhero, CHUA-DUNG
OCR_UPGRADE_TIME = _ocr_box(0, 0, 105, 18)                    # toa do do caller truyen, CHUA-DUNG
OCR_CLAN_GAMES_POINTS = _ocr_box(0, 0, 130, 26)      # coc-clangames, CHUA-DUNG
OCR_RELOAD_MESSAGE = _ocr_box(0, 0, 116, 19)         # coc-reloadmsg, CHUA-DUNG
OCR_MAINTENANCE_MESSAGE = _ocr_box(0, 0, 200, 18)    # coc-maintenance, CHUA-DUNG
OCR_CLOUD_SEARCH = _ocr_box(0, 0, 51, 27)            # coc-cloudsearch, CHUA-DUNG
OCR_CLOUD_FAIL = _ocr_box(0, 0, 72, 24)              # coc-cloudfail, CHUA-DUNG
OCR_BUILDING_NAME = _ocr_box(0, 0, 420, 27)          # coc-build, toa do caller truyen
OCR_BUILDING_NAME_ALT = _ocr_box(0, -27, 420, 27)    # coc-build2 (thu lai lech len 27px)

# Pixel checks (x, y, RGB, tolerance)
PIXEL_BOTTOM_OFFSET_Y = 60   # MyBot: $g_iDEFAULT_HEIGHT(780) - 720
PIXEL_MID_OFFSET_Y = 30      # MyBot: (780 - 720) / 2
PIXEL_CHECKS = {
    'is_main': (840, 53, 0xFF41FF, 20),  # Main Village, Elixir icon
    'is_on_builder_base': (844, 65, 0x992EFC, 15),  # Builder Base, Elixir bar
    'find_match_button': (470, 20 + PIXEL_BOTTOM_OFFSET_Y, 0xD8A420, 10),  # Find Multiplayer Match Button, Attack Screen 860x780 without shield
    'is_attack_shield': (250, 415 + PIXEL_MID_OFFSET_Y, 0xE8E8E0, 10),  # Attack window, white shield verification window
    'no_shield': (524, 18, 0x494C4D, 15),  # Main Screen, charcoal pixel center of shield when no shield is present / BS5.10 March 2023
    'have_shield': (523, 19, 0xEBF7FB, 15),  # Main Screen, Silver pixel top center of shield
    'have_per_guard': (523, 19, 0x7E4CDB, 15),  # Main Screen, Purple Pixel Top of Shield
    'shield_info_button': (515, 10, 0x7ABDE3, 15),  # Main Screen, Blue pixel upper part of 'i'
    'is_shield_info': (675, 155, 0xFF8D95, 20),  # Main Screen, Shield Info window, red pixel right of X
    'surrender_button': (70, 545 + PIXEL_BOTTOM_OFFSET_Y, 0xCE0D0E, 40),  # Surrender Button, Attack Screen (End Battle August 2023)
    'confirm_surrender': (535, 435 + PIXEL_MID_OFFSET_Y, 0x6DBC1F, 30),  # Confirm Surrender Button, Attack Screen, green color on button?
    'cancel_fight': (822, 48, 0xD80408, 20),  # Cancel Fight Scene
    'cancel_fight2': (830, 59, 0xD80408, 20),  # Cancel Fight Scene 2nd pixel
    'end_fight_scene_btn': (430, 535 + PIXEL_MID_OFFSET_Y, 0xCAF16B, 20),  # August 2026 victory or defeat scene button top
    'end_fight_scene_avl': (430, 180 + PIXEL_MID_OFFSET_Y, 0xFEF18F, 20),  # August 2026 normal victory ribbon = gold
    'return_home_button': (430, 545 + PIXEL_MID_OFFSET_Y, 0xDFF883, 15),  # August 2026 Return Home Button
    'return_home_chest': (430, 565 + PIXEL_MID_OFFSET_Y, 0x84CD2C, 10),  # Claim Reward Button, End Battle Screen
    'chat_tab': (392, 290 + PIXEL_MID_OFFSET_Y, 0xF3AB28, 20),  # Chat Window Open, Main Screen
    'chat_tab2': (391, 310 + PIXEL_MID_OFFSET_Y, 0xFFFFFF, 20),  # Chat Window Open, Main Screen
    'chat_tab3': (392, 335 + PIXEL_MID_OFFSET_Y, 0xEA8A3B, 20),  # Chat Window Open, Main Screen
    'is_camp_full': (82, 177 + PIXEL_MID_OFFSET_Y, 0xFFFFFF, 10),  # Training Window, Overview screen White pixel in check mark with camp IS full
    'no_clouds_attack': (25, 546 + PIXEL_BOTTOM_OFFSET_Y, 0xCF0D0E, 20),  # Attack Screen: No More Clouds
    'won_one_star': (714, 538 + PIXEL_BOTTOM_OFFSET_Y, 0xCED8E4, 20),  # Center of 1st Star for winning attack on enemy
    'won_two_star': (739, 538 + PIXEL_BOTTOM_OFFSET_Y, 0xC3CEDF, 20),  # Center of 2nd Star for winning attack on enemy
    'won_three_star': (763, 538 + PIXEL_BOTTOM_OFFSET_Y, 0xC0C8C0, 20),  # Center of 3rd Star for winning attack on enemy
    'is_atk_dark_elixir_full': (698, 103, 0x270D33, 10),  # Attack Screen DE Resource bar is full
    'is_dark_elixir_full': (707, 102 + PIXEL_MID_OFFSET_Y, 0x270D33, 10),
    'is_gold_full': (657, 2 + PIXEL_MID_OFFSET_Y, 0xE7C00D, 10),
    'is_elixir_full': (657, 52 + PIXEL_MID_OFFSET_Y, 0xC027C0, 10),
    'main_storage_dark_full_light': (700, 97, 0x76657E, 20),  # Main Screen DE bar, upper light tone
    'main_storage_dark_full': (700, 103, 0x2A1036, 20),  # Main Screen DE full-limit point, lower dark tone
    'main_storage_gold_full_light': (651, 23, 0xF2D965, 15),  # Main Screen Gold bar, upper light tone
    'main_storage_gold_full': (651, 29, 0xE7C00D, 10),  # Main Screen Gold full-limit point, lower dark tone
    'main_storage_elixir_full_light': (651, 60, 0xD976D9, 15),  # Main Screen Elixir bar, upper light tone
    'main_storage_elixir_full': (651, 66, 0xC027C0, 15),  # Main Screen Elixir full-limit point, lower dark tone
    'perk_btn': (95, 243 + PIXEL_MID_OFFSET_Y, 0x7CD8E8, 10),  # Clan Info Page, Perk Button (blue); 800x780
    'is_gem_window1': (608, 240 + PIXEL_MID_OFFSET_Y, 0xEB1617, 20),  # Main Screen, pixel left of Red X to close gem window
    'is_gem_window2': (610, 246 + PIXEL_MID_OFFSET_Y, 0xCD161A, 20),  # Main Screen, pixel below Red X to close gem window
    'is_gem_window3': (625, 246 + PIXEL_MID_OFFSET_Y, 0xCE1519, 20),  # Main Screen, pixel below Red X to close gem window
    'is_gem_window4': (640, 246 + PIXEL_MID_OFFSET_Y, 0xCD151C, 20),  # Main Screen, pixel below Red X to close gem window
    'is_train_pg_chk1': (785, 146 + PIXEL_MID_OFFSET_Y, 0xFF8D95, 15),  # Main Screen, Train page open - left upper corner of x button. Updated 17.126.6
    'is_train_pg_chk2': (785, 146 + PIXEL_MID_OFFSET_Y, 0x80474B, 15),  # Main Screen, Train page open with Train bars - left upper corner of x button. Updated 17.126.6
    'rtn_home_cloud1': (56, 592 + PIXEL_BOTTOM_OFFSET_Y, 0x0A223F, 15),  # Cloud Screen, during search, blue pixel in left eye
    'rtn_home_cloud2': (72, 592 + PIXEL_BOTTOM_OFFSET_Y, 0x103F7E, 15),  # Cloud Screen, during search, blue pixel in right eye
    'shop_window_open': (804, 54, 0xC00508, 15),  # Red pixel in lower right corner of RED X to close shop window
    'treasury_window': (695, 138 + PIXEL_MID_OFFSET_Y, 0xFF8D95, 20),  # Redish pixel above X to close treasury window
    'attack_for_treasury': (88, 619 + PIXEL_MID_OFFSET_Y, 0xF0EBE8, 5),  # Red pixel below X to close treasury window
    'atk_has_dark_elixir': (33, 143, 0x2D2228, 10),  # Attack Page, Check for DE icon
    'village_has_dark_elixir': (828, 96, 0x4F3C57, 15),  # Main Page, Base has dark elixir storage
    'check_top_profile': (130, 350 + PIXEL_MID_OFFSET_Y, 0x6B7899, 5),
    'check_top_profile2': (160, 455 + PIXEL_MID_OFFSET_Y, 0x4E4D79, 5),
    'is_tab_open': (0, 145 + PIXEL_MID_OFFSET_Y, 0xECECE5, 25),  # Check if specific Tab is opened, X Coordinate is a dummy
    'won_one_star_atk_rprt': (325, 150 + PIXEL_MID_OFFSET_Y, 0xD9E0EA, 25),  # August 2026 normal report 1st star
    'won_two_star_atk_rprt': (398, 150 + PIXEL_MID_OFFSET_Y, 0xD3DCE9, 25),  # August 2026 normal report 2nd star
    'won_three_star_atk_rprt': (534, 150 + PIXEL_MID_OFFSET_Y, 0xD9E0EA, 25),  # August 2026 normal report 3rd star
    'next_btn': (720, 536 + PIXEL_BOTTOM_OFFSET_Y, 0xF57626, 15),  # August 2026 Next Button
    '12_or_more_slots': (850, 662 + PIXEL_BOTTOM_OFFSET_Y, 0x3A396E, 25),  # Attackbar Check if 12+ Slots exist
    'doub_row_attack_bar': (68, 486, 0xFC5D64, 20),
    'troop_is_deployed': (0, 0, 0x404040, 20),  # Attackbar Remain Check X and Y are Dummies
    'is_attack_page': (50, 548 + PIXEL_BOTTOM_OFFSET_Y, 0xD10D0E, 20),  # red button 'end battle' - left portion
    'is_attack_page2': (50, 548 + PIXEL_BOTTOM_OFFSET_Y, 0x5E0606, 20),  # red button 'end battle' hidden by empty siege - left portion
    'atk_rprt_decheck': (478, 396 + PIXEL_MID_OFFSET_Y, 0x312133, 20),  # August 2026 centered attack report
    'atk_rprt_trophy_check': (327, 189 + PIXEL_MID_OFFSET_Y, 0x514224, 30),  # August 23 update
    'atk_rprt_decheck2': (762, 403 + PIXEL_MID_OFFSET_Y, 0x5C4866, 20),  # August 2026 centered attack report
    'rtn_home_check1': (363, 545 + PIXEL_MID_OFFSET_Y, 0xBAE956, 20),
    'rtn_home_check2': (497, 545 + PIXEL_MID_OFFSET_Y, 0xBAE955, 20),
    'profile_report': (594, 456 + PIXEL_MID_OFFSET_Y, 0x4E4D79, 20),  # Dark Purple of Profile Page when no Attacks were made
    'login_with_supercell_id': (280, 640 + PIXEL_MID_OFFSET_Y, 0xDCF684, 20),  # Upper green button section 'Log in with Supercell ID' 0xB1E25A
    'login_with_supercell_id2': (266, 653 + PIXEL_MID_OFFSET_Y, 0xFFFFFF, 10),  # White Font 'Log in with Supercell ID'
    'button_setting': (824, 555 + PIXEL_MID_OFFSET_Y, 0xFFFFFF, 10),  # Setting button, Main Screen
    'is_setting_page': (785, 147, 0xF02227, 20),  # Profile window, Settings page open - red area of X button
    'list_account': (635, 230 + PIXEL_MID_OFFSET_Y, 0xFFFFFF, 20),  # Accounts list google, White
    'button_village_load': (515, 411 + PIXEL_MID_OFFSET_Y, 0x6EBD1F, 20),  # Load button, Green
    'text_box': (320, 160 + PIXEL_MID_OFFSET_Y, 0xFFFFFF, 10),  # Text box, White
    'button_village_okay': (500, 170 + PIXEL_MID_OFFSET_Y, 0x81CA2D, 20),  # Okay button, Green
    'button_connected_scid': (640, 160 + PIXEL_MID_OFFSET_Y, 0x2D89FD, 20),  # Setting screen, Supercell ID Connected button (Blue Part)
    'button_edit_army': (700, 495 + PIXEL_MID_OFFSET_Y, 0xD0F078, 25),
    'button_remove_troops_ok1': (723, 509 + PIXEL_MID_OFFSET_Y, 0xDAF582, 20),
    'button_remove_troops_ok2': (530, 435 + PIXEL_MID_OFFSET_Y, 0x6DBC1F, 20),
    'personal_challenge_open_button1': (149, 631 + PIXEL_BOTTOM_OFFSET_Y, 0xB7D0E4, 20),  # Personal Challenge Button
    'personal_challenge_open_button2': (149, 631 + PIXEL_BOTTOM_OFFSET_Y, 0xFDE575, 20),  # Personal Challenge Button with Gold Pass
    'personal_challenge_open_button3': (164, 606 + PIXEL_BOTTOM_OFFSET_Y, 0xFF1819, 20),  # Personal Challenge Button with red symbol
    'personal_challenge_close_button': (827, 100 + PIXEL_MID_OFFSET_Y, 0xEE1F23, 20),  # Personal Challenge Window Close Button - Jun23 Update
    'personal_challenge_rewards_avail': (450, 61 + PIXEL_MID_OFFSET_Y, 0xFD0B0C, 20),  # Personal Challenge - Red symbol showing available rewards - Jun23 Update
    'personal_challenge_rewards_tab': (385, 105 + PIXEL_MID_OFFSET_Y, 0x698293, 20),  # Personal Challenge - Rewards tab unchecked with Gold Pass - Jun23 Update
    'personal_challenge_perks_tab': (545, 105 + PIXEL_MID_OFFSET_Y, 0xEDB905, 20),  # Personal Challenge - Perks tab Checked - Dec23 Update
    'personal_challenge_left_edge': (30, 385 + PIXEL_MID_OFFSET_Y, 0x29231F, 20),  # Personal Challenge Window - Rewards tab - Black left edge
    'personal_challenge_cancel_btn': (288, 391 + PIXEL_MID_OFFSET_Y, 0xFFC877, 20),  # Personal Challenge Window - Cancel button at Storage Full msg
    'personal_challenge_ok_btn': (500, 391 + PIXEL_MID_OFFSET_Y, 0xDFF887, 20),  # Personal Challenge Window - Okay button at Storage Full msg
    'bbgold_end': (632, 406 + PIXEL_MID_OFFSET_Y, 0xFFE649, 20),  # Gold At the end Of BB attack

    # --- LANG PHU (Builder Base) ---
    # PrepareAttackBB.au3:17 — CheckBBGoldStorageFull, mau VANG o vach gioi han
    'bb_gold_full': (650, 29, 0xE7C00D, 10),
    # PrepareAttackBB.au3:27 — CheckBBElixirStorageFull, mau TIM o vach gioi han
    'bb_elixir_full': (650, 66, 0x8027FF, 10),
    # ScreenCoordinates.au3:24/57 — nhan dien dang o lang phu
    'is_on_builder_base': (844, 65, 0x992EFC, 15),
    'bb_trophies_anchor': (72, 133, 0x000000, 255),  # chi la moc, khong kiem mau
    # ScreenCoordinates.au3:58 — sao BB con lai tren nut Battle
    'bb_stars': (43, 530 + PIXEL_BOTTOM_OFFSET_Y, 0x000000, 255),  # moc toa do, CHUA co mau
}

# Ranked battles (legacy 1600x900)
RANKED_CARD_REGION = (500, 590, 920, 780)
RANKED_TITLE_REGION = (500, 520, 920, 620)
RANKED_SIGNUP_DIALOG_REGION = (380, 90, 1220, 180)
RANKED_SIGNUP_CONFIRM_REGION = (880, 640, 1300, 780)
RANKED_COUNTER_REGION = (660, 670, 800, 720)       # "N/14" under "Find a Match" on the ranked card
RANKED_ARMY_TITLE_REGION = (20, 140, 300, 195)      # "Ranked Battle" in the army overview
RANKED_ARMY_ATTACK_REGION = (1250, 750, 1580, 850)
RANKED_CONFIRM_TITLE_REGION = (580, 195, 1020, 270)
RANKED_CONFIRM_ATTACK_REGION = (820, 540, 1090, 650)

# Events menu (legacy 1600x900)
EVENTS_BUTTON = (395, 838)
EVENTS_TITLE_REGION = (650, 30, 950, 105)
EVENTS_CLOSE = (1318, 66)
EVENTS_WINDOW_CLOSE_REGION = (1300, 20, 1460, 120)

# Super Troops (legacy 1600x900)
SUPER_TROOP_BARREL_SEARCH = (100, 100, 700, 450)
SUPER_TROOP_WINDOW_BADGE_REGION = (650, 20, 950, 200)
SUPER_TROOP_COUNTER_REGION = (200, 55, 360, 115)
SUPER_TROOP_CLOSE_REGION = (1300, 30, 1450, 140)
SUPER_TROOP_CARD_COLUMNS = (345, 645, 945, 1245)
SUPER_TROOP_CARD_ROWS = (370, 745)                   # banner y of the two visible rows
SUPER_TROOP_CARD_TAP_DY = 160                        # banner -> card picture
SUPER_TROOP_SCROLL = (800, 800, 800, 420)
SUPER_TROOP_DIALOG_CLOSE_REGION = (1350, 20, 1470, 120)
SUPER_TROOP_ACTIVATE_REGION = (980, 700, 1260, 850)
SUPER_TROOP_POTION_REGION = (740, 740, 1000, 850)
SUPER_TROOP_BARREL_OPEN_FALLBACK = (225, 215)
SUPER_TROOP_WINDOW_CLOSE_FALLBACK = (1413, 68)
SUPER_TROOP_DIALOG_CLOSE_FALLBACK = (1370, 85)
SUPER_TROOP_POTION_FALLBACK = (865, 785)
SUPER_TROOP_ACTIVATE_FALLBACK = (1120, 785)
SUPER_TROOP_CONFIRM_FALLBACK = (790, 665)
SUPER_TROOP_CONFIRM_TITLE_REGION = (600, 100, 1000, 220)
SUPER_TROOP_CONFIRM_BUTTON_REGION = (560, 580, 1020, 760)
SUPER_TROOP_BARREL_TAP_DY = 55

# Build menu and upgrades
UPGRADE_TABS = {'builders': (545, 685), 'lab': (635, 685), 'equipment': (725, 685), 'pets': (815, 685),
        # Builder Base menu: two tabs only (Buildings & Heroes incl. walls, Star Laboratory)
        'bb_builders': (600, 677), 'bb_lab': (769, 677)}
UPGRADE_COUNTER_BOX = 22                     # half width of the "free/total" counter under each tab icon
UPGRADE_COUNTER_Y = (690, 712)
UPGRADE_BUILDERS_TAB_COUNTER = (UPGRADE_TABS['builders'][0] - UPGRADE_COUNTER_BOX, UPGRADE_COUNTER_Y[0],
                        UPGRADE_TABS['builders'][0] + UPGRADE_COUNTER_BOX, UPGRADE_COUNTER_Y[1])
UPGRADE_LIST_X = (510, 850)
UPGRADE_LIST_Y = (55, 660)
UPGRADE_HEADER_Y = (55, 95)                  # "Buildings & Heroes" title bar: green tint, never a row
UPGRADE_CARD_PROBE_X = 740                   # background strip between the card name and the numbers:
UPGRADE_MENU_OPEN_REGION = (820, 5, 860, 45)     # top-right close X of the Build menu
UPGRADE_COST_X = (765, 835)                  # the price digits of a row (right of the name, left of the icon)
UPGRADE_GEM_ICON_X = (836, 860)              # the currency icon of a row: a green gem means "costs gems"
UPGRADE_WINDOW_CLOSE_REGION = (760, 90, 850, 175)   # the window X: measured at (807,132) on 860x732
UPGRADE_CONFIRM_REGION = (500, 500, 760, 645)       # green Confirm button: measured at (627,572), 155x65
UPGRADE_SCROLL = (700, 600, 700, 200)        # inside the card column, away from text and the tab bar
UPGRADE_TEMPLATE_X = (560, 740)              # name text only: the timer column starts at x~742
UPGRADE_GREEN_BUTTON_REGION = (25, 105, 845, 615)    # inside the upgrade window panel
UPGRADE_CRAFTED_REGION = (25, 105, 845, 615)         # the whole upgrade window panel

# Visual recognition
HOME_MARKERS = (
    ('attack_button', (0, 585, 130, 732)),
    ('build_button', (720, 590, 860, 732)),
    ('shop_button_home', (740, 305, 860, 430)),
    ('magic_items', (630, 630, 735, 732)),
)
LEGACY_TOWN_HALL_FALLBACK = (791, 429)
LOOT_BAR_SEARCH_HEIGHT = 100
LEGACY_TOWN_HALL_SEARCH_REGION = (665, 127, 1268, 894)
BATTLE_STATUS_REGION = (0, 565, 135, 635)
LEGACY_BATTLE_STATUS_REGION = (6, 502, 217, 749)

# Wall upgrades
WALL_ACTION_REGION = (140, 550, 700, 700)
WALL_NAME_REGION = (165, 548, 560, 605)
WALL_CONFIRM_TITLE_REGION = (200, 100, 660, 175)
WALL_BATCH_TITLE_REGION = (200, 100, 660, 175)
WALL_BATCH_OKAY_REGION = (450, 380, 660, 500)
LEGACY_WALL_COLOR_SAMPLE_REGION = (200, 100, 1400, 700)

# Clan War (legacy 1600x900)
WAR_ICON_REGION = (0, 500, 220, 660)
WAR_HEADER_REGION = (600, 100, 1000, 200)
WAR_ATTACKS_LEFT_REGION = (550, 180, 1050, 280)
WAR_MAP_REGION = (180, 230, 1420, 890)
WAR_POPUP_ATTACK_REGION = (880, 600, 1150, 760)
WAR_RETURN_HOME_REGION = (0, 700, 260, 900)
WAR_ICON_FALLBACK = (104, 822)

# Camera calibration
ZOOM_SEARCH_BOX = (60, 45, 800, 620)         # 860x732: skip the HUD (loot, buttons, troop bar)
ZOOM_TRAVEL_RANGE = (40, 320)                # finger travel (px) searched during calibration

# Battle map and deployment
ATTACK_HUD_BOXES = (                       # battle screen areas a tap must never reach (1600 x 900)
    (0, 0, 340, 255),               # attacker name and available loot
    (690, 0, 910, 100),             # battle timer
    (1225, 0, 1600, 215),           # own resources
    (0, 600, 235, 720),             # End Battle / Surrender
    (215, 625, 485, 720),           # Boost Heroes (next to End Battle before the first troop; seen 22 Nov)
    (1320, 560, 1600, 720),         # damage and stars
    (0, 712, 1600, 900),            # troop bar
)
ATTACK_BAR_SCROLL_LEFT = (1300, 812, 300, 812, 500)
ATTACK_BAR_SCROLL_BACK = (300, 812, 1300, 812, 500)
CSV_SIEGE_BAR_REGION = (17, 733, 1584, 884)   # fixed_points.TROOP_BAR_REGION
CSV_NO_DROP_ZONES = [         # (x1, y1, x2, y2): loot panel, surrender/end-battle buttons
    (0, 40, 240, 250),
    (0, 620, 240, 900),
]
DEPLOY_ZONE_COMPACT_UI_REGIONS = (
    (0, 0, 205, 190),       # opponent loot and battle timer
    (680, 520, 860, 635),   # Next
    (0, 565, 130, 635),     # End Battle
    (0, 630, 860, 732),     # troop bar
    (640, 0, 860, 185),     # resources and shields
)
DEPLOY_FOUR_SIDES = [
    ((385, 624), (160, 456)),
    ((163, 414), (690, 24)),
    ((913, 17), (1399, 381)),
    ((1415, 466), (1112, 711)),
]
DEPLOY_FOUR_SIDES_REVERSED = [
    ((1123, 711), (1451, 460)),
    ((1444, 398), (949, 26)),
    ((658, 22), (167, 392)),
    ((168, 465), (476, 701)),
]
LOOTMAX_FIELD = (20, 20, 840, 600)          # deployable 860 screen area (above the troop bar)
REDLINE_UI_REGIONS = [                # (x1, y1, x2, y2) battle UI drawn over the map
    (0, 0, 380, 250),         # player name + available loot
    (680, 0, 920, 95),        # "Battle starts in" timer
    (1230, 0, 1600, 210),     # own resources
    (0, 630, 230, 720),       # End Battle
    (1320, 570, 1600, 720),   # Next
    (0, 725, 1600, 900),      # troop bar
]
LEDGER_LOOT_REGION = (0, 20, 360, 260)

# Clan Games
CLAN_GAMES_ROW_MINUS_OFFSET = (37, -36)               # minus button relative to an army-row tile centre
CLAN_GAMES_TROOP_ROW_REGION = (690, 230, 1570, 370)   # army row with the troop picker open
CLAN_GAMES_SPELL_ROW_REGION = (690, 345, 1570, 485)   # army row with the spell picker open

# Interactive tools
UPGRADE_TOOL_SCROLL = (800, 450, 800, 300, 200)
LEGACY_UPGRADE_TOOL_CLOSE_REGION = (1540, 5, 1600, 55)
LEGACY_TEMPLATE_CANARY_CLOSE_POINT = (1420, 330)

# Profile switching and login rewards
LOGIN_TAP_LABEL_REGION = (360, 195, 480, 250)
LOGIN_TAP_POINT = (420, 340)          # the chest body, just under the "Tap!" label
LOGIN_CONTINUE_REGION = (300, 500, 540, 580)
LOGIN_SKIP_REGION = (740, 530, 860, 600)
PROFILE_SCROLL_UP = (1133, 187, 1152, 773)
PROFILE_SCROLL_DOWN = (1152, 773, 1133, 187)

# Scheduled actions
PLANNER_WAR_BUTTON_REGION = (0, 500, 220, 660)        # home screen war button with its countdown
PLANNER_WINDOW_TITLE_REGION = (25, 105, 845, 250)     # upgrade window: the building / hero name
PLANNER_COST_X = (750, 838)                           # Build-menu row price; measured on 860x732

# OCR repair hints (legacy 1600x900)
SELF_HEAL_LABELS = {
    'army_button': (['edit', 'army'], (0, 780, 420, 900), (14, 8)),
    'attack_button': (['battle'], (0, 700, 220, 900), (10, 8)),
    'build_button': (['build'], (1380, 700, 1600, 900), (10, 8)),
    'shop_button_home': (['shop'], (1420, 380, 1600, 540), (10, 8)),
    'return_home': (['return', 'home'], (600, 680, 1000, 860), (14, 10)),
    'end_battle': (['end', 'battle'], (0, 610, 260, 730), (12, 8)),
    'surrender_battle': (['surrender'], (0, 610, 260, 730), (12, 8)),
    'next_button': (['next'], (1340, 560, 1600, 720), (12, 8)),
    'okay_button': (['okay'], (380, 380, 1220, 760), (30, 14)),
}
