# walls.py -- reconstructed from statically-decrypted Pyarmor bytecode (ACBot Basic v1.6.7)
# Python 3.10. Pyarmor enter/exit wrappers stripped; local names re-chosen from usage.
import time
from math import ceil
import random
import numpy as np
import cv2
from actions import click_point, click_point_raw, close_home_menu_and_reset, is_home_menu_open
from core.defaults import WALL_START_FILL_PERCENT, WALL_STOP_FILL_PERCENT
from core import debug_dump
from core import fixed_points as fp
from utils.runtime_paths import resolve_writable_path
from vision.home_storage import fill as storage_fill_ratio, read_current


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
# FIX: once every wall is at the highest level the game allows, "Wall" disappears from the upgrade
# list. Storages then stay full, so the original searched the whole list (~2.5 min) before every
# attack and found nothing. After a search finds no wall at all, skip the wall step for this long.
WALL_NONE_RECHECK_SECONDS = 3600
_no_walls_until = 0.0
# Safety cap per visit. The stop reserve normally ends the loop; this catches a run where
# misread balances make every wall look affordable.
MAX_WALL_UPGRADES_PER_VISIT = 20


def reset_village_cache():
    global _no_walls_until
    _no_walls_until = 0.0
# 860x732 measured: selecting a wall shows "Info / Select / Upgrade More" plus three tiles
# (gold price, elixir price, Wall Ring in gems). Only the two resource tiles may be tapped.
COMPACT_WALL = True
# 860x732 measured on a selected wall: "Wall (Level N)" label y 555..600; the tiles
# (Info / Select Row / Upgrade More, then gold / elixir / Wall Ring) occupy y 566..645.
# The region must cover the whole tile or the 79px templates never fit inside it.
# 860x732: measured on the real wall dialog ("Upgrade Wall to Level 16?"), which centres on
# this screen instead of the 1600 layout these three regions were written for.


def _wall_frame(vision):
    for attempt in range(6):
        screen = vision.grab()
        sample = fp.crop(screen, fp.LEGACY_WALL_COLOR_SAMPLE_REGION)[::16, ::16]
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


def _cost_check_region(button, x_offset, y_offset):
    x, y = button
    half_w = COST_CHECK_WIDTH // 2
    half_h = COST_CHECK_HEIGHT // 2
    return (x + x_offset - half_w, y + y_offset - half_h,
            x + x_offset + half_w, y + y_offset + half_h)


def cost_region_from_gold_button(gold_btn):
    return _cost_check_region(gold_btn, COST_CHECK_X_OFFSET, COST_CHECK_Y_OFFSET)


def cost_region_from_elixir_button(elixir_btn):
    return _cost_check_region(elixir_btn, COST_CHECK_X_OFFSET, COST_CHECK_Y_OFFSET)


def cost_region_from_add_button(add1_btn):
    return _cost_check_region(add1_btn, ADD1_CHECK_X_OFFSET, ADD1_CHECK_Y_OFFSET)


def save_cost_roi_debug_image(vision, region, tag):
    """Cost ROI frame, written only while DEBUG_IMAGES is on (logs/debug/walls/)."""
    if not debug_dump.enabled():
        return None
    screen = vision.grab()
    if screen is None or screen.size == 0:
        return None
    path = debug_dump.dump(debug_dump.WALLS, screen, f'cost_roi_{tag}',
                           region=region, caption=f'cost ROI: {tag}')
    if path:
        print(f'[WALL]Debug image: {path}')
    return path


def _read_storage_amounts(vision, screen=None):
    """(gold, elixir) as integers, read from the HUD.

    MUST be called with the Build menu closed: with it open the HUD shifts left and the
    fixed counter regions land on the map, which read 9 / None in testing.
    """
    if screen is None:
        screen = vision.grab()
    try:
        values = vision.read_loot(screen)
    except Exception:
        return None, None
    if not values:
        return None, None
    gold, elixir = values[0], values[1]
    # 0 is a real balance (an empty storage), only None means "could not read". Treating 0 as
    # unreadable made an empty storage look like a failed OCR read.
    def _amount(value):
        return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None

    return _amount(gold), _amount(elixir)


def _wall_confirmation(vision, screen):
    """('single'|'batch'|'other', button) for the open upgrade window.

    Verify the invariant "Upgrade Wall to" portion; the level digits may change.
    """
    from upgrades import WINDOW_CLOSE_REGION, _green_confirm

    if not vision.match_template(screen, 'upgrade_window_close', 0.55, region=WINDOW_CLOSE_REGION):
        return None, None
    if not vision.match_template(screen, 'wall_confirm_title', 0.87, region=(225, 107, 510, 156)):
        return 'other', None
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


def find_wall_entry(adb, vision, pause_if_needed=None):
    from upgrades import open_menu

    def menu_visible(screen):
        return screen is not None and (is_home_menu_open(screen) or vision.match_template(
            screen, 'upgrade_menu_close', 0.8, region=fp.UPGRADE_MENU_OPEN_REGION) is not None)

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
                debug_dump.dump(debug_dump.WALLS, screen, 'wall_row_found',
                                caption=f'wall row at {wall_pos}')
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


def _confirmed_wall_price(vision, screen, resource):
    # Badge and price are on Confirm, not the cheaper Gold Pass preview above.
    hsv = cv2.cvtColor(screen[567:597, 671:700], cv2.COLOR_BGR2HSV)
    lo, hi = (16, 34) if resource == 'GOLD' else (137, 175)
    badge = ((hsv[..., 0] >= lo) & (hsv[..., 0] <= hi) &
             (hsv[..., 1] >= 130) & (hsv[..., 2] >= 155))
    if badge.mean() < .12:
        return None
    box = (557, 567, 668, 596)
    glyph = vision._read_autoit_counter(screen, box, 'coc-ms', loot=True)
    digits = vision._read_compact_home_counter(screen, box)
    return glyph if glyph == digits and isinstance(glyph, int) and glyph > 0 else None


def _confirm_wall_purchase(adb, vision, stats, button, cost_region, count, resource, budget=None):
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
            debug_dump.dump(debug_dump.WALLS, last_screen, f'confirm_failed_{resource.lower()}',
                            caption=f'{resource}: {reason}')
        if window_open in ('single', 'other'):
            _close_window(vision)
        return 'aborted'
    price = _confirmed_wall_price(vision, last_screen, resource)
    if price is None or budget is None or price > budget:
        print(f'[WALL] {resource}: price={price} spendable={budget}; not confirming')
        _close_window(vision)
        return 'reserve'
    print(f'[WALL] Verified single Wall: {resource} price={price:,}; spendable={budget:,}')
    click_point_raw(adb, confirm)
    time.sleep(1.0)
    after = _wall_frame(vision)
    if after is None:
        print(f'[WALL] {resource} purchase result could not be verified after tapping Confirm')
        return 'aborted'
    after_window, _ = _wall_confirmation(vision, after)
    if after_window:
        print(f'[WALL] {resource} confirmation stayed open')
        debug_dump.dump(debug_dump.WALLS, after, f'confirm_stuck_{resource.lower()}',
                        caption=f'{resource}: confirmation stayed open')
        if after_window != 'batch':
            _close_window(vision)
        return 'aborted'
    print(f'[WALL] Confirmed {count} wall segment(s) using {resource}')
    debug_dump.dump(debug_dump.WALLS, after, f'upgraded_{resource.lower()}',
                    caption=f'{resource}: {count} segment(s) upgraded')
    if stats is not None:
        stats.walls_upgraded += count
    return price


def perform_wall_upgrade(adb, vision, stats, use_gold, use_elixir, *, budget=None):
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
    return _confirm_wall_purchase(dev, v, stats, button, cost_region, 1, resource, budget)


def _fill_limits(cfg):
    """(start%, stop%) from the settings, clamped so stop is always below start."""
    start = int((cfg or {}).get('WALL_START_FILL_PERCENT', WALL_START_FILL_PERCENT) or 0)
    stop = int((cfg or {}).get('WALL_STOP_FILL_PERCENT', WALL_STOP_FILL_PERCENT) or 0)
    start = max(1, min(100, start))
    stop = max(0, min(99, stop))
    if stop >= start:
        stop = max(0, start - 5)
    return start / 100.0, stop / 100.0


def _storage_fill(vision, screen=None):
    """{'gold': 0..1, 'elixir': 0..1, 'dark': 0..1} measured from the HUD bars.

    The bar is the same length on every account, so this percentage needs no per-account
    storage capacity (vision.get_loot_bar_fill_ratios documents the calibration). Reading the
    bars instead of amount/capacity is what makes the wall thresholds work on every account.
    """
    try:
        ratios = vision.get_loot_bar_fill_ratios(screen)
    except Exception:
        return {'gold': 0.0, 'elixir': 0.0, 'dark': 0.0}
    return {name: float(ratios.get(name, 0.0) or 0.0) for name in ('gold', 'elixir', 'dark')}


def _verified_wall_balance(vision, frame, resource, observed, expected):
    if observed == expected:
        return observed
    if getattr(frame, 'shape', ())[:2] != (732, 860):
        return None
    region = fp.HOME_GOLD_REGION if resource == 'gold' else fp.HOME_ELIXIR_REGION
    return expected if vision._read_compact_home_counter(frame, region) == expected else None


def _wall_balances(vision, frame, storage_max):
    if storage_max is None:
        return _read_storage_amounts(vision, screen=frame)
    amounts = read_current(vision, frame, storage_max)
    return amounts['gold'], amounts['elixir']


def _wall_fill_ratios(vision, frame, storage_max, amounts):
    if storage_max is None:
        return _storage_fill(vision, frame)
    return {name: storage_fill_ratio(amount, storage_max.get(name)) or 0.0 for name, amount in amounts.items()}


def _wall_skip_reason(resource, amount, fill, stop_fill, storage_max, last_price):
    if amount is None:
        return f'[WALL]{resource}: balance unreadable, skipping this resource'
    if fill <= stop_fill:
        return f'[WALL]{resource}: bar at {fill:.0%}, at the {stop_fill:.0%} stop level'
    if storage_max is None and last_price is not None and amount < last_price:
        return f'[WALL]{resource}: another wall would reach below the reserve'
    return None


def _read_wall_debit(vision, storage_max, resource, expected):
    """Retry the balance after confirmation; an unreadable debit must stop this resource."""
    for _ in range(3):
        frame = vision.grab()
        gold, elixir = _wall_balances(vision, frame, storage_max)
        amounts = {'gold': gold, 'elixir': elixir}
        balance = _verified_wall_balance(vision, frame, resource, amounts[resource], expected)
        if balance is not None:
            break
        time.sleep(0.25)
    return frame, amounts, balance


def upgrade_walls(adb, vision, stats=None, cfg=None, pause_if_needed=None, *, storage_max=None):
    """Spend spare gold / elixir on walls while a storage bar is above the start level."""
    global _no_walls_until
    pause = pause_if_needed
    st = stats
    dev = adb
    v = vision
    if time.time() < _no_walls_until:
        return None  # no upgradeable walls on the last search (logged then)

    start_fill, stop_fill = _fill_limits(cfg)
    # Read the counters with the menu closed (it is closed on entry to this state).
    screen = v.grab()
    gold_amount, elixir_amount = _wall_balances(v, screen, storage_max)
    if gold_amount is None and elixir_amount is None:
        print('[WALL]Could not read the storages, skipping wall upgrades this cycle')
        return None
    # A None counter is "unreadable", a 0 is "empty". Printing None as 0 made a failed read
    # look like an empty storage.
    def _shown(value):
        return f'{value:,}' if value is not None else 'unreadable'

    amounts = {'gold': gold_amount, 'elixir': elixir_amount}
    fills = _wall_fill_ratios(v, screen, storage_max, amounts)
    print(f'[WALL]Storages: gold {_shown(gold_amount)} ({fills["gold"]:.0%}), '
          f'elixir {_shown(elixir_amount)} ({fills["elixir"]:.0%}) '
          f'(start {start_fill:.0%}, stop {stop_fill:.0%})')

    eligible = [name for name, amount in amounts.items()
                if amount is not None and fills[name] >= start_fill]
    last_prices = {}
    upgraded = 0
    menu_used = False

    if not eligible:
        print(f'[WALL]Insufficient loot for wall upgrades, waiting for {start_fill:.0%}')

    while eligible:
        if upgraded >= MAX_WALL_UPGRADES_PER_VISIT:
            # Safety cap: the reserve normally ends the loop, but OCR jitter between two reads
            # can look like a small, affordable price and keep the loop buying. Without a cap
            # a misread drained a whole storage in one visit (probe: 501 purchases).
            print(f'[WALL]Reached the {MAX_WALL_UPGRADES_PER_VISIT} upgrade cap for this visit')
            break
        name = eligible[0]
        resource = name.upper()
        amount = amounts[name]
        fill = fills[name]
        reason = _wall_skip_reason(resource, amount, fill, stop_fill, storage_max, last_prices.get(name))
        if reason:
            print(reason)
        else:
            print(f'[WALL]{resource}: {amount:,} available ({fill:.0%}), '
                  f'stop at {stop_fill:.0%}')
            found = find_wall_entry(dev, v, pause_if_needed=pause)
            menu_used = True
            if found is False:
                _no_walls_until = time.time() + WALL_NONE_RECHECK_SECONDS
                break
            if found is None:
                print('[WALL] Wall selection could not be verified; will retry on the next village cycle')
                break

            try:
                maximum = (storage_max or {}).get(name)
                budget = amount - ceil(maximum * stop_fill) if maximum is not None else None
                outcome = perform_wall_upgrade(dev, v, st, use_gold=name == 'gold',
                                               use_elixir=name == 'elixir', budget=budget)
            except _WallScreenUnavailable:
                print('[WALL] ADB returned only blank frames while checking wall controls or price')
                break
            if outcome == 'aborted':
                break
            if isinstance(outcome, int) and outcome > 0:
                upgraded += 1
                expected = amount - outcome
                new_screen, amounts, after_amount = _read_wall_debit(v, storage_max, name, expected)
                amounts[name] = after_amount
                fills = _wall_fill_ratios(v, new_screen, storage_max, amounts)
                if after_amount is None:
                    print(f'[WALL]{resource}: could not verify debit {outcome:,}; stop using this resource')
                    eligible.pop(0)
                    continue
                last_prices[name] = outcome
                print(f'[WALL]{resource} spent {outcome:,} | balance {after_amount:,} '
                      f'({fills[name]:.0%})')
                continue

        # A resource can qualify only at entry. Once done, move to the other eligible one.
        eligible.pop(0)

    if _no_walls_until > time.time():
        print('[WALL]No upgradeable walls, skipping wall upgrades until '
              + time.strftime('%H:%M', time.localtime(_no_walls_until)))
    # Always reset the camera/menu state: the battle deploy points assume the reference zoom,
    # so skipping this when nothing was upgraded would leave the camera zoomed in.
    if menu_used:
        close_home_menu_and_reset(dev, v)
    # Only claim it "finished" when the wall search actually ran. Otherwise the line printed
    # right after "Insufficient loot", which read as if an upgrade had happened.
    if upgraded:
        print(f'[WALL]{upgraded} wall upgrade(s) this cycle')
        print('[WALL]Wall upgrades finished')
    elif menu_used:
        print('[WALL]Wall upgrades finished (no upgrade made)')
    return None
