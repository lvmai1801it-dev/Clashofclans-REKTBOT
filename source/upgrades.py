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
import os
import time

import cv2
import numpy as np

from pathlib import Path
from adb import swipe, tap
from smart import planner
from utils.runtime_paths import resolve_resource_path, resolve_writable_path

BUILD_BUTTON = (1495, 800)
MENU_CLOSE = (1572, 28)
TABS = {'builders': (1222, 850), 'lab': (1330, 850), 'equipment': (1440, 850), 'pets': (1547, 850),
        # Builder Base menu: two tabs only (Buildings & Heroes incl. walls, Star Laboratory)
        'bb_builders': (1275, 850), 'bb_lab': (1493, 850)}
COUNTER_BOX = 45                     # half width of the "free/total" counter under each tab icon
COUNTER_Y = (846, 880)
LIST_X = (1175, 1598)
LIST_Y = (60, 800)
CARD_PROBE_X = 1183                  # left edge inside the cards: brown = upgradable, green = running
MIN_CARD_HEIGHT = 40
COST_X = (1400, 1570)
SAFE_TAP = (1544, 578)              # empty ground: deselects a building
RED_PIXELS_UNAFFORDABLE = 25
WINDOW_CLOSE_REGION = (1240, 0, 1480, 130)   # home windows: X ~(1413,70); Builder Base windows: ~(1300,35)
CONFIRM_REGION = (950, 700, 1460, 860)
SCROLL = (1385, 700, 1385, 380)
MAX_SCROLLS = 10                # storages/traps sit deep in the list; walls.py scrolls 8 for the same list
MAX_PER_RUN = 3
INTERVAL_SECONDS = 1800

_state = {'next_run': {}, 'skip_rows': set()}

# Build-menu rows are filtered by building type (AUTO_UPGRADE_TYPES). The category comes from
# the OCR'd window title ("Upgrade Archer Tower to Level N?"), so only English game names work.
# KEYWORDS ARE CHECKED IN ORDER - first hit wins: 'bomb tower' must reach defense before 'bomb'
# reaches trap, 'gold mine' must not reach trap via 'air mine', and so on. Unknown = 'other'.
CATEGORY_KEYWORDS = {
    'hero': ('barbarian king', 'archer queen', 'grand warden', 'royal champion',
             'minion prince', 'duke', 'king altar', 'queen altar', 'warden altar',
             'champion altar', 'prince altar', 'altar'),
    'wall': ('wall',),
    'defense': ('cannon', 'archer tower', 'mortar', 'air defense', 'wizard tower',
                'air sweeper', 'tesla', 'bomb tower', 'x-bow', 'x bow', 'xbow',
                'inferno tower', 'eagle artillery', 'scattershot', 'tower',
                'ricochet', 'multi-gear', 'flask', 'monolith', 'doomsphere',
                'wise guardian', 'star deleter', 'spirit fox', 'blast bow',
                'rocket artillery', 'spike thrower'),
    'trap': ('bomb', 'trap', 'air mine', 'mine sweeper'),
    'resource': ('gold mine', 'gold storage', 'elixir collector', 'elixir storage',
                 'dark elixir drill', 'dark elixir storage', 'collector'),
    'army': ('army camp', 'barracks', 'dark barracks', 'laboratory',
             'spell factory', 'clan castle', 'workshop', 'blacksmith',
             'pet house', 'forge'),
}
TITLE_OCR_REGION = (180, 40, 900, 200)   # "Upgrade <name> to Level N?" top-left/center banner

# The upgrade picker tree: (category key, label, [(item key, label), ...]).
# Item keys are phrases the window-title OCR must contain; categories also work as picked keys
# (picking a parent allows the whole group). Order matters: defense comes before trap so
# 'bomb tower' is a defense before plain 'bomb' is a trap.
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
        ('minion prince', 'Minion Prince'), ('duke', 'Dragon Duke'),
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
    ('other', 'Other', [
        ('town hall', 'Town Hall'), ('builder', "Builder's Hut"),
    ]),
]

_ALL_TREE_KEYS = {k for k, _l, _kids in UPGRADE_TREE} | {ck for _k, _l, kids in UPGRADE_TREE for ck, _cl in kids}


def _allowed_types(cfg):
    """Set of picked keys (categories and/or single buildings) the bot may upgrade, or None when
    everything is allowed."""
    raw = str(cfg.get('AUTO_UPGRADE_TYPES', '') or '').strip().lower()
    if not raw:
        return None
    keys = {k.strip() for k in raw.split(',') if k.strip()}
    unknown = keys - _ALL_TREE_KEYS
    if unknown:
        print(f'[UPGRADE] unknown upgrade types ignored: {sorted(unknown)}')
    keys &= _ALL_TREE_KEYS
    return keys or None


def _ocr_attempts(crop_bgr):
    """OCR one crop several ways (scales / thresholds / psms) and return the combined lowercase
    text. Game fonts are stylised, so single-shot Tesseract often misses the name; the union of
    attempts maximises the chance a keyword shows up."""
    import pytesseract
    gray = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2GRAY)
    texts = []
    for scale in (2, 3):
        big = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        variants = [big, cv2.threshold(big, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]]
        for v in variants:
            for psm in (6, 7):
                try:
                    txt = pytesseract.image_to_string(v, lang='eng', config=f'--psm {psm}').lower()
                    texts.append(' '.join(txt.split()))
                except Exception:
                    pass
    return ' '.join(t for t in texts if t)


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


def _row_match(vision, window, screen=None, card=None):
    """(category, building_key, ocr_text) of an upgrade row. Two sources of text, because the
    window banner font is stylised and often unreadable: the window title band AND the row's own
    name strip in the Build menu list (plain white text, far easier for Tesseract).
    (None, None, '') when nothing could be read - the caller then does not filter the row."""
    text = ''
    try:
        x1, y1, x2, y2 = TITLE_OCR_REGION
        text = _ocr_attempts(window[y1:y2, x1:x2])
    except Exception as exc:
        print(f'[UPGRADE] window title OCR failed: {exc.__class__.__name__}: {exc}')
    if screen is not None and card is not None:
        try:
            ry1, ry2 = card
            crop = screen[ry1 + 4:ry2 - 4, 1225:1520]
            if crop.size:
                text += ' ' + _ocr_attempts(crop)
        except Exception:
            pass
    text = ' '.join(text.split())

    # Build annotated debug image
    dbg = window.copy()
    x1, y1, x2, y2 = TITLE_OCR_REGION
    cv2.rectangle(dbg, (x1, y1), (x2, y2), (255, 255, 0), 2)
    if screen is not None and card is not None:
        cv2.rectangle(dbg, (1225, card[0]), (1520, card[1]), (0, 255, 255), 2)

    if not text:
        _save_debug(dbg, "ocr_empty", "OCR: [NO TEXT DETECTED]")
        return None, None, ''

    for cat, _label, children in UPGRADE_TREE:
        for ckey, _clabel in children:
            if ckey in text:
                _save_debug(dbg, f"ocr_{cat}_{ckey.replace(' ', '_')}", f"OCR: '{text}' -> Category: {cat}, Key: {ckey}")
                return cat, ckey, text
    for cat, words in CATEGORY_KEYWORDS.items():
        if any(w in text for w in words):
            _save_debug(dbg, f"ocr_{cat}", f"OCR: '{text}' -> Category: {cat}")
            return cat, None, text

    _save_debug(dbg, "ocr_other", f"OCR: '{text}' -> Other (not in catalog)")
    return 'other', None, text


def _card_matches_allowed(screen, card, allowed):
    """Pre-filter cards directly from the menu before tapping/opening popup windows.
    Returns (is_allowed, matched_name, ocr_text)."""
    if allowed is None:
        return True, None, ''
    ry1, ry2 = card
    crop = screen[ry1 + 4:ry2 - 4, 1225:1520]
    txt = _ocr_attempts(crop)
    if not txt:
        return True, None, ''  # fallback: if unreadable on menu, allow tap to read inside popup
    for cat, _label, children in UPGRADE_TREE:
        for ckey, _clabel in children:
            if ckey in txt:
                return (cat in allowed or ckey in allowed), ckey, txt
    for cat, words in CATEGORY_KEYWORDS.items():
        if any(w in txt for w in words):
            return (cat in allowed), cat, txt
    return ('other' in allowed), 'other', txt


def _log(msg):
    print(f'[UPGRADE] {msg}')


def due(cfg, kind):
    key = {'builders': 'AUTO_UPGRADE_BUILDINGS', 'lab': 'AUTO_UPGRADE_LAB',
           'equipment': 'AUTO_UPGRADE_EQUIPMENT', 'pets': 'AUTO_UPGRADE_PETS',
           'bb_builders': 'BB_AUTO_UPGRADE', 'bb_lab': 'BB_AUTO_LAB'}[kind]
    return bool(cfg.get(key, False)) and time.time() >= _state['next_run'].get(kind, 0.0)


def _menu_open(vision):
    return vision.match_template_region((1540, 5, 1600, 55), 'upgrade_menu_close', 0.8) is not None


def open_menu(vision):
    if not _menu_open(vision):
        tap(*BUILD_BUTTON)
        # FIX: a fixed 1.5 s wait was too short on MEmu ("Build menu did not open" with the menu
        # opening a moment later). Poll for up to 4.5 s.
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
        os.makedirs('logs', exist_ok=True)
        big = cv2.resize(crop, None, fx=4, fy=4, interpolation=cv2.INTER_NEAREST)
        cv2.imwrite(os.path.join('logs', f"counter_{kind}_{time.strftime('%H-%M-%S')}.png"), big)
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
            p = os.path.join(str(base), f'digit_{d}_4x.png')
            if os.path.exists(p):
                img = cv2.imread(p, cv2.IMREAD_GRAYSCALE)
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
    """[(y1, y2), ...] of upgradable rows (brown cards, not the green in-progress rows)."""
    y1, y2 = LIST_Y
    col = screen[y1:y2, CARD_PROBE_X].astype(int)
    cards, start = [], None
    for i, (b, g, r) in enumerate(col):
        is_card = r > 100 and r > b + 25 and not (g > r + 30 and g > b + 30)
        if is_card and start is None:
            start = i
        elif not is_card and start is not None:
            if i - start >= MIN_CARD_HEIGHT:
                cards.append((y1 + start, y1 + i))
            start = None
    if start is not None and y2 - y1 - start >= MIN_CARD_HEIGHT:
        cards.append((y1 + start, y2))
    return cards


def card_affordable(screen, card):
    y1, y2 = card
    roi = screen[y1 + (y2 - y1) // 3:y2, COST_X[0]:COST_X[1]].astype(int)
    b, g, r = roi[..., 0], roi[..., 1], roi[..., 2]
    red = (r > 200) & (g < 140) & (b < 140)
    return int(red.sum()) < RED_PIXELS_UNAFFORDABLE


def _signature(screen, card):
    y1, y2 = card
    small = cv2.resize(cv2.cvtColor(screen[y1:y2, 1240:1460], cv2.COLOR_BGR2GRAY), (32, 8))
    return small.tobytes()


GREEN_BUTTON_REGION = (100, 330, 1500, 900)


def _green_button(screen):
    """Purchase button of an upgrade window without a "Confirm" label (Builder Base windows): a
    solid green button holding white digits and a gold or elixir icon. Grass, "Select" and
    "Defense Overview" buttons have no resource icon and are ignored. Returns (x, y) or None."""
    x1, y1, x2, y2 = GREEN_BUTTON_REGION
    hsv_all = cv2.cvtColor(screen, cv2.COLOR_BGR2HSV)
    hsv = hsv_all[y1:y2, x1:x2]
    mask = cv2.inRange(hsv, np.array([35, 110, 110]), np.array([85, 255, 255]))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((11, 11), np.uint8))
    n, _labels, stats, _c = cv2.connectedComponentsWithStats(mask)
    best = None
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if not (120 <= w <= 520 and 45 <= h <= 140 and area >= 0.45 * w * h):
            continue
        box = hsv_all[y1 + y:y1 + y + h, x1 + x:x1 + x + w]
        H, S, V = box[..., 0], box[..., 1], box[..., 2]
        white = float(((S < 50) & (V > 215)).mean())
        icon = float((((H >= 125) & (H <= 165) & (S > 80) & (V > 80)) |
                      ((H >= 18) & (H <= 32) & (S > 150) & (V > 170))).mean())
        if white < 0.03 or icon < 0.015:
            continue
        if best is None or area > best[0]:
            best = (area, x1 + x + w // 2, y1 + y + h // 2, w, h)
    if not best:
        return None
    _area, cx, cy, w, h = best
    cost = screen[cy - h // 2:cy + h // 2, cx - w // 2:cx + w // 2].astype(int)
    red = ((cost[..., 2] > 200) & (cost[..., 1] < 140) & (cost[..., 0] < 140)).sum()
    return None if red >= RED_PIXELS_UNAFFORDABLE else (cx, cy)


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


CRAFTED_REGION = (750, 140, 1460, 860)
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
            return
        tap(*x)
        time.sleep(0.8)


def _save(screen, tag):
    return _save_debug(screen, tag)


def _free_count(vision, kind, screen=None):
    """Free builders / lab / pet slots for the success check (None when unreadable)."""
    if kind in ('builders', 'bb_builders'):
        return vision.read_builders_free(screen)
    if kind in ('lab', 'pets', 'bb_lab'):
        return tab_free_count(vision, screen if screen is not None else vision.grab(), kind)
    return None


def _try_card(vision, screen, card, kind, dry_run, free_before=None, allowed=None):
    sig = _signature(screen, card)
    if sig in _state['skip_rows']:
        return False
    y1, y2 = card
    tap((LIST_X[0] + LIST_X[1]) // 2, (y1 + y2) // 2)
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

    if allowed is not None:
        cat, bkey, ocr_text = _row_match(vision, window, screen, card)
        if cat is not None and cat not in allowed and bkey not in allowed:
            _state['skip_rows'].add(sig)
            what = bkey if bkey else f'{cat} upgrade'
            _log(f"{kind}: '{ocr_text[:44]}' ({what}) - not in the chosen types, skip")
            _state['filter_saves'] = _state.get('filter_saves', 0) + 1
            _save_debug(window, f"filter_skip_{kind}", f"[{kind}] Filtered out: '{what}' (allowed: {sorted(allowed)})")
            _close_window(vision)
            return False
    else:
        # Run OCR even when all allowed to log and debug
        _row_match(vision, window, screen, card)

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
    if vision.match_template_region(WINDOW_CLOSE_REGION, 'upgrade_window_close', 0.55):
        # Still open: a follow-up (gems / not enough resources). Never buy with gems.
        _log(f'{kind}: confirm did not go through, popup still open')
        _save_debug(after, f"stuck_{kind}", f"[{kind}] Confirm blocked (gem purchase / resource shortage)")
        _close_window(vision)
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
        if now is not None and now >= free_before:
            _state['skip_rows'].add(sig)
            _log(f'{kind}: counter did not drop ({free_before} -> {now}), upgrade not started')
            _save_debug(window, f"nodrop_{kind}", f"[{kind}] Slot counter did not decrease ({free_before} -> {now})")
            return False
    _log(f'{kind}: upgrade started')
    _save_debug(after, f"success_{kind}", f"[{kind}] Upgrade started successfully!")
    return True


def run_tab(vision, cfg, kind, free=None, dry_run=False):
    """Start up to `free` upgrades from one tab. Returns how many were started."""
    _state['next_run'][kind] = time.time() + planner.interval(cfg, INTERVAL_SECONDS)
    if not open_menu(vision):
        _log('Build menu did not open')
        return 0
    tap(*TABS[kind])
    time.sleep(1.2)
    screen = vision.grab()
    if free is None:
        free = tab_free_count(vision, screen, kind) if kind in ('lab', 'pets', 'bb_lab') else MAX_PER_RUN
    if not free:
        _log(f'{kind}: nothing free')
        close_menu(vision)
        return 0
    started = 0
    allowed = _allowed_types(cfg) if kind == 'builders' else None
    if allowed is not None:
        print(f'[UPGRADE] {kind}: only upgrading types: {sorted(allowed)}')
        _state['filter_saves'] = 0
    tried_y = set()            # rows already opened in this run (some rows animate, e.g. crafting)
    scrolled = 0
    for _scroll in range(MAX_SCROLLS + 4):
        raw_cards = find_cards(screen)
        dbg_cards = screen.copy()
        for c in raw_cards:
            aff = card_affordable(screen, c)
            color = (0, 255, 0) if aff else (0, 0, 255)
            cv2.rectangle(dbg_cards, (LIST_X[0], c[0]), (LIST_X[1], c[1]), color, 2)
            cv2.putText(dbg_cards, "OK" if aff else "RED $", (LIST_X[0] + 10, c[0] + 25),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)
        _save_debug(dbg_cards, f"menu_{kind}_s{scrolled}", f"[{kind.upper()}] Found {len(raw_cards)} upgrade cards (Scroll {scrolled})")

        for card in planner.order_cards(cfg, screen, raw_cards):
            key_y = (scrolled, card[0] // 20)
            if (not card_affordable(screen, card) or key_y in tried_y
                    or _signature(screen, card) in _state['skip_rows']):
                continue
            if allowed is not None:
                is_match, item_name, ocr_name = _card_matches_allowed(screen, card, allowed)
                if not is_match:
                    _state['skip_rows'].add(_signature(screen, card))
                    _log(f"{kind}: card '{ocr_name[:24]}' ({item_name}) not in allowed types, skipping tap")
                    continue
            tried_y.add(key_y)
            free_before = None if dry_run else _free_count(vision, kind, screen)
            if free_before == 0:
                # The tab's own counter says an upgrade is already running (e.g. the Pet House is
                # busy): every row window would show "House Required" / no green Confirm. Stop the
                # whole pass instead of tapping every row and saving a screenshot per row (23 Nov).
                _log(f'{kind}: an upgrade is already running (0 free), skipping this cycle')
                close_menu(vision)
                return started
            if _try_card(vision, screen, card, kind, dry_run, free_before, allowed):
                started += 1
                if dry_run or started >= min(free, MAX_PER_RUN):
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
    """Run every enabled tab. Builders use the home-screen free-builder counter."""
    total = 0
    planner.note_home_screen(cfg, vision)
    if due(cfg, 'builders'):
        free = vision.read_builders_free()
        reserve = int(cfg.get('AUTO_UPGRADE_KEEP_BUILDERS', 0) or 0)
        free = None if free is None else max(0, free - reserve)
        if free:
            total += run_tab(vision, cfg, 'builders', free, dry_run)
        else:
            _state['next_run']['builders'] = time.time() + planner.interval(cfg, INTERVAL_SECONDS)
    for kind in ('lab', 'pets', 'equipment'):
        if due(cfg, kind):
            total += run_tab(vision, cfg, kind, None if kind != 'equipment' else 1, dry_run)
    return total
