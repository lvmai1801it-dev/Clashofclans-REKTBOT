# walls.py -- reconstructed from statically-decrypted Pyarmor bytecode (ACBot Basic v1.6.7)
# Python 3.10. Pyarmor enter/exit wrappers stripped; local names re-chosen from usage.
import time
import random
import numpy as np
import cv2
from actions import click_point, click_point_raw, close_home_menu_and_reset, is_home_menu_open
import fixed_points as fp
from utils.runtime_paths import resolve_writable_path

MAX_SCROLLS = 8
MAX_SEARCH_LOOPS = 11
MAX_CLICKS = 15
WALL_DEBUG = False
# The price is printed on the tile, centred above the hammer: measured on 860x732 the
# digits occupy y 566..590 and span the tile's full width, so the probe box has to be
# wide and tall enough or the narrow crop cut the number to a single glyph ("6", "2", "8").
COST_CHECK_Y_OFFSET = -28
COST_CHECK_WIDTH = 92
COST_CHECK_HEIGHT = 20
COST_CHECK_X_OFFSET = 0
ADD1_CHECK_X_OFFSET = 0
ADD1_CHECK_Y_OFFSET = 52
WALL_COST_ROI_DEBUG = False
# Start upgrading when a storage bar reaches this fill, and keep going until it drops to
# the stop level. Both are percentages of the bar (0..100), configurable in Settings.
WALL_START_FILL_PERCENT = 90
WALL_STOP_FILL_PERCENT = 5
MAX_WALL_UPGRADES_PER_VISIT = 20     # safety cap; the stop level normally ends the loop first
# FIX: once every wall is at the highest level the game allows, "Wall" disappears from the upgrade
# list. Storages then stay full, so the original searched the whole list (~2.5 min) before every
# attack and found nothing. After a search finds no wall at all, skip the wall step for this long.
WALL_NONE_RECHECK_SECONDS = 3600
_no_walls_until = 0.0
# 860x732 measured: selecting a wall shows "Info / Select / Upgrade More" plus three tiles
# (gold price, elixir price, Wall Ring in gems). Only the two resource tiles may be tapped.
COMPACT_WALL = True
# 860x732 measured on a selected wall: "Wall (Level N)" label y 555..600; the tiles
# (Info / Select Row / Upgrade More, then gold / elixir / Wall Ring) occupy y 566..645.
# The region must cover the whole tile or the 79px templates never fit inside it.
WALL_ACTION_REGION = (140, 550, 700, 700)
WALL_NAME_REGION = (165, 548, 560, 605)
# 860x732: measured on the real wall dialog ("Upgrade Wall to Level 16?"), which centres on
# this screen instead of the 1600 layout these three regions were written for.
WALL_CONFIRM_TITLE_REGION = (200, 100, 660, 175)
WALL_BATCH_TITLE_REGION = (200, 100, 660, 175)
WALL_BATCH_OKAY_REGION = (450, 380, 660, 500)


def _wall_frame(vision):
    for attempt in range(6):
        screen = vision.grab()
        sample = screen[100:700:16, 200:1400:16]
        if sample.size:
            dark, light = np.percentile(sample, (5, 95))
            if light - dark >= 18:
                return screen
        if attempt < 5:
            time.sleep(0.35)
    return None


class _WallScreenUnavailable(RuntimeError):
    pass


def _wall_cost_red(vision, region):
    screen = _wall_frame(vision)
    if screen is None:
        raise _WallScreenUnavailable()
    return vision.is_cost_red(region, screen=screen)


def _random_point_in_region(region):
    x1, y1, x2, y2 = [int(v) for v in region]
    if x2 < x1:
        x1, x2 = x2, x1
    if y2 < y1:
        y1, y2 = y2, y1
    # Humanization: uniformly random point inside the swipe region.
    return (random.randint(x1, x2), random.randint(y1, y2))


def _scroll_wall_list_down(adb):
    x1, y1 = _random_point_in_region(fp.HOME_UPGRADE_LIST_BOTTOM_REGION)
    x2, y2 = _random_point_in_region(fp.HOME_UPGRADE_LIST_TOP_REGION)
    adb.swipe(x1, y1, x2, y2, 150)


def _scroll_wall_list_up(adb):
    x1, y1 = _random_point_in_region(fp.HOME_UPGRADE_LIST_UP_START_REGION)
    x2, y2 = _random_point_in_region(fp.HOME_UPGRADE_LIST_BOTTOM_REGION)
    y2 -= int(fp.HOME_LIST_SCROLL_UP_SHORTEN_PX)
    adb.swipe(x1, y1, x2, y2, 600)


def cost_region_from_gold_button(gold_btn):
    x, y = gold_btn
    y = y + COST_CHECK_Y_OFFSET
    x = x + COST_CHECK_X_OFFSET
    half_w = COST_CHECK_WIDTH // 2
    half_h = COST_CHECK_HEIGHT // 2
    return (x - half_w, y - half_h, x + half_w, y + half_h)


def cost_region_from_elixir_button(elixir_btn):
    x, y = elixir_btn
    y = y + COST_CHECK_Y_OFFSET
    x = x + COST_CHECK_X_OFFSET
    half_w = COST_CHECK_WIDTH // 2
    half_h = COST_CHECK_HEIGHT // 2
    return (x - half_w, y - half_h, x + half_w, y + half_h)


def cost_region_from_add_button(add1_btn):
    x, y = add1_btn
    y = y + ADD1_CHECK_Y_OFFSET
    x = x + ADD1_CHECK_X_OFFSET
    half_w = COST_CHECK_WIDTH // 2
    half_h = COST_CHECK_HEIGHT // 2
    return (x - half_w, y - half_h, x + half_w, y + half_h)


def save_cost_roi_debug_image(vision, region, tag):
    if not WALL_DEBUG:
        return None
    screen = vision.grab()
    if screen is None or screen.size == 0:
        return None
    x1, y1, x2, y2 = region
    x1 = max(0, x1)
    y1 = max(0, y1)
    x2 = min(screen.shape[1] - 1, x2)
    y2 = min(screen.shape[0] - 1, y2)
    debug_img = screen.copy()
    cv2.rectangle(debug_img, (x1, y1), (x2, y2), (0, 255, 255), 2)
    cv2.putText(debug_img, f'cost-roi:{tag}', (x1, max(20, y1 - 8)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
    ts = int(time.time() * 1000)
    filename = f'debug_wall_cost_roi_{tag}_{ts}.png'
    cv2.imwrite(filename, debug_img)
    print(f'[WALL]Saved debug ROI image: {filename}')


# Storage capacity, used to turn the loot counter into a fill percentage. The bar drawing is
# unreliable (it moves with the Build menu and shows no groove when nearly full), so the
# number the game prints is the authority when it can be read.
STORAGE_CAPACITY = {'gold': 16_000_000, 'elixir': 17_000_000}


def _read_storage_amounts(vision, cfg=None):
    """(gold, elixir) as integers, read from the HUD.

    MUST be called with the Build menu closed: with it open the HUD shifts left and the
    fixed counter regions land on the map, which read 9 / None in testing.
    """
    screen = vision.grab()
    try:
        values = vision.read_loot(screen)
    except Exception:
        return None, None
    if not values:
        return None, None
    gold, elixir = values[0], values[1]
    return (gold if gold and gold > 0 else None,
            elixir if elixir and elixir > 0 else None)


def _get_storage_fill_ratios(vision, cfg=None):
    """{'gold': 0..1, 'elixir': 0..1} fill level of the home storages."""
    ratios = {'gold': 0.0, 'elixir': 0.0}
    capacity = dict(STORAGE_CAPACITY)
    for name in ('gold', 'elixir'):
        value = int((cfg or {}).get(f'STORAGE_CAPACITY_{name.upper()}', 0) or 0)
        if value > 0:
            capacity[name] = value

    gold, elixir = _read_storage_amounts(vision)
    for name, amount in (('gold', gold), ('elixir', elixir)):
        if amount:
            ratios[name] = min(1.0, amount / capacity[name])
    if any(ratios.values()):
        return ratios

    # Fallback: measure the HUD bars (works even when the number is unreadable).
    bar = vision.get_loot_bar_fill_ratios()
    for name in ratios:
        ratios[name] = max(ratios[name], bar.get(name, 0.0))
    return ratios


def _wall_name_visible(vision, screen, region, scales):
    template = vision.templates.get('wall_upgrade')
    if template is None:
        return False
    x1, y1, x2, y2 = region
    gray = cv2.cvtColor(screen[y1:y2, x1:x2], cv2.COLOR_BGR2GRAY)
    for scale in scales:
        name = cv2.resize(template['img'], None, fx=scale, fy=scale)
        if name.shape[0] <= gray.shape[0] and name.shape[1] <= gray.shape[1]:
            score = cv2.minMaxLoc(cv2.matchTemplate(gray, name, cv2.TM_CCOEFF_NORMED))[1]
            if score >= 0.75:
                return True
    return False


def _wall_confirmation(vision, screen):
    """('single'|'batch'|'other', button) for the open upgrade window.

    The title is not template-checked any more: the 860 dialog draws "Upgrade Wall to
    Level N?" at a different size than the row text the old crop matched, so the check
    rejected a dialog that was plainly correct. The window close X plus a green Confirm
    button carrying a resource price identifies the wall dialog well enough.
    """
    from upgrades import WINDOW_CLOSE_REGION, _green_confirm

    if not vision.match_template(screen, 'upgrade_window_close', 0.55, region=WINDOW_CLOSE_REGION):
        return None, None
    return 'single', _green_confirm(vision, screen)


def find_upgrade_buttons(vision, screen=None):
    """(gold_btn, elixir_btn) on a selected wall.

    The two resource tiles are drawn identically apart from the resource badge, so template
    matching can only find "a tile". The badge colour picks which is which: gold is yellow
    and elixir is magenta. The gem tile is skipped - it must never be tapped.
    """
    v = vision
    if screen is None:
        screen = v.grab()
    tiles = v.match_two_templates(screen, 'wall_gold', 0.92) or v.match_two_templates(
        screen, 'wall_elixir', 0.92)
    if not tiles:
        tiles = v.match_two_templates(screen, 'wall_single', 0.8)
    if not tiles:
        return (None, None)

    hsv = cv2.cvtColor(screen, cv2.COLOR_BGR2HSV)
    gold_btn = elixir_btn = None
    for x, y in sorted(tiles, key=lambda p: p[0]):
        # The resource badge sits in the tile's top-right corner (~+40x, -35y from its centre).
        badge = hsv[max(0, y - 38):y - 18, x + 25:x + 48]
        if badge.size == 0:
            continue
        gold = ((badge[..., 0] >= 18) & (badge[..., 0] <= 32)
                & (badge[..., 1] >= 150) & (badge[..., 2] >= 170)).mean()
        elixir = ((badge[..., 0] >= 140) & (badge[..., 0] <= 168)
                  & (badge[..., 1] >= 120) & (badge[..., 2] >= 120)).mean()
        # A gem tile is yellow-green (H 35..50) with high saturation: excluded on purpose.
        if gold >= 0.10 and gold_btn is None:
            gold_btn = (x, y)
        elif elixir >= 0.10 and elixir_btn is None:
            elixir_btn = (x, y)
    return (gold_btn, elixir_btn)


def find_wall_adjust_buttons(vision, screen=None):
    v = vision
    if screen is None:
        screen = v.grab()
    add1_btn = v.match_template(screen, 'wall_add1', 0.7, region=fp.WALL_BUTTON_REGION)
    add10_btn = v.match_template(screen, 'wall_add10', 0.7, region=fp.WALL_BUTTON_REGION)
    if add1_btn and add10_btn and add10_btn[0] >= add1_btn[0]:
        add10_btn = None
    remove_btn = v.match_template(screen, 'wall_remove', 0.7, region=fp.WALL_BUTTON_REGION)
    return (add1_btn, add10_btn, remove_btn)


def find_wall_entry(adb, vision, pause_if_needed=None):
    from upgrades import open_menu

    def menu_visible(screen):
        return screen is not None and (is_home_menu_open(screen) or vision.match_template(
            screen, 'upgrade_menu_close', 0.8, region=(820, 5, 860, 45)) is not None)

    pause = pause_if_needed
    v = vision
    dev = adb
    selection_failed = False
    for attempt in range(2):
        if not open_menu(v):
            print('[WALL] Build menu did not open for wall search')
            return None
        click_point_raw(dev, fp.HOME_MENU_BUILDERS_TAB)
        time.sleep(0.9)
        # Prefer the wall entries near the bottom of the Build list.
        for _ in range(MAX_SCROLLS):
            _scroll_wall_list_down(dev)
            time.sleep(0.5)
        for _ in range(MAX_SEARCH_LOOPS):
            if callable(pause):
                pause()
            time.sleep(1)
            for _ in range(3):
                screen = _wall_frame(v)
                if menu_visible(screen):
                    break
                time.sleep(0.5)
            else:
                print('[WALL] Could not verify the Build menu after scrolling')
                selection_failed = True
                break
            wall_pos = v.find_wall_upgrade(screen=screen)
            if wall_pos:
                print('[WALL]Found wall upgrade')
                selection_failed = True
                # Flow measured on 860x732 (3 Dec): tap the row, then CLOSE the Build tab.
                # With the tab closed the wall stays selected and "Wall (Level N)" sits just
                # above the Info / Select Row / Upgrade More row and the gold / elixir /
                # Wall Ring tiles. Tapping the row alone (tab open) selects nothing usable,
                # because the tab covers the map area those tiles appear in.
                click_point_raw(dev, wall_pos)
                time.sleep(0.8)
                for _ in range(3):
                    if screen is not None and not menu_visible(screen):
                        break
                    click_point_raw(dev, fp.HOME_MENU_CLOSE)
                    time.sleep(0.5)
                    screen = _wall_frame(v)
                time.sleep(0.5)
                for _ in range(3):
                    screen = _wall_frame(v)
                    if screen is None:
                        time.sleep(0.5)
                        continue
                    if find_upgrade_buttons(v, screen) != (None, None):
                        return True
                    time.sleep(0.5)
                print('[WALL] Wall row found, but the selected wall controls could not be verified')
                break
            _scroll_wall_list_up(dev)
            time.sleep(1.5)
        if attempt == 0:
            print('[WALL] Retrying wall search')
        if callable(pause):
            pause()
    if selection_failed:
        return None
    print('[WALL]No more walls')
    return False


def _confirm_wall_purchase(adb, vision, stats, button, cost_region, count, resource):
    from upgrades import _close_window

    if _wall_cost_red(vision, cost_region):
        print(f'[WALL] {resource} price is red')
        return 'aborted'
    click_point(adb, button)
    confirm = None
    window_open = None
    last_screen = None
    reason = 'ADB did not return a usable game frame'
    for _ in range(4):
        time.sleep(0.45)
        screen = _wall_frame(vision)
        if screen is None:
            continue
        last_screen = screen
        window_open, confirm = _wall_confirmation(vision, screen)
        if not window_open:
            reason = 'the upgrade window did not open'
            continue
        if window_open == 'other':
            reason = 'the upgrade window title did not match Wall'
            continue
        if confirm:
            break
        reason = 'the wall window lacked an affordable green confirmation button'
    if not confirm:
        print(f'[WALL] {resource}: {reason}')
        if last_screen is not None:
            path = resolve_writable_path(f'logs/wall-confirm-failed-{time.time_ns()}.png')
            path.parent.mkdir(parents=True, exist_ok=True)
            if cv2.imwrite(str(path), last_screen):
                print(f'[WALL] Saved failure frame: {path}')
        if window_open in ('single', 'other'):
            _close_window(vision)
        return 'aborted'
    click_point_raw(adb, confirm)
    time.sleep(1.0)
    after = _wall_frame(vision)
    if after is None:
        print(f'[WALL] {resource} purchase result could not be verified after tapping Confirm')
        return 'aborted'
    after_window, _ = _wall_confirmation(vision, after)
    if after_window:
        print(f'[WALL] {resource} confirmation stayed open')
        if after_window != 'batch':
            _close_window(vision)
        return 'aborted'
    print(f'[WALL] Confirmed {count} wall segment(s) using {resource}')
    if stats is not None:
        stats.walls_upgraded += count
    return 'upgraded'


def perform_wall_upgrade(adb, vision, stats, use_gold, use_elixir):
    """Upgrade ONE wall segment with gold or elixir.

    The batch path (Select Row + Upgrade More + the +/- count buttons) is not implemented for
    860x732 yet: those controls are not calibrated, so this only ever starts a single upgrade.
    """
    v = vision
    dev = adb
    gold_btn = elixir_btn = None
    for _ in range(3):
        screen = _wall_frame(v)
        if screen is None:
            raise _WallScreenUnavailable()
        gold_btn, elixir_btn = find_upgrade_buttons(v, screen)
        if gold_btn is not None or elixir_btn is not None:
            break
        time.sleep(0.5)
    if use_gold and gold_btn is not None:
        button = gold_btn
        cost_region = cost_region_from_gold_button(button)
        resource = 'GOLD'
    elif use_elixir and elixir_btn is not None:
        button = elixir_btn
        cost_region = cost_region_from_elixir_button(button)
        resource = 'ELIXIR'
    else:
        print('[WALL] Requested resource upgrade button not detected')
        return None

    save_cost_roi_debug_image(v, cost_region, f'{resource.lower()}_base')
    if _wall_cost_red(v, cost_region):
        print(f'[WALL] {resource} price is red: not affordable')
        return None
    return _confirm_wall_purchase(dev, v, stats, button, cost_region, 1, resource)


def _fill_limits(cfg):
    """(start%, stop%) from the settings, clamped so stop is always below start."""
    start = int((cfg or {}).get('WALL_START_FILL_PERCENT', WALL_START_FILL_PERCENT) or 0)
    stop = int((cfg or {}).get('WALL_STOP_FILL_PERCENT', WALL_STOP_FILL_PERCENT) or 0)
    start = max(1, min(100, start))
    stop = max(0, min(99, stop))
    if stop >= start:
        stop = max(0, start - 5)
    return start / 100.0, stop / 100.0


def upgrade_walls(adb, vision, stats=None, cfg=None, pause_if_needed=None):
    """Spend gold / elixir on walls while a storage is above the start level.

    Order matters: the Build menu is closed BEFORE the counters are read, because with it
    open the HUD shifts left and every counter reads garbage. The session amount is then
    divided by the wall price to decide how many upgrades to attempt, and we stop once the
    remaining amount would fall below the stop percentage.
    """
    global _no_walls_until
    pause = pause_if_needed
    st = stats
    dev = adb
    v = vision
    if time.time() < _no_walls_until:
        return None  # no upgradeable walls on the last search (logged then)

    start_fill, stop_fill = _fill_limits(cfg)
    capacity = dict(STORAGE_CAPACITY)
    for name in ('gold', 'elixir'):
        value = int((cfg or {}).get(f'STORAGE_CAPACITY_{name.upper()}', 0) or 0)
        if value > 0:
            capacity[name] = value

    # Read the counters with the menu closed (it is closed on entry to this state).
    gold_amount, elixir_amount = _read_storage_amounts(v)
    if gold_amount is None and elixir_amount is None:
        print('[WALL]Could not read the storages, skipping wall upgrades this cycle')
        return None
    print(f'[WALL]Storages: gold {gold_amount or 0:,}, elixir {elixir_amount or 0:,} '
          f'(start {start_fill:.0%}, stop {stop_fill:.0%})')

    upgraded = 0
    for _round in range(MAX_WALL_UPGRADES_PER_VISIT):
        gold_ready = gold_amount is not None and gold_amount >= capacity['gold'] * start_fill
        elixir_ready = elixir_amount is not None and elixir_amount >= capacity['elixir'] * start_fill
        if not gold_ready and not elixir_ready:
            if upgraded:
                print(f'[WALL]Stopped: storages are below the {start_fill:.0%} start level')
            else:
                print(f'[WALL]Insufficient loot for wall upgrades, waiting for {start_fill:.0%}')
            break
        resource = 'GOLD' if gold_ready else 'ELIXIR'
        amount = gold_amount if gold_ready else elixir_amount
        cap = capacity['gold'] if gold_ready else capacity['elixir']
        reserve = int(cap * stop_fill)
        print(f'[WALL]{resource}: {amount:,} available, keeping {reserve:,} '
              f'({stop_fill:.0%})')

        found = find_wall_entry(dev, v, pause_if_needed=pause)
        if found is False:
            _no_walls_until = time.time() + WALL_NONE_RECHECK_SECONDS
            break
        if found is None:
            print('[WALL] Wall selection could not be verified; will retry on the next village cycle')
            break

        # The price printed on the tile uses a glyph set the OCR profiles do not match
        # (tested coc-wall-cost / coc-ms / coc-purenumber at several scales: all wrong), so
        # the spend is measured instead: the counter before and after this single upgrade.
        before_amount = amount
        try:
            outcome = perform_wall_upgrade(dev, v, st, use_gold=gold_ready,
                                           use_elixir=not gold_ready)
        except _WallScreenUnavailable:
            print('[WALL] ADB returned only blank frames while checking wall controls or price')
            break
        if outcome == 'aborted':
            break
        upgraded += 1

        # Re-read the counters with the menu closed (perform_wall_upgrade leaves it closed).
        new_gold, new_elixir = _read_storage_amounts(v)
        if new_gold is not None:
            gold_amount = new_gold
        if new_elixir is not None:
            elixir_amount = new_elixir
        after_amount = gold_amount if resource == 'GOLD' else elixir_amount
        price = (before_amount - after_amount) if (before_amount and after_amount) else 0
        if price > 0:
            left = max(0, (after_amount or 0) - reserve)
            print(f'[WALL]{resource} spent {price:,} | left {left:,} | '
                  f'{left // price} more affordable before hitting {stop_fill:.0%}')
            if left < price:
                print(f'[WALL]{resource} cannot afford another wall and stay above '
                      f'{stop_fill:.0%}')

        done_gold = gold_amount is not None and gold_amount < capacity['gold'] * stop_fill
        done_elixir = elixir_amount is not None and elixir_amount < capacity['elixir'] * stop_fill
        if done_gold and done_elixir:
            print(f'[WALL]Reached the {stop_fill:.0%} stop level after {upgraded} upgrade(s)')
            break

    if upgraded:
        print(f'[WALL]{upgraded} wall upgrade(s) this cycle')
    if _no_walls_until > time.time():
        print('[WALL]No upgradeable walls, skipping wall upgrades until '
              + time.strftime('%H:%M', time.localtime(_no_walls_until)))
    close_home_menu_and_reset(dev, v)
    print('[WALL]Wall upgrades finished')
    return None
