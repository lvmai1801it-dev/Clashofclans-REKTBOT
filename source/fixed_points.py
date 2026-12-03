# ACBot Basic v1.6.7 - fixed_points: hard-coded screen coordinates / regions.
# Reconstructed from Pyarmor-decrypted bytecode (fixed_points, Python 3.10).
#
# All values assume a 1600x900 landscape emulator screen (see BATTLE_FASTFORWARD_REGION /
# CHEST_CONTINUE_SEARCH_REGION = (0, 0, 1600, 900) and ui2_zoom's 1600/900 bound defaults).
# Conventions:
#   (x, y)                       -> tap point
#   (x1, y1, x2, y2)             -> region (crop(screen, box) => screen[y1:y2, x1:x2])
#   (x1, y1, x2, y2, duration)   -> swipe (passed as adb.swipe(*SWIPE))


def crop(screen, box):
    x1, y1, x2, y2 = box
    return screen[y1:y2, x1:x2]


HOME_UPGRADES_BUTTON = (753, 57)
HOME_ATTACK_BUTTON = (104, 791)
HOME_FIND_BATTLE_BUTTON = (728, 526)
HOME_ATTACK_TIMEOUT_REGION = (42, 480, 265, 610)
HOME_ATTACK_BUTTON_REGION = (11, 591, 115, 723)
HOME_CONFIRM_ATTACK_BUTTON = (1421, 799)
HOME_ARMY_TAB_CLOSE = (800, 211)
HOME_SEND_TROOP_REQUEST = (985, 625)
HOME_OPEN_SETTINGS = (85, 100)
HOME_SETTINGS_TAB = (1265, 75)
HOME_OPEN_PROFILES = (1054, 172)
HOME_CLOSE_SETTINGS = (1398, 70)
HOME_CLOSE_PROFILES = (54, 60)
SAFE_CLOSE_POINT = (1544, 578)
ERROR_POPUP_CHECK_REGION = (380, 234, 1215, 672)
COLLECTOR_SEARCH_REGION = (112, 111, 1488, 877)
HOME_ACTIVATE_SUPER_REGION = (691, 232, 1563, 374)
HOME_ACTIVATE_SUPER_DARK = (949, 669)
UPGRADE_ZONE_REGION = (1420, 635, 1488, 683)
HOME_BUILDER_COUNT_REGION = (1418, 671, 1493, 714)
BUILDER_SWIPE_DOWN = (900, 300, 800, 300, 250)
BUILDER_SWIPE_LEFT = (600, 300, 600, 450, 150)
LEAGUE_OVERVIEW_CLOSE = (1548, 89)
BATTLE_NEXT_BUTTON = (1476, 642)
BATTLE_END_BUTTON = (117, 673)
BATTLE_END_CONFIRM_BUTTON = (982, 583)
BATTLE_RETURN_HOME_BUTTON = (430, 626)
BATTLE_FASTFORWARD_REGION = (0, 0, 1600, 900)
PICK_BATTLE_REWARD_ENABLED = True
PICK_BATTLE_REWARD_REGION = (503, 120, 1101, 272)
PICK_BATTLE_REWARD_THRESHOLD = 0.85
PICK_BATTLE_REWARD_TAP = (1122, 428)
PICK_END_BATTLE_REWARD_TAP = (466, 464)
WALL_UPGRADE_GOLD_BUTTON = (975, 699)
WALL_UPGRADE_ELIXIR_BUTTON = (1160, 699)
WALL_UPGRADE_MORE_BUTTON = (801, 692)
WALL_CHAIN_CONFIRM_BUTTON = (972, 584)
WALL_ADD_BUTTON = (800, 698)
WALL_REMOVE_BUTTON = (444, 698)
WALL_COST_GOLD_REGION = (821, 638, 936, 656)
WALL_COST_ELIXIR_REGION = (998, 638, 1113, 656)
WALL_LEVEL_CHECK_REGION = (367, 624, 1237, 780)
WALL_BUTTON_REGION = (207, 614, 1407, 791)
EVENT_CHEST_CONTINUE_BUTTON = (813, 815)
CHEST_CONTINUE_SEARCH_REGION = (0, 0, 1600, 900)
CHEST_CONTINUE_MATCH_THRESHOLD = 0.85
TROOP_BAR_REGION = (17, 733, 1584, 884)
HOME_BUTTONS_LEFT_REGION = (3, 3, 551, 893)
HOME_BUTTONS_RIGHT_REGION = (1275, 465, 1593, 891)
UPGRADE_LIST_REGION = (1175, 60, 1597, 800)
HOME_BUILD_BUTTON = (1495, 800)
HOME_MENU_BUILDERS_TAB = (1222, 850)
HOME_MENU_CLOSE = (1572, 28)
HOME_MENU_OPEN_CHECK_REGION = (1556, 12, 1590, 46)
HOME_MENU_OPEN_MIN_RED_FRACTION = 0.15
HOME_LIST_SCROLL_UP_SHORTEN_PX = 30
HOME_STAR_BONUS_OKAY = (808, 765)
HOME_GOLD_REGION = (1340, 33, 1524, 60)
HOME_ELIXIR_REGION = (1340, 95, 1524, 122)
LOOT_BAR_GOLD_REGION = (1262, 30, 1525, 36)
LOOT_BAR_ELIXIR_REGION = (1262, 92, 1525, 98)
LOOT_BAR_DARK_REGION = (1345, 153, 1530, 159)
ENEMY_GOLD_REGION = (79, 112, 228, 143)
ENEMY_ELIXIR_REGION = (78, 159, 228, 190)
# FIX: the bottom was 237, which cut 3-4 px off the dark elixir digits; a clipped "5" then matched
# the "9" template (5 092 was read as 9092, 566 as 966). Found by smart/ledger.py: 3-star wins that
# brought less dark elixir than the base "offered". Checked on saved screens: 242 and above read right.
ENEMY_DARK_REGION = (78, 207, 228, 246)
ENEMY_LOOT_ANCHOR_TOP_LEFT = (82, 85)
ENEMY_LOOT_ANCHOR_SEARCH_REGION = (0, 40, 360, 200)
ENEMY_LOOT_ANCHOR_THRESHOLD = 0.8
BATTLE_GOLD_TOP_REGION = (630, 393, 838, 433)
BATTLE_ELIXIR_TOP_REGION = (630, 453, 838, 493)
BATTLE_DARK_TOP_REGION = (655, 512, 838, 552)
BATTLE_GOLD_BOTTOM_REGION = (1130, 440, 1255, 468)
BATTLE_ELIXIR_BOTTOM_REGION = (1130, 486, 1255, 514)
BATTLE_DARK_BOTTOM_REGION = (1130, 531, 1255, 559)
TROOP_COUNT_BOX_WIDTH = 55
TROOP_COUNT_BOX_HEIGHT = 34
TROOP_COUNT_Y_OFFSET = 35
TROOP_COUNT_X_OFFSET = 45
TROOP_COUNT_BOX_WIDTH_SMALL = 55
TROOP_COUNT_BOX_HEIGHT_SMALL = 34
TROOP_COUNT_Y_OFFSET_SMALL = 25
TROOP_COUNT_X_OFFSET_SMALL = 45
BATTLE_STAR_POINTS = [(685, 190), (835, 190), (955, 175)]
# Polygon (screen coords) inside which a detected Town Hall is accepted (Vision.th_inside_allowed_area).
TH_ZONE_POLY = [(504, 720), (96, 416), (644, 13), (933, 8), (1475, 418), (1084, 712)]
HOME_UPGRADE_LIST_TOP_REGION = (1218, 126, 1558, 211)
HOME_UPGRADE_LIST_BOTTOM_REGION = (1221, 580, 1550, 722)
HOME_UPGRADE_LIST_UP_START_REGION = (1218, 126, 1558, 211)
BUILDER_SWIPE_UP = (800, 300, 800, 400, 300)
CLAN_GAMES_CLOSE = (1421, 59)
CLAN_GAMES_REGION = (503, 141, 1443, 683)
CLAN_GAMES_FINISHED_REGION = (161, 765, 468, 847)
CLAN_GAMES_SWIPE = (975, 638, 974, 287, 300)
CLAN_GAMES_ACTIVE_REGION = (587, 157, 781, 390)
CLAN_GAMES_COLOR_TEST = (620, 327)
CC_TRASH = (1225, 672)
CC_REQUEST = (1497, 725)
CC_EDIT = (1111, 170)
CC_CONFIRM = (1174, 774)
CC_SWIPE = (1206, 494, 660, 500, 700)
CC_SWIPE_BACK = (660, 500, 1206, 494, 700)
CC_REQUEST_REGION = (277, 318, 1330, 678)
EDIT_ARMY_TROOP = (757, 301)
EDIT_ARMY_TROOP_SWIPE = (1180, 700, 528, 700, 200)
EDIT_ARMY_TROOP_SWIPE_BACK = (528, 700, 1180, 700, 200)
EDIT_ARMY_TROOP_STEP_SWIPE = (1100, 700, 600, 700, 600)
EDIT_ARMY_SEARCH_MAX_SWIPES = 3
EDIT_ARMY_TROOP_REMOVE1 = (797, 265)
EDIT_ARMY_TROOP_REMOVE2 = (924, 263)
EDIT_ARMY_SPELL = (764, 526)
EDIT_ARMY_SPELL_REMOVE1 = (797, 379)
EDIT_ARMY_SPELL_REMOVE2 = (925, 380)
EDIT_ARMY_DONE = (322, 91)
EDIT_ARMY_REGION = (25, 519, 1581, 885)

# Note: computed here, so the two names defined below are NOT part of __all__.
__all__ = [name for name in globals() if name.isupper()]

NEW_UI_MATCH_THRESHOLD = 0.85
# Scripted tap/swipe sequence for the new-UI intro/tutorial:
#   (N, 'tap', x, y)  /  (N, 'swipe', x1, y1, x2, y2, duration)
# RECON: the meaning of the leading integer N (likely a delay in ms) is inferred; the consumer
# lives in another module (new_ui_intro).
NEW_UI_INTRO_STEPS = [
    (3144, 'tap', 1495, 800),
    (2189, 'tap', 1219, 42),
    (1518, 'tap', 1215, 31),
    (1410, 'tap', 1445, 860),
    (950, 'tap', 1527, 852),
    (1240, 'tap', 1098, 693),
    (1043, 'tap', 1527, 80),
    (1244, 'tap', 1334, 835),
    (1238, 'tap', 1247, 142),
    (745, 'tap', 1209, 837),
    (1938, 'tap', 1514, 571),
    (2307, 'tap', 96, 132),
    (3141, 'tap', 1098, 525),
    (1199, 'tap', 1401, 75),
    (1882, 'tap', 96, 460),
    (3147, 'tap', 1117, 657),
    (1555, 'tap', 667, 402),
    (1134, 'tap', 115, 808),
    (1134, 'tap', 180, 203),
    (654, 'tap', 178, 203),
    (1088, 'tap', 174, 201),
    (1043, 'tap', 1477, 42),
    (729, 'tap', 215, 843),
    (948, 'tap', 1552, 88),
    (1340, 'tap', 1525, 569),
    (1285, 'swipe', 1251, 737, 781, 1, 1580),
    (2090, 'tap', 324, 615),
    (1706, 'tap', 891, 705),
    (2311, 'tap', 709, 582),
    (2905, 'tap', 855, 477),
    (1353, 'tap', 858, 458),
]


# ==============================================================================
# RESOLUTION PROFILE 860x732 (DPI 160) - MyBot Standard
# ==============================================================================
# In 860x732 landscape mode:
# - Aspect ratio is ~1.175 (nearly 4:3 / squarish)
# - Loot counters & HUD are repositioned compared to 16:9 (1600x900)
# Tùy chỉnh trực tiếp hoặc qua công cụ Template Tool để khớp từng pixel:

HOME_GOLD_REGION_860 = (645, 15, 851, 45)
HOME_ELIXIR_REGION_860 = (645, 52, 851, 82)
BATTLE_MENU_HEADER_REGION_860 = (0, 0, 185, 72)
INACTIVITY_DIALOG_REGION_860 = (155, 270, 705, 460)
LOADING_LABEL_REGION_860 = (355, 629, 507, 672)

HOME_ATTACK_BUTTON_860 = (64, 669)
HOME_FIND_BATTLE_BUTTON_860 = (141, 490)
BATTLE_ATTACK_CONFIRM_860 = (717, 536)
BATTLE_NEXT_BUTTON_860 = (776, 577)
BATTLE_END_BUTTON_860 = (65, 595)
TROOP_BAR_Y_860 = 630
TROOP_SLOT_CENTRES_860 = (56, 132, 212, 286, 366, 436, 508, 580, 650, 726, 797)
LOOT_BAR_GOLD_REGION_860 = (650, 22, 825, 28)
LOOT_BAR_ELIXIR_REGION_860 = (650, 70, 825, 76)
LOOT_BAR_DARK_REGION_860 = (705, 95, 828, 102)

# Vùng đọc tài nguyên nhà đối thủ (Góc trên bên trái khi đi dò nhà):
# dark starts at y=126: with y1=128 the DigitOCR lost the top of the digits and read None.
ENEMY_GOLD_REGION_860 = (47, 67, 128, 86)
ENEMY_ELIXIR_REGION_860 = (47, 97, 128, 116)
ENEMY_DARK_REGION_860 = (47, 127, 128, 147)
ENEMY_LOOT_ANCHOR_SEARCH_REGION_860 = (0, 30, 220, 160)

# Overall Damage "NN%" (bottom-right of the battle screen).
# ĐO THẬT từ MyBot gốc cho khung 860x732, không phải suy ra bằng tỉ lệ:
#   getOcrOverAllDamage(780, 527 + $g_iBottomOffsetY, 66)   -> getOcrAndCapture(..., 66, 20)
#   $g_iBottomOffsetY = $g_iDEFAULT_HEIGHT(780) - 720 = 60
# Vậy crop là (780, 587) rộng 66 cao 20.
DAMAGE_REGION_860 = (780, 587, 846, 607)
# Nút End Battle và vùng xác nhận, lấy theo bố cục 860 của MyBot
# (EndBattle nằm góc dưới trái: GetButtonDiamond "EndBattle").
END_BATTLE_REGION_860 = (1, 570, 140, 628)
END_BATTLE_CONFIRM_REGION_860 = (240, 250, 630, 645)

# ------------------------------------------------------------------------------
# 860 gameplay constants measured directly on the emulator (02 Dec 2026).
# `display_profile.apply(860, 732)` copies every *_860 value onto its base name,
# so the modules that read `fp.HOME_ATTACK_BUTTON` etc. get the 860 value.
# ------------------------------------------------------------------------------
HOME_ATTACK_BUTTON_REGION_860 = (10, 595, 120, 730)
HOME_CONFIRM_ATTACK_BUTTON_860 = (717, 536)      # "Attack!" inside My Army
HOME_BUILD_BUTTON_860 = (797, 674)
HOME_MENU_BUILDERS_TAB_860 = (545, 685)
HOME_MENU_CLOSE_860 = (837, 25)
HOME_MENU_OPEN_CHECK_REGION_860 = (820, 8, 855, 42)
HOME_BUILDER_COUNT_REGION_860 = (748, 590, 800, 622)
SAFE_CLOSE_POINT_860 = (250, 120)                # empty ground: deselect / dismiss
HOME_ARMY_TAB_CLOSE_860 = (790, 187)             # X of the My Army window
LEAGUE_OVERVIEW_CLOSE_860 = (792, 192)
HOME_BUTTONS_LEFT_REGION_860 = (0, 650, 200, 732)  # Edit Army button of the battle menu
ERROR_POPUP_CHECK_REGION_860 = (150, 180, 710, 600)  # centre of the screen, where popups sit

TROOP_BAR_REGION_860 = (0, 632, 860, 732)
TROOP_COUNT_X_OFFSET_860 = 17
TROOP_COUNT_Y_OFFSET_860 = 22
TROOP_COUNT_BOX_WIDTH_860 = 30
TROOP_COUNT_BOX_HEIGHT_860 = 18

# Model OCR glyph cho số lượng lính, đúng như MyBot (getOcr.au3:245, 249):
#   getTroopCountSmall -> "coc-t-s"  (57x16)  đọc trước
#   getTroopCountBig   -> "coc-t-b"  (55x17, lệch lên 2px) đọc khi kết quả = 0
TROOP_COUNT_MODEL_SMALL = 'coc-t-s'
TROOP_COUNT_MODEL_BIG = 'coc-t-b'
TROOP_COUNT_X_OFFSET_SMALL_860 = 17
TROOP_COUNT_Y_OFFSET_SMALL_860 = 22
TROOP_COUNT_BOX_WIDTH_SMALL_860 = 30
TROOP_COUNT_BOX_HEIGHT_SMALL_860 = 18

BATTLE_FASTFORWARD_REGION_860 = (0, 0, 860, 732)
CHEST_CONTINUE_SEARCH_REGION_860 = (0, 0, 860, 732)
COLLECTOR_SEARCH_REGION_860 = (60, 80, 800, 630)   # village area without the HUD

UPGRADE_LIST_REGION_860 = (510, 50, 850, 680)
HOME_UPGRADE_LIST_TOP_REGION_860 = (520, 60, 840, 140)
HOME_UPGRADE_LIST_BOTTOM_REGION_860 = (520, 590, 840, 660)
HOME_UPGRADE_LIST_UP_START_REGION_860 = (520, 60, 840, 140)
WALL_LEVEL_CHECK_REGION_860 = (150, 545, 710, 640)
WALL_BUTTON_REGION_860 = (150, 555, 710, 640)
WALL_UPGRADE_GOLD_BUTTON_860 = (475, 597)
WALL_UPGRADE_ELIXIR_BUTTON_860 = (566, 597)
WALL_UPGRADE_MORE_BUTTON_860 = (382, 597)
WALL_COST_GOLD_REGION_860 = (435, 555, 515, 580)
WALL_COST_ELIXIR_REGION_860 = (525, 555, 605, 580)

# Accept a Town Hall anywhere inside the visible enemy base area.
TH_ZONE_POLY_860 = [(40, 30), (820, 30), (820, 700), (40, 700)]

# ------------------------------------------------------------------------------
# Result-screen values measured on the 860x732 "Defeat / You got" screen (02/12/2026).
# The old 1600 digits/battle templates read these glyphs correctly after resizing.
# ------------------------------------------------------------------------------
BATTLE_RETURN_HOME_BUTTON_860 = (412, 589)
BATTLE_GOLD_TOP_REGION_860 = (350, 330, 465, 352)
BATTLE_ELIXIR_TOP_REGION_860 = (350, 370, 465, 394)
BATTLE_DARK_TOP_REGION_860 = (340, 410, 465, 436)
# The 860 result screen has one row per resource; the "bottom" reads are kept in-frame
# and empty so the sum in _read_battle_end_loot_once stays correct.
BATTLE_GOLD_BOTTOM_REGION_860 = (600, 330, 700, 352)
BATTLE_ELIXIR_BOTTOM_REGION_860 = (600, 370, 700, 394)
BATTLE_DARK_BOTTOM_REGION_860 = (600, 410, 700, 436)
BATTLE_STAR_POINTS_860 = [(334, 134), (424, 116), (526, 134)]
HOME_STAR_BONUS_OKAY_860 = (535, 472)
