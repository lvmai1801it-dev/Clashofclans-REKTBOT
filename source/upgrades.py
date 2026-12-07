# upgrades.py - auto upgrades through the in-game Build menu (new module, Pro feature).
#
# Same approach as MyBot PHMOD's AutoUpgrade / AutoLabUpgrade: let the game's own list decide.
# The Build menu (hammer button, bottom right) has four tabs, captured live at 1600x900:
#   Builders   "Buildings & Heroes"  buildings and heroes          counter "free/total" (builders)
#   Lab        "Army Upgrades"       troops, spells, sieges        counter "free/1"
#   Blacksmith "Hero Equipment"      equipment (ores, no counter)
#   Pets       "Hero Pets"           pets                          counter "free/1"
# Each tab lists in-progress items first (green rows), then "Suggested upgrades", then the rest.
# A row's cost is white when affordable and red when not. Tapping a row opens "Upgrade X to Level
# N?" with a green Confirm button showing the cost. Lab / pet windows also offer "Confirm Hammer of
# ..." (spends a magic item) - only the GREEN resource Confirm is ever pressed.
import time

import cv2
import numpy as np

from pathlib import Path
from adb import swipe, tap
from smart import planner
from utils.runtime_paths import resolve_resource_path, resolve_writable_path

BUILD_BUTTON = (797, 674)
MENU_CLOSE = (837, 25)
TABS = {'builders': (545, 685), 'lab': (635, 685), 'equipment': (725, 685), 'pets': (815, 685),
        # Builder Base menu: two tabs only (Buildings & Heroes incl. walls, Star Laboratory)
        'bb_builders': (600, 677), 'bb_lab': (769, 677)}
COUNTER_BOX = 22                     # half width of the "free/total" counter under each tab icon
COUNTER_Y = (690, 712)
BUILDERS_TAB_COUNTER = (TABS['builders'][0] - COUNTER_BOX, COUNTER_Y[0],
                        TABS['builders'][0] + COUNTER_BOX, COUNTER_Y[1])
LIST_X = (510, 850)
LIST_Y = (55, 660)
HEADER_Y = (55, 95)                  # "Buildings & Heroes" title bar: green tint, never a row
CARD_PROBE_X = 740                   # background strip between the card name and the numbers:
                                     # brown = upgradable, dark green = upgrade running
MENU_OPEN_REGION = (820, 5, 860, 45)     # top-right close X of the Build menu
MIN_CARD_HEIGHT = 20    # a card clipped at the list edge (top/bottom) is still worth tapping
COST_X = (765, 835)                  # the price digits of a row (right of the name, left of the icon)
GEM_ICON_X = (836, 860)              # the currency icon of a row: a green gem means "costs gems"
GEM_ICON_PIXELS = 15                 # a gem icon yields ~41 such pixels; gold/elixir rows yield 0
SAFE_TAP = (250, 120)                # empty ground: deselects a building
RED_PIXELS_UNAFFORDABLE = 25
WINDOW_CLOSE_REGION = (760, 90, 850, 175)   # the window X: measured at (807,132) on 860x732
CONFIRM_REGION = (500, 500, 760, 645)       # green Confirm button: measured at (627,572), 155x65
SCROLL = (700, 600, 700, 200)        # inside the card column, away from text and the tab bar
MAX_SCROLLS = 10                # storages/traps sit deep in the list; walls.py scrolls 8 for the same list
MAX_PER_RUN = 3
INTERVAL_SECONDS = 1800

_state = {'next_run': {}, 'skip_rows': set()}

# Picker keys are also used to look up Build-row templates.
UPGRADE_TREE = [
    ('defense', 'Defense', [
        ('cannon', 'Cannon'), ('archer tower', 'Archer Tower'), ('mortar', 'Mortar'),
        ('air defense', 'Air Defense'), ('wizard tower', 'Wizard Tower'),
        ('air sweeper', 'Air Sweeper'), ('hidden tesla', 'Hidden Tesla'),
        ('bomb tower', 'Bomb Tower'), ('x-bow', 'X-Bow'), ('inferno tower', 'Inferno Tower'),
        ('eagle artillery', 'Eagle Artillery'), ('scattershot', 'Scattershot'),
        ('monolith', 'Monolith'), ('ricochet cannon', 'Ricochet Cannon'),
        ('multi-gear tower', 'Multi-Gear Tower'), ('flask tower', 'Flask Tower'),
    ]),
    ('hero', 'Hero', [
        ('barbarian king', 'Barbarian King'), ('archer queen', 'Archer Queen'),
        ('grand warden', 'Grand Warden'), ('royal champion', 'Royal Champion'),
        ('minion prince', 'Minion Prince'), ('dragon duke', 'Dragon Duke'),
    ]),
    ('resource', 'Resource', [
        ('gold mine', 'Gold Mine'), ('elixir collector', 'Elixir Collector'),
        ('dark elixir drill', 'Dark Elixir Drill'), ('gold storage', 'Gold Storage'),
        ('elixir storage', 'Elixir Storage'), ('dark elixir storage', 'Dark Elixir Storage'),
    ]),
    ('army', 'Army', [
        ('army camp', 'Army Camp'), ('barracks', 'Barracks'), ('dark barracks', 'Dark Barracks'),
        ('laboratory', 'Laboratory'), ('spell factory', 'Spell Factory'),
        ('dark spell factory', 'Dark Spell Factory'), ('clan castle', 'Clan Castle'),
        ('workshop', 'Workshop'), ('blacksmith', 'Blacksmith'), ('pet house', 'Pet House'),
    ]),
    ('trap', 'Trap', [
        ('bomb', 'Bomb'), ('spring trap', 'Spring Trap'), ('giant bomb', 'Giant Bomb'),
        ('air bomb', 'Air Bomb'), ('seeking air mine', 'Seeking Air Mine'),
        ('skeleton trap', 'Skeleton Trap'), ('tornado trap', 'Tornado Trap'),
    ]),
    ('other', 'Permanent', [
        ('town hall', 'Town Hall'), ('builder', "Builder's Hut"),('wall', "Wall")
    ]),
    ('new', 'New', []),
]

_ALL_TREE_KEYS = {k for k, _l, _kids in UPGRADE_TREE} | {ck for _k, _l, kids in UPGRADE_TREE for ck, _cl in kids}


def _allowed_types(cfg):
    """Set of picked keys (categories and/or single buildings) the bot may upgrade, or None when
    everything is allowed."""
    raw = str(cfg.get('AUTO_UPGRADE_TYPES', '') or '').strip().lower()
    if not raw:
        return None
    if raw == 'none':
        return set()
    keys = {k.strip() for k in raw.split(',') if k.strip()}
    unknown = keys - _ALL_TREE_KEYS
    if unknown:
        print(f'[UPGRADE] unknown upgrade types ignored: {sorted(unknown)}')
    keys &= _ALL_TREE_KEYS
    return keys


TEMPLATE_GROUPS = ('army', 'defense', 'hero', 'resource', 'new', 'permanent')
# The Build row name starts after the building portrait and level badge.
TEMPLATE_X = (560, 740)              # name text only: the timer column starts at x~742
TEMPLATE_TOP_PADDING = 4
TEMPLATE_THRESHOLD = 0.88
TEMPLATE_MARGIN = 0.03
TEMPLATE_FOLDERS = {'trap': 'defense', 'other': 'permanent'}
# Name crops measured on 860x732 (one per building, "NNN - <Name>.png"). These replace the
# scaled 1600 crops in upgrade_templates/, which scored only ~0.44 against the same rows.
DATASET_DIR = Path('templates_860x732/upgrades/dataset/02-name-templates/brown-not-started')


def upgrade_template_root():
    return resolve_writable_path('upgrade_templates')


def template_item_slug(name):
    return '-'.join(name.lower().replace('-', ' ').split())


def _load_dataset_templates():
    """One template per building name, read from the 860 dataset folder."""
    folder = resolve_resource_path(str(DATASET_DIR))
    if not folder.is_dir():
        return []
    item_keys = {template_item_slug(key): (category, key)
                 for category, _, children in UPGRADE_TREE for key, _ in children}
    templates = []
    for path in sorted(folder.glob('*.png')):
        name = path.stem.split(' - ', 1)[-1]          # "005 - Archer Queen" -> "Archer Queen"
        slug = template_item_slug(name)
        mapped = item_keys.get(slug)
        category, item = mapped if mapped else ('other', slug)
        selector = 'other' if category == 'permanent' else category
        image = cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
        if image is None or min(image.shape[:2]) < 8:
            _log(f'builders: invalid dataset template {path}')
            continue
        templates.append(((category, item), {selector, item}, image))
    return templates


def _load_building_templates():
    dataset = _load_dataset_templates()
    if dataset:
        return dataset
    item_keys = {template_item_slug(key): (category, key)
                 for category, _, children in UPGRADE_TREE for key, _ in children}
    templates = []
    for group in TEMPLATE_GROUPS:
        for path in sorted((upgrade_template_root() / group).glob('*/*.png')):
            mapped = item_keys.get(path.parent.name)
            category, item = mapped if mapped else (group, path.parent.name)
            if mapped and TEMPLATE_FOLDERS.get(category, category) != group:
                category, item = group, path.parent.name
            selector = 'other' if group == 'permanent' else category
            try:
                image = cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
            except (OSError, cv2.error):
                image = None
            if (image is None or min(image.shape[:2]) < 8 or image.shape[1] > TEMPLATE_X[1] - TEMPLATE_X[0]
                    or not image.std(axis=(0, 1)).any()):
                _log(f'builders: invalid upgrade template {path}')
                continue
            templates.append(((group, item), {selector, item}, image))
    return templates


def building_name_region(card):
    # The card probe runs through the rounded left edge, below the top of some name crops.
    y1, y2 = card
    x1, x2 = TEMPLATE_X
    return x1, max(LIST_Y[0], y1 - TEMPLATE_TOP_PADDING), x2, y2


def building_card_match(screen, card, templates):
    """Return the best identity, selectors, score and recognition status for one row."""
    x1, y1, x2, y2 = building_name_region(card)
    region = screen[y1:y2, x1:x2]
    scores = {}
    for identity, selectors, image in templates:
        height, width = image.shape[:2]
        if height > region.shape[0] or width > region.shape[1]:
            continue
        score = cv2.minMaxLoc(cv2.matchTemplate(region, image, cv2.TM_CCOEFF_NORMED))[1]
        if identity not in scores or score > scores[identity][0]:
            scores[identity] = (score, selectors)
    ranked = sorted(scores.items(), key=lambda result: result[1][0], reverse=True)
    if not ranked:
        return None, set(), None, 'no-template'
    identity, (score, selectors) = ranked[0]
    if score < TEMPLATE_THRESHOLD:
        return identity, set(), score, 'low-score'
    if len(ranked) > 1 and score - ranked[1][1][0] < TEMPLATE_MARGIN:
        return identity, set(), score, 'ambiguous'
    return identity, selectors, score, 'matched'


def _match_building_card(screen, card, templates):
    return building_card_match(screen, card, templates)[1]


def _debug_dir() -> Path:
    d = resolve_writable_path('logs/upgrade_debug')
    d.mkdir(parents=True, exist_ok=True)
    return d


def _save_debug(image, tag: str, caption: str = "") -> str:
    folder = _debug_dir()
    stamp = time.strftime('%H%M%S')
    filename = f"{stamp}_{tag}.png"
    filepath = folder / filename
    out = image.copy()
    if caption:
        h, w = out.shape[:2]
        cv2.rectangle(out, (10, 10), (min(1590, w - 10), 65), (0, 0, 0), -1)
        cv2.putText(out, caption[:110], (20, 48), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 255, 255), 2, cv2.LINE_AA)
    cv2.imwrite(str(filepath), out)
    return str(filepath)


def _log(msg):
    print(f'[UPGRADE] {msg}')


def due(cfg, kind):
    key = {'builders': 'AUTO_UPGRADE_BUILDINGS', 'lab': 'AUTO_UPGRADE_LAB',
           'equipment': 'AUTO_UPGRADE_EQUIPMENT', 'pets': 'AUTO_UPGRADE_PETS',
           'bb_builders': 'BB_AUTO_UPGRADE', 'bb_lab': 'BB_AUTO_LAB'}[kind]
    return bool(cfg.get(key, False)) and time.time() >= _state['next_run'].get(kind, 0.0)


def _menu_open(vision):
    return vision.match_template_region(MENU_OPEN_REGION, 'upgrade_menu_close', 0.8) is not None


def open_menu(vision):
    for _ in range(2):
        if not _close_window(vision):
            return False
        if _menu_open(vision):
            return True
        tap(*BUILD_BUTTON)
        for _ in range(6):
            time.sleep(0.75)
            if _menu_open(vision):
                return True
    return _menu_open(vision)


def close_menu(vision):
    for _ in range(3):
        if not _menu_open(vision):
            return
        tap(*MENU_CLOSE)
        time.sleep(0.8)


_counter_debug_saves = {}
_last_counter = {}
_counter_tpls = None


def _save_counter_debug(kind, crop):
    """Ground truth for the counter digits: the first two raw counter crops per kind."""
    try:
        n = _counter_debug_saves.get(kind, 0)
        if n >= 2:
            return
        _counter_debug_saves[kind] = n + 1
        path = resolve_writable_path(f"logs/counter_{kind}_{time.strftime('%H-%M-%S')}.png")
        path.parent.mkdir(parents=True, exist_ok=True)
        big = cv2.resize(crop, None, fx=4, fy=4, interpolation=cv2.INTER_NEAREST)
        cv2.imwrite(str(path), big)
    except Exception:
        pass


def _counter_templates():
    """Digit pictures cut from a real counter capture (runtime/templates/counter, 4x scale)."""
    global _counter_tpls
    if _counter_tpls is not None:
        return _counter_tpls
    tpls = {}
    try:
        base = resolve_resource_path('templates/counter')
        for d in ('0', '1', '2', '3'):
            p = base / f'digit_{d}_4x.png'
            if p.is_file():
                img = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
                if img is not None and img.size:
                    tpls[int(d)] = img
    except Exception:
        pass
    _counter_tpls = tpls
    return tpls


def _classify_digit(gray4x, x, y, w, h, tpls):
    """Digit value of one glyph blob: best template match, else the narrow/wide fallback.
    The crop is padded the same as the templates were cut (4 px at 4x) so an exact-size
    template always fits."""
    pad = 4
    crop = gray4x[max(0, y - pad):y + h + pad, max(0, x - pad):x + w + pad]
    best, best_v = -1.0, None
    for d, tpl in tpls.items():
        if crop.shape[0] < tpl.shape[0] or crop.shape[1] < tpl.shape[1]:
            continue
        _mn, mx, _ml, _loc = cv2.minMaxLoc(cv2.matchTemplate(crop, tpl, cv2.TM_CCOEFF_NORMED))
        if mx > best:
            best, best_v = mx, d
    if best_v is not None and best >= 0.72:
        return best_v
    return 1 if w <= 24 else 0            # fallback: a narrow glyph is a 1, a wide one a 0


def _counter_digits(crop):
    """(free, total) read from a tab counter crop, or None when nothing could be read.
    Digit blobs are the leftmost and rightmost tall white blobs - the '/' sits between them."""
    big = cv2.resize(crop, None, fx=4, fy=4, interpolation=cv2.INTER_NEAREST)
    hsv = cv2.cvtColor(big, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array([0, 0, 200]), np.array([180, 60, 255]))
    n, _labels, stats, _c = cv2.connectedComponentsWithStats(mask, connectivity=8)
    boxes = [(stats[i][cv2.CC_STAT_LEFT], stats[i][cv2.CC_STAT_TOP],
              stats[i][cv2.CC_STAT_WIDTH], stats[i][cv2.CC_STAT_HEIGHT])
             for i in range(1, n)
             if stats[i][cv2.CC_STAT_HEIGHT] >= 40 and stats[i][cv2.CC_STAT_AREA] >= 200]
    if len(boxes) < 2:
        return None
    boxes.sort(key=lambda b: b[0])
    gray = cv2.cvtColor(big, cv2.COLOR_BGR2GRAY)
    tpls = _counter_templates()
    lx, ly, lw, lh = boxes[0]
    rx, ry, rw, rh = boxes[-1]
    return int(_classify_digit(gray, lx, ly, lw, lh, tpls)), int(_classify_digit(gray, rx, ry, rw, rh, tpls))


def _log_counter(kind, free, total):
    key = (free, total)
    if _last_counter.get(kind) == key:
        return
    _last_counter[kind] = key
    print(f'[UPGRADE] {kind} counter: {free}/{total}')


def tab_free_count(vision, screen, kind):
    """Free upgrade slots of a tab's counter.

    The lab can have 2 slots (the second is the gem 'goblin' slot, 23 Nov: seen as '1/2' while
    the goblin is researching). The tab is only workable when the counter is FULL - 1/1 or
    2/2; a partly used counter (1/2) reads as busy (0), so the bot never touches the gem slot.
    Digits are template-matched (templates cut from a real capture); the old single-digit
    width heuristic remains as the fallback."""
    cx = TABS[kind][0]
    y1, y2 = COUNTER_Y
    crop = screen[y1:y2, cx - COUNTER_BOX:cx + COUNTER_BOX]
    _save_counter_debug(kind, crop)
    parsed = _counter_digits(crop)
    if parsed is not None:
        free, total = parsed
        _log_counter(kind, free, total)
        return free if free == total else 0
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array([0, 0, 200]), np.array([180, 60, 255]))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = sorted((cv2.boundingRect(c) for c in contours), key=lambda b: b[0])
    boxes = [b for b in boxes if b[3] >= 7]
    if not boxes:
        return None
    return 1 if boxes[0][2] <= 6 else 0


def find_cards(screen):
    """[(y1, y2), ...] of upgradable rows (brown cards, not the green in-progress rows).

    The card background is the signal: brown (luma ~135, R-B ~74) = free to upgrade,
    dark green (luma ~86) = an upgrade is already running there.
    """
    y1, y2 = LIST_Y
    y1 = max(y1, HEADER_Y[1])        # skip the green "Buildings & Heroes" title bar
    col = screen[y1:y2, CARD_PROBE_X].astype(int)
    cards, start = [], None
    for i, (b, g, r) in enumerate(col):
        luma = (r + 2 * g + b) >> 2
        is_card = luma >= 115 and r > b + 40
        if is_card and start is None:
            start = i
        elif not is_card and start is not None:
            if i - start >= MIN_CARD_HEIGHT:
                cards.append((y1 + start, y1 + i))
            start = None
    if start is not None and y2 - y1 - start >= MIN_CARD_HEIGHT:
        cards.append((y1 + start, y2))
    return cards


def card_costs_gems(screen, card):
    """True when the row's currency icon is a gem.

    Gem-only upgrades (a new building, B.O.T.O's Shack, a finished wall segment, extra slots)
    must never be started: they spend real currency. The icon is a saturated yellow-green
    rhombus; gold and elixir icons have none of those pixels.
    """
    y1, y2 = card
    if y2 <= HEADER_Y[1]:            # the green title bar is not an upgrade row
        return False
    band = cv2.cvtColor(screen[y1:y2, GEM_ICON_X[0]:GEM_ICON_X[1]], cv2.COLOR_BGR2HSV)
    H, S, V = band[..., 0], band[..., 1], band[..., 2]
    gemish = (H >= 35) & (H <= 50) & (S >= 140) & (V >= 170)
    return int(gemish.sum()) >= GEM_ICON_PIXELS


def card_affordable(screen, card):
    y1, y2 = card
    roi = screen[y1 + (y2 - y1) // 3:y2, COST_X[0]:COST_X[1]].astype(int)
    b, g, r = roi[..., 0], roi[..., 1], roi[..., 2]
    red = (r > 200) & (g < 140) & (b < 140)
    return int(red.sum()) < RED_PIXELS_UNAFFORDABLE


def _signature(screen, card):
    y1, y2 = card
    small = cv2.resize(cv2.cvtColor(screen[y1:y2, TEMPLATE_X[0]:TEMPLATE_X[1]],
                                    cv2.COLOR_BGR2GRAY), (32, 8))
    return small.tobytes()


GREEN_BUTTON_REGION = (25, 105, 845, 615)    # inside the upgrade window panel


def _green_button(screen):
    """Purchase button of an upgrade window: a solid green button holding white digits and a
    resource icon. Grass, "Select" and "Defense Overview" buttons have no resource icon."""
    x1, y1, x2, y2 = GREEN_BUTTON_REGION
    hsv_all = cv2.cvtColor(screen, cv2.COLOR_BGR2HSV)
    hsv = hsv_all[y1:y2, x1:x2]
    mask = cv2.inRange(hsv, np.array([35, 110, 110]), np.array([85, 255, 255]))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((11, 11), np.uint8))
    n, _labels, stats, _c = cv2.connectedComponentsWithStats(mask)
    best = None
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if not (120 <= w <= 260 and 45 <= h <= 100 and area >= 0.45 * w * h):
            continue
        box = hsv_all[y1 + y:y1 + y + h, x1 + x:x1 + x + w]
        H, S, V = box[..., 0], box[..., 1], box[..., 2]
        white = float(((S < 50) & (V > 215)).mean())
        icon = float((((H >= 125) & (H <= 165) & (S > 80) & (V > 80)) |      # elixir
                      ((H >= 18) & (H <= 32) & (S > 150) & (V > 170)) |      # gold
                      ((V < 90) & (S > 40))).mean())                         # dark elixir
        if white < 0.03 or icon < 0.015:
            continue
        # The button's top half carries "CONFIRM"; the progress bar above the window body does
        # not. Without this the bar (198x52) beat the real button (155x65) purely on area.
        label = float(((S < 60) & (V > 200)).mean())
        if label < 0.06:
            continue
        if best is None or area > best[0]:
            best = (area, x1 + x + w // 2, y1 + y + h // 2, w, h)
    if not best:
        return None
    _area, cx, cy, w, h = best
    cost = screen[cy - h // 2:cy + h // 2, cx - w // 2:cx + w // 2].astype(int)
    red = ((cost[..., 2] > 200) & (cost[..., 1] < 140) & (cost[..., 0] < 140)).sum()
    return None if red >= RED_PIXELS_UNAFFORDABLE else (cx, cy)


def _gem_window_open(screen):
    """The "buy gems" window (shown when a gem purchase is attempted without enough gems).

    Ported from MyBot's isGemOpen: one red pixel left of the window's red X, or the red line
    under it. Coordinates come from pixel_checks (MID_OFFSET_Y is 0 on 860x732).
    """
    import pixel_checks
    return (pixel_checks.check_pixel(screen, 'is_gem_window1')
            or (pixel_checks.check_pixel(screen, 'is_gem_window2')
                and pixel_checks.check_pixel(screen, 'is_gem_window3')
                and pixel_checks.check_pixel(screen, 'is_gem_window4')))


def _window_costs_gems(screen, confirm):
    """True when the upgrade window prices this upgrade in gems.

    The gem badge sits on the Confirm button itself, right after the price digits. Only that
    strip is searched: a whole-window scan matched the gold detail in a wall preview and would
    have blocked a normal elixir upgrade.
    """
    cx, cy = confirm
    band = cv2.cvtColor(screen[max(0, cy - 30):cy + 40, max(0, cx - 120):cx + 120],
                        cv2.COLOR_BGR2HSV)
    H, S, V = band[..., 0], band[..., 1], band[..., 2]
    gemish = ((H >= 35) & (H <= 50) & (S >= 140) & (V >= 170)).astype(np.uint8)
    gemish = cv2.morphologyEx(gemish, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    n, _labels, stats, _c = cv2.connectedComponentsWithStats(gemish)
    for i in range(1, n):
        w, h, area = stats[i][2], stats[i][3], stats[i][4]
        # A gem icon is a compact blob ~18x20; the green button's own fill has S < 140.
        if 10 <= w <= 32 and 10 <= h <= 32 and area >= 0.45 * w * h:
            return True
    return False


def _green_confirm(vision, screen):
    """Centre of the green resource Confirm button, or None (never the grey hammer button)."""
    tpl = vision.templates.get('upgrade_confirm_label')
    if not tpl:
        return _green_button(screen)
    x1, y1, x2, y2 = CONFIRM_REGION
    gray = cv2.cvtColor(screen[y1:y2, x1:x2], cv2.COLOR_BGR2GRAY)
    res = cv2.matchTemplate(gray, tpl['img'], cv2.TM_CCOEFF_NORMED)
    for _ in range(3):
        _mn, score, _ml, loc = cv2.minMaxLoc(res)
        if score < 0.7:
            return _crafted_confirm(screen, tpl) or _green_button(screen)
        cx, cy = x1 + loc[0] + tpl['w'] // 2, y1 + loc[1] + tpl['h'] // 2
        # Green button: a large share of green-hue pixels (the grey hammer button has none).
        hsv = cv2.cvtColor(screen[cy - 15:cy + 50, cx - 110:cx + 110], cv2.COLOR_BGR2HSV)
        green = ((hsv[..., 0] >= 35) & (hsv[..., 0] <= 85) & (hsv[..., 1] >= 90)).mean()
        if green >= 0.35:
            cost = screen[cy + 10:cy + 50, cx - 110:cx + 110].astype(int)
            red = ((cost[..., 2] > 200) & (cost[..., 1] < 140) & (cost[..., 0] < 140)).sum()
            if red >= RED_PIXELS_UNAFFORDABLE:
                return None              # cost on the button is red: not affordable
            return cx, cy + 20
        res[max(0, loc[1] - 20):loc[1] + 20, max(0, loc[0] - 60):loc[0] + 60] = -1
    return None


CRAFTED_REGION = (25, 105, 845, 615)         # the whole upgrade window panel
CRAFTED_SCALE = 0.75


def _crafted_confirm(screen, tpl):
    """Crafted defenses (e.g. Hot Candle): the window lists the module stats, and the selected
    row's Confirm button sits mid-window with its label drawn at 75%, so the normal search near
    the bottom misses it (skipped every visit since 27 Oct). Same green / red-cost checks."""
    small = cv2.resize(tpl['img'], None, fx=CRAFTED_SCALE, fy=CRAFTED_SCALE, interpolation=cv2.INTER_AREA)
    x1, y1, x2, y2 = CRAFTED_REGION
    gray = cv2.cvtColor(screen[y1:y2, x1:x2], cv2.COLOR_BGR2GRAY)
    _mn, score, _ml, loc = cv2.minMaxLoc(cv2.matchTemplate(gray, small, cv2.TM_CCOEFF_NORMED))
    if score < 0.7:
        return None
    cx, cy = x1 + loc[0] + small.shape[1] // 2, y1 + loc[1] + small.shape[0] // 2
    hsv = cv2.cvtColor(screen[cy - 12:cy + 38, cx - 80:cx + 80], cv2.COLOR_BGR2HSV)
    if ((hsv[..., 0] >= 35) & (hsv[..., 0] <= 85) & (hsv[..., 1] >= 90)).mean() < 0.35:
        return None
    cost = screen[cy + 8:cy + 38, cx - 80:cx + 80].astype(int)
    if ((cost[..., 2] > 200) & (cost[..., 1] < 140) & (cost[..., 0] < 140)).sum() >= RED_PIXELS_UNAFFORDABLE:
        return None
    return cx, cy + 15


def _close_window(vision):
    for _ in range(2):
        x = vision.match_template_region(WINDOW_CLOSE_REGION, 'upgrade_window_close', 0.55)
        if not x:
            return True
        tap(*x)
        time.sleep(0.8)
    return not vision.match_template_region(WINDOW_CLOSE_REGION, 'upgrade_window_close', 0.55)


def _free_count(vision, kind, screen=None):
    """Free builders / lab / pet slots for the success check (None when unreadable)."""
    if kind == 'builders' and screen is not None:
        return vision.read_builders_free(screen, region=BUILDERS_TAB_COUNTER)
    if kind in ('builders', 'bb_builders'):
        return vision.read_builders_free(screen)
    if kind in ('lab', 'pets', 'bb_lab'):
        return tab_free_count(vision, screen if screen is not None else vision.grab(), kind)
    return None


def tap_building_card(card):
    y1, y2 = card
    tap((LIST_X[0] + LIST_X[1]) // 2, (y1 + y2) // 2)


def _try_card(vision, screen, card, kind, dry_run, free_before=None):
    sig = _signature(screen, card)
    if sig in _state['skip_rows']:
        return False
    y1 = card[0]
    tap_building_card(card)
    time.sleep(1.5)
    window = vision.grab()
    # With no builder free the row only selects the building (no window): never "confirm" there.
    if not vision.match_template(window, 'upgrade_window_close', 0.55, region=WINDOW_CLOSE_REGION):
        _log(f'{kind}: row at y={y1} opened no upgrade window')
        _save_debug(window, f"no_window_{kind}", f"[{kind}] Row at y={y1} opened no upgrade popup")
        tap(*SAFE_TAP)
        time.sleep(0.6)
        return False

    _save_debug(window, f"window_{kind}", f"[{kind}] Upgrade popup opened for row at y={y1}")

    import smart
    if planner.block_hero_upgrade(smart.config(), vision, window):   # Smart page: no hero upgrades in a war
        _save_debug(window, f"war_blocked_{kind}", f"[{kind}] Hero upgrade blocked during War")
        _close_window(vision)
        return False

    confirm = _green_confirm(vision, window)
    if not confirm:
        _state['skip_rows'].add(sig)    # crafting station, max level, ... : skip this session
        _log(f'{kind}: row at y={y1} has no affordable Confirm')
        _save_debug(window, f"no_confirm_{kind}", f"[{kind}] No affordable green Confirm button found")
        _close_window(vision)
        return False
    if _window_costs_gems(window, confirm):
        # Second guard: the row icon may have scrolled, but the window still shows the gem price.
        _state['skip_rows'].add(sig)
        _log(f'{kind}: row at y={y1} costs GEMS - never upgrading that')
        _save_debug(window, f"gem_blocked_{kind}", f"[{kind}] Blocked: this upgrade costs gems")
        _close_window(vision)
        return False

    dbg_confirm = window.copy()
    cv2.circle(dbg_confirm, confirm, 22, (0, 255, 0), 3)
    cv2.putText(dbg_confirm, f"CONFIRM {confirm}", (confirm[0] - 80, confirm[1] - 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2, cv2.LINE_AA)

    if dry_run:
        _log(f'{kind}: dry run, would confirm at {confirm}')
        _save_debug(dbg_confirm, f"dryrun_confirm_{kind}", f"[{kind}] Dry run: target confirm at {confirm}")
        _close_window(vision)
        return True

    _save_debug(dbg_confirm, f"clicking_confirm_{kind}", f"[{kind}] Clicking green confirm at {confirm}")
    tap(*confirm)
    time.sleep(1.5)
    after = vision.grab()
    if _gem_window_open(after):
        # Not enough gems: the game opened the "buy gems" shop window. Close it and never retry.
        _state['skip_rows'].add(sig)
        _log(f'{kind}: row at y={y1} opened the GEM SHOP - blocked')
        _save_debug(after, f"gem_shop_{kind}", f"[{kind}] Gem purchase window appeared - closing it")
        _close_window(vision)
        close_menu(vision)
        return False
    kept_window = vision.match_template(after, 'upgrade_window_close', 0.55, region=WINDOW_CLOSE_REGION)
    if kept_window:
        # Lab may replace Confirm with progress and leave the same window open.
        closed_window = _close_window(vision)
        if not closed_window or kind not in ('lab', 'pets', 'bb_lab') or free_before is None:
            _log(f'{kind}: could not verify confirmation while the window stayed open')
            _save_debug(after, f"stuck_{kind}", f"[{kind}] Confirmation could not be verified")
            return False
    close_menu(vision)
    time.sleep(1.0)
    now = None
    if free_before is not None and kind != 'equipment':
        if kind in ('lab', 'pets', 'bb_lab') and open_menu(vision):
            tap(*TABS[kind])
            time.sleep(1.2)
            now = tab_free_count(vision, vision.grab(), kind)
            close_menu(vision)
            time.sleep(1.0)
        else:
            now = _free_count(vision, kind)
        if kept_window and now is None:
            _log(f'{kind}: could not verify the slot after closing the progress window')
            return False
        if now is not None and now >= free_before:
            _state['skip_rows'].add(sig)
            _log(f'{kind}: counter did not drop ({free_before} -> {now}), upgrade not started')
            _save_debug(window, f"nodrop_{kind}", f"[{kind}] Slot counter did not decrease ({free_before} -> {now})")
            return False
    _log(f'{kind}: upgrade started')
    _save_debug(after, f"success_{kind}", f"[{kind}] Upgrade started successfully!")
    return True


def run_tab(vision, cfg, kind, free=None, dry_run=False):
    """Start up to `free` upgrades from one tab. Returns how many were started.

    The retry delay is scheduled in a finally block: a pass that found nothing to do (every
    builder busy, no affordable row) is retried soon instead of after the full interval, or
    the bot skips the free builders that appear a minute later.
    """
    try:
        return _run_tab(vision, cfg, kind, free, dry_run)
    finally:
        started_now = _state.get('_last_started', 0)
        if started_now:
            _state['next_run'][kind] = time.time() + planner.interval(cfg, INTERVAL_SECONDS)
        else:
            _state['next_run'][kind] = time.time() + RETRY_WHEN_IDLE_SECONDS
        _state['_last_started'] = 0


RETRY_WHEN_IDLE_SECONDS = 90      # a pass that could not start anything is retried this soon


def _run_tab(vision, cfg, kind, free=None, dry_run=False):
    started = 0
    allowed = _allowed_types(cfg) if kind == 'builders' else None
    if allowed == set():
        _log('builders: no building types selected')
        return 0
    templates = _load_building_templates() if allowed else []
    if allowed is not None:
        covered = {key for _, selectors, _ in templates for key in selectors}
        missing = allowed - covered
        if missing:
            _log(f'builders: no template for {", ".join(sorted(missing))}')
        if not covered & allowed:
            _log('builders: capture the selected buildings in Debug before testing upgrades')
            return 0
        _log(f'builders: selected upgrade filter: {", ".join(sorted(allowed))}')
    if not open_menu(vision):
        _log('Build menu did not open')
        return 0
    tap(*TABS[kind])
    time.sleep(1.2)
    screen = vision.grab()
    reserve = int(cfg.get('AUTO_UPGRADE_KEEP_BUILDERS', 0) or 0) if kind == 'builders' else 0
    if free is None:
        if kind in ('lab', 'pets', 'bb_lab'):
            free = tab_free_count(vision, screen, kind)
        elif kind == 'builders':
            # Read the real counter. Assigning MAX_PER_RUN here assumed three free builders
            # and made the bot tap rows with 0/5 builders, each opening the gem shop.
            free = _free_count(vision, kind, screen)
            if free is not None:
                free = max(0, free - reserve)      # keep N builders for walls
    if not free:
        _log(f'{kind}: nothing free')
        close_menu(vision)
        return 0
    limit = min(free, MAX_PER_RUN)
    if allowed and len(allowed) == 1 and any(allowed & {key for key, _ in children}
                                             for _, _, children in UPGRADE_TREE):
        limit = 1
    tried_y = set()            # rows already opened in this run (some rows animate, e.g. crafting)
    scrolled = 0
    for _scroll in range(MAX_SCROLLS + 4):
        raw_cards = find_cards(screen)
        if allowed is not None:
            raw_cards = [card for card in raw_cards
                         if _match_building_card(screen, card, templates) & allowed]
        affordability = {card: card_affordable(screen, card) for card in raw_cards}
        dbg_cards = screen.copy()
        for c, aff in affordability.items():
            color = (0, 255, 0) if aff else (0, 0, 255)
            cv2.rectangle(dbg_cards, (LIST_X[0], c[0]), (LIST_X[1], c[1]), color, 2)
            cv2.putText(dbg_cards, "OK" if aff else "RED $", (LIST_X[0] + 10, c[0] + 25),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)
        _save_debug(dbg_cards, f"menu_{kind}_s{scrolled}", f"[{kind.upper()}] Found {len(raw_cards)} upgrade cards (Scroll {scrolled})")

        eligible = [card for card in raw_cards if affordability[card]
                    and not card_costs_gems(screen, card)
                    and (scrolled, card[0] // 20) not in tried_y
                    and _signature(screen, card) not in _state['skip_rows']]
        for card in planner.order_cards(cfg, screen, eligible):
            key_y = (scrolled, card[0] // 20)
            tried_y.add(key_y)
            free_before = None if dry_run else _free_count(vision, kind, screen)
            if free_before is not None and free_before <= reserve:
                # The tab's own counter says an upgrade is already running (e.g. the Pet House is
                # busy): every row window would show "House Required" / no green Confirm. Stop the
                # whole pass instead of tapping every row and saving a screenshot per row (23 Nov).
                _log(f'{kind}: no free slots beyond the reserve, ending this cycle')
                close_menu(vision)
                return started
            if _try_card(vision, screen, card, kind, dry_run, free_before):
                started += 1
                if dry_run or started >= limit:
                    close_menu(vision)
                    return started
            # Closing an upgrade window also closes the Build menu: reopen it on the same tab
            # and rescan from the top (the list changes after an upgrade starts).
            if not open_menu(vision):
                return started
            tap(*TABS[kind])
            time.sleep(1.2)
            for _ in range(scrolled):
                swipe(*SCROLL, duration=500)
                time.sleep(0.8)
            screen = vision.grab()
            break
        else:
            if scrolled >= MAX_SCROLLS:
                break
            swipe(*SCROLL, duration=500)
            scrolled += 1
            _log(f'{kind}: scrolling for more rows ({scrolled}/{MAX_SCROLLS})')
            time.sleep(1.0)
            screen = vision.grab()
            continue
    close_menu(vision)
    if not started:
        _log(f'{kind}: no affordable upgrade found')
    _state['_last_started'] = started
    return started


def run_bb(vision, cfg, dry_run=False):
    """Builder Base upgrades (call while on the Builder Base)."""
    total = 0
    if due(cfg, 'bb_builders'):
        free = vision.read_builders_free()
        if free:
            total += run_tab(vision, cfg, 'bb_builders', free, dry_run)
        else:
            _state['next_run']['bb_builders'] = time.time() + INTERVAL_SECONDS
    if due(cfg, 'bb_lab'):
        total += run_tab(vision, cfg, 'bb_lab', None, dry_run)
    return total


def run(vision, cfg, dry_run=False):
    """Run every enabled tab. Builders read their counter from the Build menu tab.

    The home-HUD pill is NOT used any more: HOME_BUILDER_COUNT_REGION points at the water on
    860x732, so read_builders_free() returned None, `if free:` skipped the whole builder pass
    and the bot never upgraded anything despite free builders.
    """
    total = 0
    planner.note_home_screen(cfg, vision)
    if due(cfg, 'builders'):
        total += run_tab(vision, cfg, 'builders', None, dry_run)
    for kind in ('lab', 'pets', 'equipment'):
        if due(cfg, kind):
            total += run_tab(vision, cfg, kind, None if kind != 'equipment' else 1, dry_run)
    return total
