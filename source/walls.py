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
COST_CHECK_Y_OFFSET = -38
COST_CHECK_WIDTH = 38
COST_CHECK_HEIGHT = 15
COST_CHECK_X_OFFSET = 30
ADD1_CHECK_X_OFFSET = 0
ADD1_CHECK_Y_OFFSET = 52
WALL_COST_ROI_DEBUG = False
WALL_LOOT_BAR_READY_THRESHOLD = 0.9
# FIX: once every wall is at the highest level the game allows, "Wall" disappears from the upgrade
# list. Storages then stay full, so the original searched the whole list (~2.5 min) before every
# attack and found nothing. After a search finds no wall at all, skip the wall step for this long.
WALL_NONE_RECHECK_SECONDS = 3600
_no_walls_until = 0.0
# 860x732: wall templates are still 1600 crops; see display_profile.apply().
_COMPACT_DISABLED = False
WALL_ACTION_REGION = (207, 550, 1407, 880)
WALL_NAME_REGION = (250, 440, 1150, 690)
WALL_CONFIRM_TITLE_REGION = (450, 30, 1150, 95)
WALL_BATCH_TITLE_REGION = (590, 240, 1010, 310)
WALL_BATCH_OKAY_REGION = (805, 500, 1140, 660)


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


def _get_storage_fill_ratios(vision):
    ratios = vision.get_loot_bar_fill_ratios()
    return {'gold': ratios.get('gold', 0.0), 'elixir': ratios.get('elixir', 0.0)}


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
    from upgrades import WINDOW_CLOSE_REGION, _green_confirm

    if _wall_name_visible(vision, screen, WALL_BATCH_TITLE_REGION, (2.5,)):
        okay = vision.match_template(screen, 'okay_button', 0.90, region=WALL_BATCH_OKAY_REGION)
        if okay:
            x, y = okay
            button = cv2.cvtColor(screen[y - 40:y + 40, x - 90:x + 90], cv2.COLOR_BGR2HSV)
            green = (button[:, :, 0] >= 35) & (button[:, :, 0] <= 85) & (button[:, :, 1] >= 90)
            if green.mean() >= 0.35:
                return 'batch', okay
        return 'batch', None
    if vision.match_template(screen, 'upgrade_window_close', 0.55, region=WINDOW_CLOSE_REGION):
        if _wall_name_visible(vision, screen, WALL_CONFIRM_TITLE_REGION, (2.0, 2.25)):
            return 'single', _green_confirm(vision, screen)
        return 'other', None
    return None, None


def find_upgrade_buttons(vision, screen=None):
    v = vision
    if screen is None:
        screen = v.grab()
    buttons = v.match_two_templates(screen, 'wall_chain', 0.8)
    if not buttons:
        buttons = v.match_two_templates(screen, 'wall_single', 0.8)
    if not buttons:
        return (None, None)
    # Sorted left-to-right: first = gold upgrade button, second = elixir upgrade button.
    buttons.sort(key=lambda p: p[0])
    gold_btn = buttons[0] if len(buttons) > 0 else None
    elixir_btn = buttons[1] if len(buttons) > 1 else None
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
            screen, 'upgrade_menu_close', 0.8, region=(1540, 5, 1600, 55)) is not None)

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
                click_point_raw(dev, wall_pos)
                time.sleep(0.8)
                screen = _wall_frame(v)
                for _ in range(3):
                    if screen is not None and not menu_visible(screen):
                        break
                    if menu_visible(screen):
                        click_point_raw(dev, fp.HOME_MENU_CLOSE)
                    time.sleep(0.5)
                    screen = _wall_frame(v)
                if screen is not None and not menu_visible(screen):
                    for _ in range(3):
                        screen = _wall_frame(v)
                        if screen is None:
                            continue
                        more_btn = v.match_template(screen, 'upgrade_more', 0.85, region=WALL_ACTION_REGION)
                        if any(find_upgrade_buttons(v, screen)) and (
                                more_btn or _wall_name_visible(v, screen, WALL_NAME_REGION, (2.25, 2.0))):
                            if more_btn:
                                bx, by = more_btn
                                center = screen[by - 5:by + 5, bx - 5:bx + 5]
                                b, g, r = center.mean(axis=(0, 1))
                                if not (r > 180 and r > g + 40):
                                    click_point(dev, more_btn)
                                    time.sleep(0.5)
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
    v = vision
    dev = adb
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
        resource, adjust_delay = 'GOLD', 0.1
    elif use_elixir and elixir_btn is not None:
        button = elixir_btn
        cost_region = cost_region_from_elixir_button(button)
        resource, adjust_delay = 'ELIXIR', 0.15
    else:
        print('[WALL] Requested resource upgrade button not detected')
        return None

    add1_btn, add10_btn, remove_btn = find_wall_adjust_buttons(v, screen)
    if not add1_btn or not remove_btn:
        single_wall = (v.match_two_templates(screen, 'wall_single', 0.8)
                       and not v.match_two_templates(screen, 'wall_chain', 0.8)
                       and (v.match_template(screen, 'upgrade_more', 0.85, region=WALL_ACTION_REGION)
                            or _wall_name_visible(v, screen, WALL_NAME_REGION, (2.25, 2.0))))
        if not single_wall:
            print('[WALL] Could not verify a single selected wall')
            return 'aborted'
        return _confirm_wall_purchase(dev, v, stats, button, cost_region, 1, resource)

    prefix = resource.lower()
    add1_region = cost_region_from_add_button(add1_btn)
    add10_region = cost_region_from_add_button(add10_btn) if add10_btn else None
    save_cost_roi_debug_image(v, cost_region, f'{prefix}_base')
    save_cost_roi_debug_image(v, add1_region, 'add1_base')
    if add10_region is not None:
        save_cost_roi_debug_image(v, add10_region, 'add10_base')

    count = 0
    for _ in range(MAX_CLICKS):
        if add10_region is not None:
            if not _wall_cost_red(v, add10_region):
                click_point(dev, add10_btn)
                count += 10
                time.sleep(adjust_delay)
                continue
            save_cost_roi_debug_image(v, add10_region, f'{prefix}_add10_blocked')
        add1_blocked = _wall_cost_red(v, add1_region)
        if add1_blocked:
            save_cost_roi_debug_image(v, add1_region, f'{prefix}_add1_blocked')
        else:
            click_point(dev, add1_btn)
            count += 1
            time.sleep(adjust_delay)
        if _wall_cost_red(v, cost_region):
            save_cost_roi_debug_image(v, cost_region, f'{prefix}_upgrade_blocked')
            while count > 0 and _wall_cost_red(v, cost_region):
                click_point(dev, remove_btn)
                count -= 1
                time.sleep(0.2)
            time.sleep(0.3)
            break
        if add1_blocked:
            break

    return _confirm_wall_purchase(dev, v, stats, button, cost_region, count + 1, resource)


def upgrade_walls(adb, vision, stats=None, cfg=None, pause_if_needed=None):
    global _no_walls_until
    if _COMPACT_DISABLED:
        _no_walls_until = time.time() + WALL_NONE_RECHECK_SECONDS
        print('[WALL] Paused on 860x732 until wall templates/coordinates are migrated')
        return None
    pause = pause_if_needed
    st = stats
    dev = adb
    v = vision
    if time.time() < _no_walls_until:
        return None  # FIX: no upgradeable walls on the last search (logged then)
    print('[WALL]Checking loot for wall upgrades')
    ratios = _get_storage_fill_ratios(v)
    gold_ratio = ratios.get('gold', 0.0)
    elixir_ratio = ratios.get('elixir', 0.0)
    gold_ready = gold_ratio >= WALL_LOOT_BAR_READY_THRESHOLD
    elixir_ready = elixir_ratio >= WALL_LOOT_BAR_READY_THRESHOLD
    if not gold_ready and not elixir_ready:
        print('[WALL]Insufficient loot for wall upgrades, waiting for 90%')
        return None
    if gold_ready and elixir_ready:
        print('[WALL]Sufficient Gold/Elixir detected, starting wall upgrades')
    elif gold_ready:
        print('[WALL]Sufficient Gold detected, starting wall upgrades')
    else:
        print('[WALL]Sufficient Elixir detected, starting wall upgrades')
    for use_gold, ready in ((True, gold_ready), (False, elixir_ready)):
        if not ready:
            continue
        found = find_wall_entry(dev, v, pause_if_needed=pause)
        if found is False:
            _no_walls_until = time.time() + WALL_NONE_RECHECK_SECONDS
            break
        if found is None:
            print('[WALL] Wall selection could not be verified; will retry on the next village cycle')
            break
        try:
            outcome = perform_wall_upgrade(dev, v, st, use_gold=use_gold, use_elixir=not use_gold)
        except _WallScreenUnavailable:
            print('[WALL] ADB returned only blank frames while checking wall controls or price')
            break
        if outcome == 'aborted':
            break
    if _no_walls_until > time.time():
        print('[WALL]No upgradeable walls, skipping wall upgrades until '
              + time.strftime('%H:%M', time.localtime(_no_walls_until)))
    close_home_menu_and_reset(dev, v)
    print('[WALL]Wall upgrades finished')
    return None
