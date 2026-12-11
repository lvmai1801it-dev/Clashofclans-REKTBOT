# attack.alltroops - the "AllTroops" strategy: every card in the bar goes in, any army.
#
# Three waves (spec: tanks first, DPS second, heroes last):
#   wave 1  tanks and wall breakers, with the siege machine as the spearhead
#   wave 2  healers, then every other troop / event card
#   wave 3  heroes, then their abilities
# Cast the visible Rage stack after troops and heroes, before waiting on hero abilities.
#
# All deployment uses a random selection of the validated ONNX ring's sides per battle:
# ATTACK_DIRECTIONS (1..4) picks how many; a card's troop count is split evenly over them and
# spread along each side.
import math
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
from core import debug_log, fixed_points as fp
from utils.runtime_paths import resolve_writable_path

_DEBUG_COLORS = {
    'zone': (60, 60, 220),
    'siege': (255, 255, 255),
    'wave1': (0, 140, 255),
    'wave2': (255, 220, 0),
    'wave3': (0, 255, 255),
    'th': (255, 0, 255),
}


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


def _rage_after_troops(vision, initial_tabs, sides, drops, target, count_hint=None):
    if not drops or 'spell_rage' not in initial_tabs or not vision.is_in_battle():
        return False
    frame = vision.grab()
    if frame is None or vision.match_template(frame, 'pick_battle_reward', 0.87,
                                               region=fp.PICK_BATTLE_REWARD_REGION):
        return False
    tab = (vision.detect_tabs(frame) or {}).get('spell_rage')
    if not tab or not _lit_card(frame, tab):
        return False
    count = count_hint if isinstance(count_hint, int) and 1 <= count_hint <= 15 else vision.read_troop_count(tab, frame)
    if not isinstance(count, int) or not 1 <= count <= 15:
        return False

    # Form one row per occupied side, slightly ahead of the deployed troops.
    deployed = set(drops)
    fronts = []
    for _name, side in sides:
        hits = [p for p in side if p in deployed]
        if hits:
            fronts.append(hits if len(hits) > 1 else side)
    if not fronts:
        return False
    cast = []
    for front, quantity in zip(fronts, _split(count, fronts)):
        a, b = front[0], front[-1]
        for i in range(quantity):
            fraction = (i + 0.5) / quantity
            point = tuple(round(0.66 * (a[j] + (b[j] - a[j]) * fraction) + 0.34 * target[j])
                          for j in (0, 1))
            if point not in cast and deploy_zone.is_safe_point(point, frame.shape):
                cast.append(point)
    if not cast:
        return False
    deploy_troop(tab, cast, exact=True)
    print(f'[ALLTROOPS] Rage after troops and heroes: {len(cast)}/{count} sent in line at {cast}')
    return True


def _lit_card(frame, point):
    x, y = map(int, point)
    icon = frame[y - 12:y + 12, x - 14:x + 14]
    if not icon.size:
        return False
    sat = cv2.cvtColor(icon, cv2.COLOR_BGR2HSV)[..., 1]
    return np.count_nonzero(sat >= 45) >= sat.size * 0.17


def _wave_heroes(tabs, points, th_pos, record):
    """Wave 3: deploy heroes on the selected-side spots nearest the core."""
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
    return pts


def capture_reward_evidence(frame, label):
    if getattr(frame, 'shape', ())[:2] != (732, 860):
        return
    path = resolve_writable_path(f'logs/event-evidence/{time.time_ns()}-{label}.png')
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if cv2.imwrite(str(path), frame):
            print(f'[ALLTROOPS] Saved reward evidence: {path.name}')
    except (OSError, cv2.error) as exc:
        print(f'[ALLTROOPS] Could not save reward evidence: {type(exc).__name__}')


def _reward_card(vision, frame, key):
    if frame is None or frame.shape[:2] != (732, 860):
        return None
    if vision.match_template(frame, 'pick_battle_reward', 0.87, region=fp.PICK_BATTLE_REWARD_REGION):
        return None
    point = (vision.detect_tabs(frame) or {}).get(key)
    count = vision.read_troop_count(point, frame) if point else None
    # Do not turn an empty, flashing or misread tile into guessed taps.
    return (point, count) if isinstance(count, int) and 1 <= count <= 60 else None


def _event_flanks(main_sides, eligible):
    # Prioritize a free side next to the primary attack.
    if not main_sides:
        return ()
    primary = main_sides[0][0]
    adjacent = [side for side in ('NE', 'SE', 'SW', 'NW') if
                (side[0] == primary[0]) != (side[1] == primary[1])
                and all(side != name for name, _ in main_sides)]
    return tuple(sorted(adjacent, key=lambda side: -len(eligible.get(side, ()))))


def deploy_reward_troop(vision, kind):
    """Deploy just the newly claimed reinforcement after the reward overlay closes."""
    flanks = getattr(vision, 'event_flanks', ())
    if not flanks:
        print(f'[ALLTROOPS] reward {kind}: no separate flank planned, not deployed')
        return False
    key = 'event_yeti' if kind == 'frost_yeti' else f'event_{kind}'
    if key not in vision.tab_templates:
        print(f'[ALLTROOPS] reward {kind}: no verified troop-bar template, not deployed')
        wait(0.65)  # New tile can flash white immediately after the claim.
        capture_reward_evidence(vision.grab(), f'{kind}-missing-tab')
        return False
    for _ in range(4):
        frame = vision.grab()
        card = _reward_card(vision, frame, key)
        if card is not None:
            break
        wait(0.45)
    else:
        print(f'[ALLTROOPS] reward {kind}: no readable troop count, not deployed')
        capture_reward_evidence(frame, f'{kind}-unreadable-count')
        return False

    # Destruction can make the fresh ring cut across walls. Keep the original outer
    # positions and use the new ONNX mask only to revalidate them, never move them inward.
    mask = deploy_zone.forbidden_mask(frame)
    if mask is None:
        print(f'[ALLTROOPS] reward {kind}: no fresh ONNX mask, not deployed')
        return False
    sides = {name: [p for p in points if deploy_zone.is_safe_point(p, frame.shape, mask)]
             for name, points in vision.event_ring.items()}
    sides = {name: points for name, points in sides.items() if len(points) >= 2}
    flank = next((name for name in flanks if name in sides), None)
    if flank is None:
        print(f'[ALLTROOPS] reward {kind}: no valid points on planned flanks {flanks}, not deployed')
        capture_reward_evidence(frame, f'{kind}-no-valid-flank')
        return False
    if not vision.is_in_battle():
        print(f'[ALLTROOPS] reward {kind}: could not confirm battle screen, not deployed')
        return False
    # Re-check after inference in case a new popup opened or the tile changed.
    live = _reward_card(vision, vision.grab(), key)
    if live is None:
        print(f'[ALLTROOPS] reward {kind}: card changed before deployment, not deployed')
        return False
    tab, remaining = live
    count = min(card[1], remaining)
    taps = _spread(sides[flank], count)
    deploy_troop(tab, taps, exact=True)
    print(f'[ALLTROOPS] reward deployment: {count}x {kind} flank={flank} taps={taps}')
    # A visually active card after the first batch can mean some taps hit the red zone.
    # Retry toward the outside of the original side, not at any rejected interior point.
    outer = max(sides[flank], key=lambda p: math.dist(p, vision.event_center))
    for _ in range(min(count, 6)):
        frame = vision.grab()
        if frame is None or vision.match_template(frame, 'pick_battle_reward', 0.87,
                                                   region=fp.PICK_BATTLE_REWARD_REGION):
            break
        pos = (vision.detect_tabs(frame) or {}).get(key)
        if not pos or not _lit_card(frame, pos) or not vision.is_in_battle():
            break
        deploy_troop(pos, [outer], exact=True)
        print(f'[ALLTROOPS] retry active reward {kind} at outer point {outer}')
    return True


NO_TROOPS = 'no_troops'


def _plan_attack(frame0, th_pos, active_config):
    """Build and log the ONNX deployment plan before any troop is deployed."""
    source = []
    ring = deploy_zone.deploy_ring(frame0, center=(int(th_pos[0]), int(th_pos[1])),
                                   source_log=source, allow_fallback=False)
    zone_mask = deploy_zone.last_mask()
    stats = deploy_zone.last_stats()
    center = stats.get('mask_center') or stats.get('origin') or th_pos
    note = source[0] if source else 'unknown drop zone'
    want = _directions(active_config)
    sides = (_select_sides(ring, center, frame0.shape, zone_mask, want)
             if note.startswith('deploy_zone.onnx') else [])
    side = '+'.join(name for name, _pts in sides) or None
    points = [p for _name, pts in sides for p in pts]
    debug_log.debuglog_img('attack', 'alltroops', frame0, 'zone',
                           render=lambda canvas: _draw_zone_debug(canvas, zone_mask, ring, center, note, side, points))
    debug_log.debuglog_img('attack', 'alltroops', frame0, 'classes',
                           render=lambda canvas: _draw_classes_debug(canvas, deploy_zone.last_classes()))
    print(f'[ALLTROOPS] {note} | directions requested={want} effective={len(sides)}'
          f' sides={side} total={len(ring)} points={len(points)}')
    return ring, center, want, sides, side, points, zone_mask


def run_attack(adb, vision, active_config=None):
    v = vision
    v.event_flanks = ()   # each battle starts with no plan, even after a failed attack
    v.event_popup_captured = False
    v.event_ring = {}
    set_attack_runtime_settings(active_config)
    print('=== ALLTROOPS ATTACK START ===')
    tabs = v.detect_tabs() or {}
    if not any(name.startswith(('troop_', 'event_')) for name in tabs):
        return NO_TROOPS
    snapshot = read_battle_snapshot(v, tabs, prefixes=('troop_', 'event_'), log_prefix='ALLTROOPS')
    th_pos = v.get_townhall_pos() or BASE_CENTRE

    frame0 = v.grab()
    rage = tabs.get('spell_rage')
    initial_rage = v.read_troop_count(rage, frame0) if rage and frame0 is not None else None
    ring, center, want, sides, side, points, zone_mask = _plan_attack(frame0, th_pos, active_config)
    if not points:
        print('[ALLTROOPS] no valid ONNX side; deployment skipped')
        return 'alltroops'
    v.event_center = center
    v.event_ring = _sides(ring, center, frame0.shape, zone_mask)
    v.event_flanks = _event_flanks(sides, v.event_ring)
    print(f'[ALLTROOPS] battle plan: main={side} event={"+".join(v.event_flanks) or "none"}')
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
    hidden_pts = _deploy_hidden_troops(v, tabs, spread)
    wave2_pts += hidden_pts
    record(hidden_pts)
    wave3_pts = _wave_heroes(tabs, points, th_pos, record)
    used_rage = _rage_after_troops(v, tabs, sides, wave2_pts or wave1_pts, th_pos, initial_rage)
    if wave3_pts:
        main_heroes, duke_heroes = _hero_lists(tabs)
        wait_before_retap(HERO_RETAP_SECONDS)
        retap_heroes(tabs, main_heroes + duke_heroes)
    side_pts = {name: len(pts) for name, pts in sides}
    debug_log.debuglog_img(
        'attack', 'alltroops', frame0, 'waves', render=lambda canvas: _draw_waves_debug(
        canvas, ring, sides, center,
        [(f'wave1 tanks ({len(wave1_pts)})', 'wave1', wave1_pts),
         (f'wave2 army ({len(wave2_pts)})', 'wave2', wave2_pts),
         (f'wave3 heroes ({len(wave3_pts)})', 'wave3', wave3_pts)],
        siege_point=siege_point, used=used,
        headers=[f'directions {len(sides)}/{want} | sides {side or "none"} | ring {len(ring)}',
                 f'points/side {side_pts} | troops/side {per_side}',
                 f'planned taps {len(planned)} | taps sent {sum(used.values())} '
                 f'| points tapped {len(used)}']))
    print(f'[ALLTROOPS] distribution: dirs={len(sides)}/{want} sides={side}'
          f' points/side={side_pts} troops/side={per_side}'
          f' taps={sum(used.values())} points_tapped={len(used)}')
    print(f'=== ALLTROOPS DEPLOY DONE (Rage: {"sent" if used_rage else "not used"}) ===')
    return 'alltroops'
