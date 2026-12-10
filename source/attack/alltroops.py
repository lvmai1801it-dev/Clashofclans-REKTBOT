# attack.alltroops - the "AllTroops" strategy: every card in the bar goes in, any army.
#
# Three waves (spec: tanks first, DPS second, heroes last):
#   wave 1  tanks and wall breakers, with the siege machine as the spearhead
#   wave 2  healers, then every other troop / event card
#   wave 3  heroes, then their abilities
# Spells are NEVER used: spell cards are left untouched, hidden spell cards behind the bar's
# scroll arrow are skipped, and nothing is cast at the end of the battle.
#
# All deployment uses one side of the validated ONNX ring per battle.
import math
import os
import random
import time

import cv2
import numpy as np

from adb import swipe
from attack import deploy_zone
from attack.attacklogic import (BASE_CENTRE, BAR_SCROLL_BACK, BAR_SCROLL_LEFT, bar_is_full,
                                deploy_heroes, deploy_siege_if_present, deploy_troop,
                                read_battle_snapshot, retap_heroes, set_attack_runtime_settings,
                                wait, wait_before_retap)
from utils.runtime_paths import resolve_writable_path

# ---------------------------------------------------------------- debug images (runtime/logs/alltroops_debug)
# One folder for everything, auto-pruned to the newest DEBUG_KEEP images: delete the folder to
# clean up. Three pictures per battle:
#   ..._zone.png    the forbidden zone (red tint) + the selected side (green) + grey unused points + base centre
#   ..._classes.png the raw model prediction: red = no-deploy, blue = interface, plain = deployable
#   ..._waves.png   the ring (grey), the selected side (green) and what was actually tapped:
#                   blue rings numbered in deploy order (xN = taps there), coloured per wave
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


def _draw_waves_debug(frame, ring, points, center, wave_points, siege_point=None, used=None, side=None):
    """Grey = the whole ONNX ring, green = the selected side, blue = points actually tapped
    (numbered in deploy order, `xN` = taps on that point), colours = the wave that tapped them."""
    vis = frame.copy()
    for x, y in ring:
        cv2.circle(vis, (int(x), int(y)), 3, (90, 90, 90), -1)
    for x, y in points:
        cv2.circle(vis, (int(x), int(y)), 4, (0, 255, 0), -1)
    cv2.drawMarker(vis, tuple(map(int, center)), _DEBUG_COLORS['th'],
                   cv2.MARKER_CROSS, 26, 2)
    if siege_point is not None:
        sx, sy = int(siege_point[0]), int(siege_point[1])
        cv2.drawMarker(vis, (sx, sy), _DEBUG_COLORS['siege'], cv2.MARKER_TILTED_CROSS, 22, 3)
    y = 48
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
    _put(vis, f'side: {side or "none"} | ring {len(ring)} | side points {len(points)}'
              f' | used {len(used)} | taps {sum(used.values())}', 12, 24, (255, 255, 255))
    return vis

# Tank cards open the attack (siege machines are handled separately, spearhead).
TANK_TABS = {
    'troop_giant', 'troop_golem', 'troop_pekka', 'troop_lava_hound', 'troop_ice_hound',
    'troop_super_giant', 'troop_meteor_golem', 'troop_titan', 'troop_yeti',
}
WALL_TABS = {'troop_wall_breaker', 'troop_super_wall_breaker'}
HEALER_TAB = 'troop_healer'
DEFAULT_TAPS_PER_CARD = 4      # troop-count OCR failed: still drop a few of that card
MAX_TAPS_PER_CARD = 250        # allow dropping large stacks (e.g. 100+ goblins/barbarians/archers)
HERO_RETAP_SECONDS = 5


def _hero_lists(tabs):
    """(main_heroes, duke_heroes) as [{'name': ...}, ...], fixed priority then the rest."""
    priority = ['hero_queen', 'hero_king', 'hero_warden', 'hero_prince', 'hero_rc']
    present = [k for k in tabs.keys() if k.startswith('hero_') and k != 'hero_duke']
    ordered = [h for h in priority if h in present]
    ordered.extend(sorted(h for h in present if h not in ordered))
    return ([{'name': h} for h in ordered],
            [{'name': 'hero_duke'}] if 'hero_duke' in tabs else [])


def _select_side(ring, center, shape, mask):
    """(side, points) for one random side of the ONNX ring; points ordered along that side."""
    cx, cy = center
    sides = {}
    for x, y in dict.fromkeys(ring):
        if x == cx or y == cy or not deploy_zone.is_safe_point((x, y), shape, mask):
            continue
        side = ('N' if y < cy else 'S') + ('W' if x < cx else 'E')
        sides.setdefault(side, []).append((x, y))
    eligible = [(name, sorted(points, key=lambda p: math.atan2(p[1] - cy, p[0] - cx)))
                for name, points in sides.items() if len(points) >= 2]
    return random.choice(eligible) if eligible else (None, [])


def _spread(points, count, lane=None, reverse=False):
    """`count` taps on evenly spaced points of the side, continuing this battle's `lane` cursor.

    Anchors are slot centres, so a single troop lands near the middle of the side and a card
    never starts or ends on the two corners. `lane[0]` moves half a slot on for the next card,
    so successive cards fill the gaps the previous one left instead of stacking on one anchor."""
    if not points or count <= 0:
        return []
    spots = min(len(points), count)
    anchors = _anchors(points, spots, lane[0] if lane else 0.0, reverse)
    if lane is not None:
        lane[0] += len(points) / spots / 2.0
    return [anchors[i % spots] for i in range(count)]


def _anchors(points, spots, phase=0.0, reverse=False):
    """`spots` slot centres spread over the whole side, shifted `phase` points along it."""
    n = len(points)
    step = n / spots
    idx = [int((i + 0.5) * step + phase) % n for i in range(spots)]
    return [points[i] for i in sorted(idx, reverse=reverse)]


def _nearest(ring, target):
    """The ring point nearest `target` (heroes and the siege land here: straight at the core)."""
    return min(ring, key=lambda p: (p[0] - target[0]) ** 2 + (p[1] - target[1]) ** 2)


def _cards(tabs, snapshot, keep):
    """[(name, pos, taps)] for troop/event cards the `keep(name)` filter accepts."""
    out = []
    for name, pos in tabs.items():
        if not (name.startswith('troop_') or name.startswith('event_')):
            continue
        if not keep(name):
            continue
        n = int(snapshot.get(name, 0) or 0)
        if n <= 0:
            n = DEFAULT_TAPS_PER_CARD
        out.append((name, pos, min(n, MAX_TAPS_PER_CARD)))
    return out


def _deploy_hidden_troops(vision, tabs, points, lane=None, reverse=False, log_prefix='ALLTROOPS'):
    """Troops/events only (never spells): cards beyond the bar's right edge, then any visible
    card still showing a count - both on the validated ring and the battle's deploy lane, so
    leftovers cannot bypass it. Returns every point it tapped."""
    tapped = []

    def drop(pos, n):
        pts = _spread(points, n, lane, reverse)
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
                n = min(int(counts.get(name, 0) or 0) or DEFAULT_TAPS_PER_CARD, MAX_TAPS_PER_CARD)
                print(f'[{log_prefix}] {n}x {name.split("_", 1)[1]} from beyond the end of the bar')
                drop(pos, n)
                wait(0.4)
            # cards no picture recognises that still show a count: play only troop-shaped ones
            try:
                from attack.lootmax import find_unknown_cards
                for x, y, n, kind in find_unknown_cards(vision, now, vision.grab()):
                    if kind != 'troop':
                        continue
                    n = min(int(n) or 1, MAX_TAPS_PER_CARD)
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


def run_attack(adb, vision, active_config=None):
    v = vision
    set_attack_runtime_settings(active_config)
    print('=== ALLTROOPS ATTACK START ===')
    tabs = v.detect_tabs()
    snapshot = read_battle_snapshot(v, tabs, prefixes=('troop_', 'event_'), log_prefix='ALLTROOPS')
    th_pos = v.get_townhall_pos() or BASE_CENTRE

    source = []
    frame0 = v.grab()
    ring = deploy_zone.deploy_ring(frame0, center=(int(th_pos[0]), int(th_pos[1])), source_log=source)
    zone_mask = deploy_zone.last_mask()
    stats = deploy_zone.last_stats()
    center = stats.get('mask_center') or stats.get('origin') or th_pos
    note = source[0] if source else 'unknown drop zone'
    side, points = _select_side(ring, center, frame0.shape, zone_mask) if note.startswith('deploy_zone.onnx') else (None, [])
    stamp = time.strftime('%Y%m%d_%H-%M-%S')
    _save_debug(_draw_zone_debug(frame0, zone_mask, ring, center, note, side, points), stamp, 'zone')
    _save_debug(_draw_classes_debug(frame0, deploy_zone.last_classes()), stamp, 'classes')
    print(f'[ALLTROOPS] {note} | side={side} total={len(ring)} selected={len(points)}')
    if not points:
        print('[ALLTROOPS] no valid ONNX side; deployment skipped')
        return 'alltroops'

    lane = [0]                       # slot cursor: every card continues where the last one stopped
    reverse = random.random() < 0.5  # deploy along the side from one end to the other, per battle
    used = {}                        # (x, y) -> taps, in deploy order (for the debug overlay)

    def spread(n):
        pts = _spread(points, n, lane, reverse)
        for p in pts:
            used[p] = used.get(p, 0) + 1
        return pts

    # ------------------------------------------------------------------ wave 1: tanks + wall breakers
    siege_point = _nearest(points, th_pos)
    if deploy_siege_if_present(tabs, siege_point, vision=v, exact=True):
        print(f'[ALLTROOPS] wave 1: siege machine at {siege_point}')
        wait(0.5)
    else:
        siege_point = None
    wave1_pts = []
    tanks = _cards(tabs, snapshot, lambda n: n in TANK_TABS or n in WALL_TABS)
    random.shuffle(tanks)
    for name, pos, n in tanks:
        print(f'[ALLTROOPS] wave 1 (tanks): {n}x {name[6:]}')
        pts = spread(n)
        wave1_pts += pts
        deploy_troop(pos, pts, exact=True)
        wait(random.uniform(0.25, 0.55))
    if tanks:
        wait(random.uniform(0.8, 1.4))

    # ------------------------------------------------------------------ wave 2: healers, then all DPS
    healers = _cards(tabs, snapshot, lambda n: n == HEALER_TAB)
    dps = _cards(tabs, snapshot, lambda n: (n.startswith('troop_') or n.startswith('event_'))
                 and n not in TANK_TABS and n not in WALL_TABS and n != HEALER_TAB)
    random.shuffle(dps)
    wave2_pts = []
    for name, pos, n in healers + dps:
        print(f'[ALLTROOPS] wave 2 (army): {n}x {name.split("_", 1)[1]}')
        pts = spread(n)
        wave2_pts += pts
        deploy_troop(pos, pts, exact=True)
        wait(random.uniform(0.2, 0.45))
    if healers or dps:
        wait(random.uniform(0.8, 1.4))

    # ------------------------------------------------------------------ wave 3: heroes + abilities
    main_heroes, duke_heroes = _hero_lists(tabs)
    wave3_pts = []
    heroes = main_heroes + duke_heroes
    if heroes:
        print('[ALLTROOPS] wave 3 (heroes): ' + ', '.join(h['name'][5:] for h in heroes))
        for point, group in zip(sorted(points, key=lambda p: (p[0] - th_pos[0]) ** 2 + (p[1] - th_pos[1]) ** 2)[:2],
                                [group for group in (main_heroes, duke_heroes) if group]):
            deploy_heroes(tabs, point, group)
            wave3_pts.append(point)
            used[point] = used.get(point, 0) + 1
        wait_before_retap(HERO_RETAP_SECONDS)
        retap_heroes(tabs, heroes)

    wave2_pts += _deploy_hidden_troops(v, tabs, points, lane, reverse)
    _save_debug(_draw_waves_debug(frame0, ring, points, center,
                                  [(f'wave1 tanks ({len(wave1_pts)})', 'wave1', wave1_pts),
                                   (f'wave2 army ({len(wave2_pts)})', 'wave2', wave2_pts),
                                   (f'wave3 heroes ({len(wave3_pts)})', 'wave3', wave3_pts)],
                                  siege_point=siege_point, used=used, side=side), stamp, 'waves')
    order = ', '.join(f'({x},{y})x{n}' for (x, y), n in list(used.items())[:12])
    print(f'[ALLTROOPS] distribution: side={side} ring={len(ring)} side_points={len(points)}'
          f' used={len(used)} taps={sum(used.values())} order=[{order}{", ..." if len(used) > 12 else ""}]')
    print('=== ALLTROOPS DEPLOY DONE (no spells used) ===')
    return 'alltroops'
