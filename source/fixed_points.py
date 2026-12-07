# fixed_points: coordinates for the 860x732 landscape emulator (DPI 160).
# Every value here is for 860x732; the old 1600x900 set was removed on purpose.
# Conventions:
#   (x, y)                       -> tap point
#   (x1, y1, x2, y2)             -> region (crop(screen, box) => screen[y1:y2, x1:x2])
#   (x1, y1, x2, y2, duration)   -> swipe (passed as adb.swipe(*SWIPE))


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
HOME_FIND_BATTLE_BUTTON = (141, 490)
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
