# attack.alltroops - the "AllTroops" strategy: every card in the bar goes in, any army.
#
# Three waves (spec: tanks first, DPS second, heroes last):
#   wave 1  tanks and wall breakers, with the siege machine as the spearhead
#   wave 2  healers, then every other troop / event card
#   wave 3  heroes, then their abilities
# Spells are NEVER used: spell cards are left untouched, hidden spell cards behind the bar's
# scroll arrow are skipped, and nothing is cast at the end of the battle.
#
# Drop points come from attack.deploy_zone: the deploy_zone.onnx model marks the red zone where
# dropping is forbidden; the ring of drop points hugs the OUTSIDE of that zone around the whole
# base, so "everything and the heroes" always has somewhere legal to land. Without the model the
# red-line border / outer edges serve as the ring.
import os
import random
import time

import cv2
import numpy as np

from adb import swipe
from attack import deploy_zone
from attack.attacklogic import (BASE_CENTRE, BAR_SCROLL_BACK, BAR_SCROLL_LEFT, bar_is_full,
                                deploy_heroes, deploy_siege_if_present, deploy_troop, jitter,
                                read_battle_snapshot, retap_heroes, set_attack_runtime_settings,
                                sweep_leftover_troops, wait, wait_before_retap)
from utils.runtime_paths import resolve_writable_path

# ---------------------------------------------------------------- debug images (runtime/logs/alltroops_debug)
# One folder for everything, auto-pruned to the newest DEBUG_KEEP images: delete the folder to
# clean up. Three pictures per battle:
#   ..._zone.png    the forbidden zone (red tint) + the generated drop ring (green) + the TH marker
#   ..._classes.png the raw model prediction: red = no-deploy, blue = interface, plain = deployable
#   ..._waves.png   what was tapped where: orange = wave 1 tanks, cyan = wave 2 army,
#                   yellow = wave 3 heroes, white X = siege machine
DEBUG_DIR_NAME = 'logs/alltroops_debug'
DEBUG_KEEP = 30

_DEBUG_COLORS = {
    'zone': (60, 60, 220),
    'ring': (60, 220, 60),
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


def _draw_zone_debug(frame, mask, ring, th_pos, note, stats=None):
    """Forbidden zone + drop ring + origins + validation counts, for human eyes."""
    vis = frame.copy()
    if mask is not None:
        overlay = vis.copy()
        overlay[mask] = _DEBUG_COLORS['zone']
        vis = cv2.addWeighted(overlay, 0.45, vis, 0.55, 0)
    for x, y in ring:
        cv2.circle(vis, (int(x), int(y)), 4, _DEBUG_COLORS['ring'], -1)
    for label, point, color in (('TH', th_pos, _DEBUG_COLORS['th']),
                                ('origin', (stats or {}).get('origin'), (0, 165, 255)),
                                ('geo centre', (stats or {}).get('mask_center'), (255, 255, 0))):
        if point is not None:
            cv2.drawMarker(vis, (int(point[0]), int(point[1])), color,
                           cv2.MARKER_CROSS, 26, 3 if label == 'TH' else 2)
    _put(vis, 'magenta = TH | orange = ring origin | cyan = geometric centre',
         12, 24, (255, 255, 255))
    _put(vis, f'drop ring: {len(ring)} pts | {note}', 12, 48, (255, 255, 255))
    if stats:
        _put(vis, f"raw {stats.get('raw', 0)} | validated {stats.get('validated', 0)} | "
                  f"rejected {stats.get('rejected', 0)}", 12, 72, (255, 255, 255))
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


def _draw_waves_debug(frame, ring, th_pos, wave_points, siege_point=None, corrected=0):
    """The plan vs the taps: grey = ring anchors (planned), colours = actual jittered taps."""
    vis = frame.copy()
    for x, y in ring:
        cv2.circle(vis, (int(x), int(y)), 3, (90, 90, 90), -1)
    cv2.drawMarker(vis, (int(th_pos[0]), int(th_pos[1])), _DEBUG_COLORS['th'],
                   cv2.MARKER_CROSS, 26, 2)
    if siege_point is not None:
        sx, sy = int(siege_point[0]), int(siege_point[1])
        cv2.drawMarker(vis, (sx, sy), _DEBUG_COLORS['siege'], cv2.MARKER_TILTED_CROSS, 22, 3)
    _put(vis, f'planned = grey anchors | actual taps = colours | jitter corrected: {corrected}',
         12, 24, (255, 255, 255))
    y = 48
    for label, key, pts in wave_points:
        color = _DEBUG_COLORS[key]
        for px, py in pts:
            cv2.circle(vis, (int(px), int(py)), 5, color, -1)
        _put(vis, label, 12, y, color)
        y += 22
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
TROOPS_PER_SPOT = 3            # spread evenly: at most 3 troops per spot around the ring


def _hero_lists(tabs):
    """(main_heroes, duke_heroes) as [{'name': ...}, ...], fixed priority then the rest."""
    priority = ['hero_queen', 'hero_king', 'hero_warden', 'hero_prince', 'hero_rc']
    present = [k for k in tabs.keys() if k.startswith('hero_') and k != 'hero_duke']
    ordered = [h for h in priority if h in present]
    ordered.extend(sorted(h for h in present if h not in ordered))
    return ([{'name': h} for h in ordered],
            [{'name': 'hero_duke'}] if 'hero_duke' in tabs else [])


def _safe_jitter(point, zone_mask=None, shape=None):
    """((x, y), corrected): the jittered tap if safe, else the anchor if safe, else (None, True).
    With no ONNX mask, is_safe_point still checks bounds/margin/UI rectangles."""
    shape = zone_mask.shape if zone_mask is not None else (shape or (732, 860))
    anchor = (int(point[0]), int(point[1]))
    tap = jitter(*anchor)
    if deploy_zone.is_safe_point(tap, shape, zone_mask):
        return tap, False
    if deploy_zone.is_safe_point(anchor, shape, zone_mask):
        return anchor, True
    return None, True


def _spread(ring, count, zone_mask=None, start=None, stats=None, shape=None):
    """Tap coordinates for `count` troops, in EVEN GROUPS on a shared anchor grid.

    Anchors sit on a fixed slot grid (at most 24 slots), so cards with different counts reuse the
    same compatible anchors (4 tanks -> 2 slots, 18 DPS -> 6 slots, same start slot) instead of
    each count spacing its own. Every tap is jitter-checked; invalid anchors are skipped."""
    m = len(ring)
    if not m:
        return []
    n = max(1, int(count))
    spots = min(m, max(1, -(-n // TROOPS_PER_SPOT))) if n > TROOPS_PER_SPOT else min(m, n)
    shares = [n // spots + (1 if i < n % spots else 0) for i in range(spots)]
    step = max(1, m // 24)
    slots = m // step
    start_slot = (random.randrange(m) if start is None else int(start)) // step % slots
    pts = []
    for i, share in enumerate(shares):
        anchor = ring[((start_slot + (i * slots) // spots) % slots) * step]
        for _ in range(share):
            tap, corrected = _safe_jitter(anchor, zone_mask, shape)
            if tap is None:
                continue
            if corrected and stats is not None:
                stats['corrected'] = int(stats.get('corrected', 0)) + 1
            pts.append(tap)
    return pts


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


def _deploy_hidden_troops(vision, tabs, ring, zone_mask=None, start=None, stats=None,
                          log_prefix='ALLTROOPS', shape=None):
    """Troops/events only (never spells): cards beyond the bar's right edge, then any visible
    card still showing a count - both on the validated ring, so leftovers cannot bypass it."""
    if bar_is_full(vision, tabs):
        swipe(*BAR_SCROLL_LEFT)
        time.sleep(1.0)
        try:
            now = vision.detect_tabs() or {}
            fresh = {k: p for k, p in now.items() if k not in set(tabs or {})}
            counts = read_battle_snapshot(vision, fresh, prefixes=('troop_', 'event_'), log_prefix=None)
            for name, pos in fresh.items():
                if name.startswith(('spell_', 'siege_')):
                    continue
                n = min(int(counts.get(name, 0) or 0) or DEFAULT_TAPS_PER_CARD, MAX_TAPS_PER_CARD)
                print(f'[{log_prefix}] {n}x {name.split("_", 1)[1]} from beyond the end of the bar')
                deploy_troop(pos, _spread(ring, n, zone_mask, start, stats, shape))
                wait(0.4)
            # cards no picture recognises that still show a count: play only troop-shaped ones
            try:
                from attack.lootmax import find_unknown_cards
                for x, y, n, kind in find_unknown_cards(vision, now, vision.grab()):
                    if kind != 'troop':
                        continue
                    n = min(int(n) or 1, MAX_TAPS_PER_CARD)
                    print(f'[{log_prefix}] {n}x card without a picture (x={x}) from beyond the end of the bar')
                    deploy_troop((int(x), int(y)), _spread(ring, n, zone_mask, start, stats, shape))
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
            deploy_troop(pos, _spread(ring, int(left_counts[name]), zone_mask, start, stats, shape))
            wait(0.4)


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
    ready, why = deploy_zone.onnx_ready()
    print(f'[ALLTROOPS] drop zone: {source[0] if source else "outer edges"}'
          + (f" | raw {stats.get('raw', 0)} validated {stats.get('validated', 0)}"
             f" rejected {stats.get('rejected', 0)}" if stats else '')
          + ('' if ready else f' (model not used: {why})'))
    if not ring:
        print('[ALLTROOPS] no validated drop point, deployment skipped')
        return 'alltroops'
    # one shared ring offset for every card, so groups stay coordinated across the three waves
    start = random.randrange(len(ring))
    jitter_stats = {'corrected': 0}

    # debug images: the zone + ring and the raw model prediction (one folder, auto-pruned)
    stamp = time.strftime('%Y%m%d_%H-%M-%S')
    _save_debug(_draw_zone_debug(frame0, zone_mask, ring, th_pos, source[0] if source else '?', stats),
                stamp, 'zone')
    _save_debug(_draw_classes_debug(frame0, deploy_zone.last_classes()), stamp, 'classes')
    print(f'[ALLTROOPS] debug images -> {DEBUG_DIR_NAME} (newest {DEBUG_KEEP} kept)')

    # ------------------------------------------------------------------ wave 1: tanks + wall breakers
    siege_point = None
    candidate = _nearest(ring, th_pos)
    siege_tap, siege_corrected = _safe_jitter(candidate, zone_mask, frame0.shape)
    if siege_tap is not None and deploy_siege_if_present(tabs, siege_tap, vision=v):
        jitter_stats['corrected'] += int(siege_corrected)
        siege_point = siege_tap
        print(f'[ALLTROOPS] wave 1: siege machine at {siege_tap} (planned anchor {candidate})')
        wait(0.5)
    wave1_pts = []
    tanks = _cards(tabs, snapshot, lambda n: n in TANK_TABS or n in WALL_TABS)
    random.shuffle(tanks)
    for name, pos, n in tanks:
        print(f'[ALLTROOPS] wave 1 (tanks): {n}x {name[6:]}')
        pts = _spread(ring, n, zone_mask, start, jitter_stats, frame0.shape)
        wave1_pts += pts
        deploy_troop(pos, pts)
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
        pts = _spread(ring, n, zone_mask, start, jitter_stats, frame0.shape)
        wave2_pts += pts
        deploy_troop(pos, pts)
        wait(random.uniform(0.2, 0.45))
    if healers or dps:
        wait(random.uniform(0.8, 1.4))

    # ------------------------------------------------------------------ wave 3: heroes + abilities
    main_heroes, duke_heroes = _hero_lists(tabs)
    wave3_pts = []
    if main_heroes:
        hero_point = _nearest(ring, th_pos)
        print(f'[ALLTROOPS] wave 3 (heroes): '
              + ', '.join(h['name'][5:] for h in main_heroes + duke_heroes))
        hero_tap, hero_corrected = _safe_jitter(hero_point, zone_mask, frame0.shape)
        if hero_tap is not None:
            jitter_stats['corrected'] += int(hero_corrected)
            deploy_heroes(tabs, hero_tap, main_heroes)
            wave3_pts.append(hero_tap)
        if duke_heroes:
            second = min((p for p in ring if p != hero_point),
                         key=lambda p: (p[0] - th_pos[0]) ** 2 + (p[1] - th_pos[1]) ** 2,
                         default=hero_point)
            duke_tap, duke_corrected = _safe_jitter(second, zone_mask, frame0.shape)
            if duke_tap is not None:
                jitter_stats['corrected'] += int(duke_corrected)
                deploy_heroes(tabs, duke_tap, duke_heroes)
                wave3_pts.append(duke_tap)
        wait_before_retap(HERO_RETAP_SECONDS)
        retap_heroes(tabs, main_heroes + duke_heroes)

    # ------------------------------------------------------------------ leftovers: validated ring, then shared sweep
    _deploy_hidden_troops(v, tabs, ring, zone_mask, start, jitter_stats, shape=frame0.shape)
    sweep_leftover_troops(v)          # troop_/event_ cards only - spells stay untouched

    # debug image: planned anchors vs the taps actually sent (after jitter correction)
    _save_debug(_draw_waves_debug(frame0, ring, th_pos,
                                  [(f'wave1 tanks ({len(wave1_pts)})', 'wave1', wave1_pts),
                                   (f'wave2 army ({len(wave2_pts)})', 'wave2', wave2_pts),
                                   (f'wave3 heroes ({len(wave3_pts)})', 'wave3', wave3_pts)],
                                  siege_point=siege_point,
                                  corrected=jitter_stats['corrected']), stamp, 'waves')
    print('=== ALLTROOPS DEPLOY DONE (no spells used) ===')
    return 'alltroops'
