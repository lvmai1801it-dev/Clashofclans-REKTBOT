# attack.alltroops - the "AllTroops" strategy: every card in the bar goes in, any army.
#
# Three waves (spec: tanks first, DPS second, heroes last):
#   wave 1  tanks and wall breakers, with the siege machine as the spearhead
#   wave 2  healers, then every other troop / event card
#   wave 3  heroes, then their abilities
# Spells are NEVER used: spell cards are left untouched, hidden spell cards behind the bar's
# scroll arrow are skipped, and nothing is cast at the end of the battle.
#
# All deployment uses a random selection of the validated ONNX ring's sides per battle:
# ATTACK_DIRECTIONS (1..4) picks how many; a card's troop count is split evenly over them and
# spread along each side.
import math
import os
import random
import time

import cv2
import numpy as np

from emulator.adb import swipe
from attack import deploy_zone
from attack.attacklogic import (BASE_CENTRE, BAR_SCROLL_BACK, BAR_SCROLL_LEFT, bar_is_full,
                                deploy_heroes, deploy_siege_if_present, deploy_troop,
                                read_battle_snapshot, retap_heroes, set_attack_runtime_settings,
                                wait, wait_before_retap)
from utils.runtime_paths import resolve_writable_path

# ---------------------------------------------------------------- debug images (runtime/logs/alltroops_debug)
# One folder for everything, auto-pruned to the newest DEBUG_KEEP images: delete the folder to
# clean up. Three pictures per battle:
#   ..._zone.png    the forbidden zone (red tint) + the selected sides (green) + grey unused points + base centre
#   ..._classes.png the raw model prediction: red = no-deploy, blue = interface, plain = deployable
#   ..._waves.png   the ring (grey), the selected sides (green) and what was actually tapped:
#                   blue rings numbered in tap order (xN = taps there), coloured per wave
DEBUG_DIR_NAME = 'logs/alltroops_debug'
DEBUG_KEEP = 30

_DEBUG_COLORS = {
    'zone': (60, 60, 220),
    'siege': (255, 255, 255),
    'wave1': (0, 140, 255),
    'wave2': (255, 220, 0),
    'wave3': (0, 255, 255),
    'th': (255, 0, 255),
}


def _debug_dir():
    """The debug folder, created on demand and pruned to the newest DEBUG_KEEP images."""
    path = resolve_writable_path(DEBUG_DIR_NAME)
    try:
        os.makedirs(path, exist_ok=True)
        files = sorted((os.path.getmtime(os.path.join(path, f)), f)
                       for f in os.listdir(path) if f.endswith('.png'))
        for _mtime, f in files[:-DEBUG_KEEP]:
            try:
                os.remove(os.path.join(path, f))
            except OSError:
                pass
    except OSError:
        pass
    return path


def _save_debug(img, stamp, tag):
    try:
        path = os.path.join(_debug_dir(), f'alltroops_{stamp}_{tag}.png')
        cv2.imwrite(path, img)
        return path
    except OSError as exc:
        print(f'[ALLTROOPS] could not save a debug image: {exc}')
        return None


def _put(vis, text, x, y, color):
    cv2.putText(vis, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2, cv2.LINE_AA)


def _draw_zone_debug(frame, mask, ring, center, note, side, points):
    vis = frame.copy()
    if mask is not None:
        overlay = vis.copy()
        overlay[mask] = _DEBUG_COLORS['zone']
        vis = cv2.addWeighted(overlay, 0.45, vis, 0.55, 0)
    for point in ring:
        cv2.circle(vis, point, 3, (110, 110, 110), -1)
    for point in points:
        cv2.circle(vis, point, 4, (0, 255, 0), -1)
    cv2.drawMarker(vis, tuple(map(int, center)), _DEBUG_COLORS['th'], cv2.MARKER_CROSS, 26, 3)
    _put(vis, f'Side: {side or "none"} | total points: {len(ring)} | selected points: {len(points)}',
         12, 24, (255, 255, 255))
    _put(vis, note, 12, 48, (255, 255, 255))
    return vis


def _draw_classes_debug(frame, cls):
    """The raw model prediction: red = no-deploy, blue = interface, plain = deployable."""
    vis = frame.copy()
    if cls is not None:
        color = np.zeros_like(vis)
        color[cls == 1] = _DEBUG_COLORS['zone']
        color[cls == 2] = (220, 160, 60)
        vis = cv2.addWeighted(color, 0.45, vis, 0.55, 0)
    _put(vis, 'red = no-deploy | blue = interface | plain = deployable', 12, 24, (255, 255, 255))
    return vis


def _draw_waves_debug(frame, ring, sides, center, wave_points, siege_point=None, used=None,
                      headers=()):
    """Grey = the whole ONNX ring, green = the selected sides, blue = points actually tapped
    (numbered in tap order, `xN` = taps on that point), colours = the wave that tapped them."""
    vis = frame.copy()
    for x, y in ring:
        cv2.circle(vis, (int(x), int(y)), 3, (90, 90, 90), -1)
    for _name, points in sides:
        for x, y in points:
            cv2.circle(vis, (int(x), int(y)), 4, (0, 255, 0), -1)
    cv2.drawMarker(vis, tuple(map(int, center)), _DEBUG_COLORS['th'],
                   cv2.MARKER_CROSS, 26, 2)
    if siege_point is not None:
        sx, sy = int(siege_point[0]), int(siege_point[1])
        cv2.drawMarker(vis, (sx, sy), _DEBUG_COLORS['siege'], cv2.MARKER_TILTED_CROSS, 22, 3)
    y = 24
    for line in headers:
        _put(vis, line, 12, y, (255, 255, 255))
        y += 22
    y += 4
    for label, key, pts in wave_points:
        color = _DEBUG_COLORS[key]
        for px, py in pts:
            cv2.circle(vis, (int(px), int(py)), 5, color, -1)
        _put(vis, label, 12, y, color)
        y += 22
    used = used or {}
    for i, ((px, py), n) in enumerate(used.items()):
        dx, dy = px - center[0], py - center[1]
        k = 12 / ((dx * dx + dy * dy) ** 0.5 or 1.0)      # label outward, off the ring
        lx, ly = int(px + dx * k), int(py + dy * k)
        cv2.circle(vis, (int(px), int(py)), 9, (255, 0, 0), 2)
        _put(vis, str(i + 1), lx - 6, ly + 5, (255, 0, 0))
        if n > 1:
            _put(vis, f'x{n}', lx - 6, ly + 26, (255, 0, 0))
    return vis

# Tank cards open the attack (siege machines are handled separately, spearhead).
TANK_TABS = {
    'troop_giant', 'troop_golem', 'troop_pekka', 'troop_lava_hound', 'troop_ice_hound',
    'troop_super_giant', 'troop_meteor_golem', 'troop_titan', 'troop_yeti',
}
WALL_TABS = {'troop_wall_breaker', 'troop_super_wall_breaker'}
HEALER_TAB = 'troop_healer'
DEFAULT_TAPS_PER_CARD = 4      # troop-count OCR failed: still drop a few of that card
MAX_TAPS_PER_CARD = 250        # a read count above this is logged as a suspected OCR misread
HERO_RETAP_SECONDS = 5


def _hero_lists(tabs):
    """(main_heroes, duke_heroes) as [{'name': ...}, ...], fixed priority then the rest."""
    priority = ['hero_queen', 'hero_king', 'hero_warden', 'hero_prince', 'hero_rc']
    present = [k for k in tabs.keys() if k.startswith('hero_') and k != 'hero_duke']
    ordered = [h for h in priority if h in present]
    ordered.extend(sorted(h for h in present if h not in ordered))
    return ([{'name': h} for h in ordered],
            [{'name': 'hero_duke'}] if 'hero_duke' in tabs else [])


def _sides(ring, center, shape, mask):
    """{side: points ordered along that side} for every ring side with >= 2 valid points."""
    cx, cy = center
    sides = {}
    for x, y in dict.fromkeys(ring):
        if x == cx or y == cy or not deploy_zone.is_safe_point((x, y), shape, mask):
            continue
        side = ('N' if y < cy else 'S') + ('W' if x < cx else 'E')
        sides.setdefault(side, []).append((x, y))
    return {name: sorted(points, key=lambda p: math.atan2(p[1] - cy, p[0] - cx))
            for name, points in sides.items() if len(points) >= 2}


def _select_sides(ring, center, shape, mask, count):
    """Up to `count` distinct random sides: [(name, points), ...] ordered along each side."""
    eligible = sorted(_sides(ring, center, shape, mask).items())
    return random.sample(eligible, min(max(1, count), len(eligible)))


def _split(count, sides, offset=0):
    """`count` troops over the `sides` list, at most one apart, extras rotating from `offset`."""
    base, extra = divmod(max(0, count), len(sides))
    return [base + ((i - offset) % len(sides) < extra) for i in range(len(sides))]


def _directions(config):
    """ATTACK_DIRECTIONS clamped to 1..4; a config without the key means 1 (single side)."""
    try:
        return max(1, min(4, int((config or {}).get('ATTACK_DIRECTIONS', 1))))
    except (TypeError, ValueError):
        return 1


def _arc_lengths(points):
    """Cumulative distance along the ordered side points: [0, d1, d1+d2, ...]."""
    out = [0.0]
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        out.append(out[-1] + math.hypot(x2 - x1, y2 - y1))
    return out


def _spread(points, count, lane=None, reverse=False):
    """`count` taps spread by TRUE arc length along the side, continuing the battle's `lane`.

    Anchors sit at the centre of equal-length windows, so one troop lands at the middle of the side
    whatever the lane has done, and no card starts or ends on the two corners. Measuring real
    distance is the point: each window is served by the points it covers, so a dense stretch of
    ONNX points no longer soaks up the taps while a sparse stretch gets none. `lane[0]` moves on
    one card at a time, aiming the next card a quarter window off this one to fill its gaps."""
    if not points or count <= 0:
        return []
    spots = min(len(points), count)
    shift = 0.0 if (lane is None or spots <= 1) else (0.25 if lane[0] % 2 else -0.25)
    anchors = _anchors(points, spots, shift, reverse)
    if lane is not None:
        lane[0] += 1
    return [anchors[i % spots] for i in range(count)]


def _anchors(points, spots, shift=0.0, reverse=False):
    """`spots` anchors at even arc-length windows along the side, each snapped to the nearest
    unused ONNX point; `shift` (fraction of a window) aims the next card off this one's windows.

    Dividing the side by real distance, not by point index, is what stops a dense stretch of ONNX
    points from soaking up the taps: each window is served by the points it actually covers, and
    only when it covers none does the nearest free point win. A centre never leaves [0, total] and
    only ever resolves to an existing point, so no coordinate is invented and nothing wraps onto
    a corner."""
    n = len(points)
    lengths = _arc_lengths(points)
    total = lengths[-1]
    if total <= 0:                       # every point on one spot: fall back to index spacing
        return [points[int((i + 0.5) * n / spots) % n] for i in range(spots)]
    width = total / spots
    centres = sorted((((i + 0.5) + shift) * width for i in range(spots)), reverse=reverse)
    free = list(range(n))
    picked = []
    for centre in centres:
        inside = [k for k in free if abs(lengths[k] - centre) <= width / 2]
        i = min(inside or free, key=lambda k: (abs(lengths[k] - centre), k))
        free.remove(i)
        picked.append(points[i])
    return picked


def _nearest(ring, target):
    """The ring point nearest `target` (heroes and the siege land here: straight at the core)."""
    return min(ring, key=lambda p: (p[0] - target[0]) ** 2 + (p[1] - target[1]) ** 2)


def _troop_taps(name, count):
    """Taps for one troop card: the count actually read, else DEFAULT_TAPS_PER_CARD.

    0 means the reader could not read the card (the game hides empty cards), so it is treated as
    unknown, never as empty. A read count is never trimmed down to MAX_TAPS_PER_CARD: that would
    leave troops behind, so the constant only makes an implausible read loud."""
    n = int(count or 0)
    if n <= 0:
        print(f'[ALLTROOPS] {name.split("_", 1)[1]}: troop count unreadable, '
              f'using {DEFAULT_TAPS_PER_CARD}')
        return DEFAULT_TAPS_PER_CARD
    if n > MAX_TAPS_PER_CARD:
        print(f'[ALLTROOPS] {name.split("_", 1)[1]}: {n} looks like an OCR misread, '
              f'deploying that many anyway')
    return n


def _cards(tabs, snapshot, keep):
    """[(name, pos, taps)] for troop/event cards the `keep(name)` filter accepts."""
    out = []
    for name, pos in tabs.items():
        if not (name.startswith('troop_') or name.startswith('event_')):
            continue
        if not keep(name):
            continue
        out.append((name, pos, _troop_taps(name, snapshot.get(name, 0))))
    return out


def _deploy_hidden_troops(vision, tabs, spread, log_prefix='ALLTROOPS'):
    """Troops/events only (never spells): cards beyond the bar's right edge, then any visible
    card still showing a count - every card goes through the battle's `spread`, so leftovers
    cannot bypass the selected sides. Returns every point it tapped."""
    tapped = []

    def drop(pos, n):
        pts = spread(n)
        tapped.extend(pts)
        deploy_troop(pos, pts, exact=True)

    if bar_is_full(vision, tabs):
        swipe(*BAR_SCROLL_LEFT)
        time.sleep(1.0)
        try:
            now = vision.detect_tabs() or {}
            fresh = {k: p for k, p in now.items() if k not in set(tabs or {})}
            counts = read_battle_snapshot(vision, fresh, prefixes=('troop_', 'event_'), log_prefix=None)
            for name, pos in fresh.items():
                if not name.startswith(('troop_', 'event_', 'hero_')):
                    continue
                n = _troop_taps(name, counts.get(name, 0))
                print(f'[{log_prefix}] {n}x {name.split("_", 1)[1]} from beyond the end of the bar')
                drop(pos, n)
                wait(0.4)
            # cards no picture recognises that still show a count: play only troop-shaped ones
            try:
                from attack.lootmax import find_unknown_cards
                for x, y, n, kind in find_unknown_cards(vision, now, vision.grab()):
                    if kind != 'troop':
                        continue
                    n = int(n) or 1
                    print(f'[{log_prefix}] {n}x card without a picture (x={x}) from beyond the end of the bar')
                    drop((int(x), int(y)), n)
                    wait(0.4)
            except Exception as exc:
                print(f'[{log_prefix}] unknown cards beyond the bar were not checked: {exc.__class__.__name__}: {exc}')
        finally:
            swipe(*BAR_SCROLL_BACK)
            time.sleep(0.8)
            try:
                vision.detect_tabs()              # card positions as the caller knows them
            except Exception:
                pass
    left_tabs = vision.detect_tabs() or {}
    left_counts = read_battle_snapshot(vision, left_tabs, prefixes=('troop_', 'event_'),
                                       log_prefix=None)
    for name, pos in left_tabs.items():
        if name.startswith(('troop_', 'event_')) and left_counts.get(name):
            drop(pos, int(left_counts[name]))
            wait(0.4)
    return tapped


def _wave_tanks(v, tabs, snapshot, points, th_pos, spread, record):
    """Wave 1: the siege machine speared at the core, then tanks and wall breakers. Returns taps."""
    siege_point = _nearest(points, th_pos)
    if deploy_siege_if_present(tabs, siege_point, vision=v, exact=True):
        print(f'[ALLTROOPS] wave 1: siege machine at {siege_point}')
        wait(0.5)
    else:
        siege_point = None
    pts = []
    tanks = _cards(tabs, snapshot, lambda n: n in TANK_TABS or n in WALL_TABS)
    random.shuffle(tanks)
    for name, pos, n in tanks:
        print(f'[ALLTROOPS] wave 1 (tanks): {n}x {name[6:]}')
        taps = spread(n)
        pts += taps
        deploy_troop(pos, taps, exact=True)
        record(taps)
        wait(random.uniform(0.25, 0.55))
    if tanks:
        wait(random.uniform(0.8, 1.4))
    return siege_point, pts


def _wave_army(tabs, snapshot, spread, record):
    """Wave 2: healers first, then every other troop and event card. Returns its taps."""
    healers = _cards(tabs, snapshot, lambda n: n == HEALER_TAB)
    dps = _cards(tabs, snapshot, lambda n: (n.startswith('troop_') or n.startswith('event_'))
                 and n not in TANK_TABS and n not in WALL_TABS and n != HEALER_TAB)
    random.shuffle(dps)
    pts = []
    for name, pos, n in healers + dps:
        print(f'[ALLTROOPS] wave 2 (army): {n}x {name.split("_", 1)[1]}')
        taps = spread(n)
        pts += taps
        deploy_troop(pos, taps, exact=True)
        record(taps)
        wait(random.uniform(0.2, 0.45))
    if healers or dps:
        wait(random.uniform(0.8, 1.4))
    return pts


def _wave_heroes(tabs, points, th_pos, record):
    """Wave 3: heroes on the two selected-side spots nearest the core, then their abilities."""
    main_heroes, duke_heroes = _hero_lists(tabs)
    heroes = main_heroes + duke_heroes
    if not heroes:
        return []
    print('[ALLTROOPS] wave 3 (heroes): ' + ', '.join(h['name'][5:] for h in heroes))
    pts = []
    for point, group in zip(sorted(points, key=lambda p: (p[0] - th_pos[0]) ** 2 + (p[1] - th_pos[1]) ** 2)[:2],
                            [group for group in (main_heroes, duke_heroes) if group]):
        deploy_heroes(tabs, point, group)
        pts.append(point)
        record([point] * len(group))          # one tap per hero in the group
    wait_before_retap(HERO_RETAP_SECONDS)
    retap_heroes(tabs, heroes)
    return pts


NO_TROOPS = 'no_troops'


def run_attack(adb, vision, active_config=None):
    v = vision
    set_attack_runtime_settings(active_config)
    print('=== ALLTROOPS ATTACK START ===')
    tabs = v.detect_tabs() or {}
    if not any(name.startswith(('troop_', 'event_')) for name in tabs):
        return NO_TROOPS
    snapshot = read_battle_snapshot(v, tabs, prefixes=('troop_', 'event_'), log_prefix='ALLTROOPS')
    th_pos = v.get_townhall_pos() or BASE_CENTRE

    source = []
    frame0 = v.grab()
    ring = deploy_zone.deploy_ring(frame0, center=(int(th_pos[0]), int(th_pos[1])), source_log=source)
    zone_mask = deploy_zone.last_mask()
    stats = deploy_zone.last_stats()
    center = stats.get('mask_center') or stats.get('origin') or th_pos
    note = source[0] if source else 'unknown drop zone'
    want = _directions(active_config)
    sides = (_select_sides(ring, center, frame0.shape, zone_mask, want)
             if note.startswith('deploy_zone.onnx') else [])
    side = '+'.join(name for name, _pts in sides) or None
    points = [p for _name, pts in sides for p in pts]
    stamp = time.strftime('%Y%m%d_%H-%M-%S')
    _save_debug(_draw_zone_debug(frame0, zone_mask, ring, center, note, side, points), stamp, 'zone')
    _save_debug(_draw_classes_debug(frame0, deploy_zone.last_classes()), stamp, 'classes')
    print(f'[ALLTROOPS] {note} | directions requested={want} effective={len(sides)}'
          f' sides={side} total={len(ring)} points={len(points)}')
    if not points:
        print('[ALLTROOPS] no valid ONNX side; deployment skipped')
        return 'alltroops'
    if len(sides) < want:
        print(f'[ALLTROOPS] only {len(sides)} of {want} requested sides are valid; using those')

    lanes = {name: [0.0] for name, _pts in sides}   # per-side slot cursor: cards fill the gaps
    reverse = random.random() < 0.5                 # one deploy direction along the sides, per battle
    used = {}                                       # (x, y) -> taps, in tap order (debug overlay)
    per_side = {name: 0 for name, _pts in sides}    # troops planned per side (split of the card)
    planned = []
    extra = [0]                                     # rotates which side gets the leftover troop

    def spread(n):
        """One card's `n` troops: balanced over the selected sides, spread along each side."""
        counts = _split(n, sides, extra[0])
        extra[0] = (extra[0] + 1) % len(sides)
        pts = []
        for (name, side_points), c in zip(sides, counts):
            per_side[name] += max(0, c)
            pts += _spread(side_points, c, lanes[name], reverse)
        planned.extend(pts)
        return pts

    def record(pts):
        for p in pts:
            used[p] = used.get(p, 0) + 1

    # ---------------------------------------------- waves 1-3 in the order AllTroops has always used
    siege_point, wave1_pts = _wave_tanks(v, tabs, snapshot, points, th_pos, spread, record)
    wave2_pts = _wave_army(tabs, snapshot, spread, record)
    wave3_pts = _wave_heroes(tabs, points, th_pos, record)

    hidden_pts = _deploy_hidden_troops(v, tabs, spread)
    wave2_pts += hidden_pts
    record(hidden_pts)
    side_pts = {name: len(pts) for name, pts in sides}
    _save_debug(_draw_waves_debug(
        frame0, ring, sides, center,
        [(f'wave1 tanks ({len(wave1_pts)})', 'wave1', wave1_pts),
         (f'wave2 army ({len(wave2_pts)})', 'wave2', wave2_pts),
         (f'wave3 heroes ({len(wave3_pts)})', 'wave3', wave3_pts)],
        siege_point=siege_point, used=used,
        headers=[f'directions {len(sides)}/{want} | sides {side or "none"} | ring {len(ring)}',
                 f'points/side {side_pts} | troops/side {per_side}',
                 f'planned taps {len(planned)} | taps sent {sum(used.values())} '
                 f'| points tapped {len(used)}']), stamp, 'waves')
    print(f'[ALLTROOPS] distribution: dirs={len(sides)}/{want} sides={side}'
          f' points/side={side_pts} troops/side={per_side}'
          f' taps={sum(used.values())} points_tapped={len(used)}')
    print('=== ALLTROOPS DEPLOY DONE (no spells used) ===')
    return 'alltroops'
