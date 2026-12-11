# Reconstructed from Pyarmor-decrypted bytecode (actions, Python 3.10).
import random
import time
from core import fixed_points as fp
from core.fixed_points import (
    RETURN_HOME_REGION,
    WINDOW_CLOSE_REGION,
    WELCOME_BACK_TITLE_REGION,
    WELCOME_BACK_OKAY_REGION,
    REWARD_HIT_AREA,
    STREAK_REWARD_CHEST_REGION,
    REWARD_TEXT_REGION,
    BATTLE_BAKE_CONTINUE_REGION,
)


def _has_red_close_background(crop):
    if crop is None or crop.size == 0:
        return False
    b, g, r = crop[:, :, 0], crop[:, :, 1], crop[:, :, 2]
    return float(((r > 170) & (g < 90) & (b < 90)).mean()) >= fp.HOME_MENU_OPEN_MIN_RED_FRACTION


def is_home_menu_open(screen):
    if screen is None:
        return False
    x1, y1, x2, y2 = fp.HOME_MENU_OPEN_CHECK_REGION
    return _has_red_close_background(screen[y1:y2, x1:x2])


def find_red_close_button(vision, screen):
    # Find the red X anywhere in an 860x732 frame; return its ADB coordinates.
    key = 'upgrade_window_close'
    if screen is None or screen.shape[:2] != (732, 860) or key not in vision.templates:
        return None
    pos = vision.match_template(screen, key, 0.88)
    if pos is None:
        return None
    x, y = pos
    tpl = vision.templates[key]
    w, h = tpl['w'], tpl['h']
    left, top = x - w // 2, y - h // 2
    if _has_red_close_background(screen[top:top + h, left:left + w]):
        return pos
    return None


def close_home_menu(adb, vision=None):
    v = vision
    if v is not None and not is_home_menu_open(v.grab()):
        return
    click_point(adb, fp.HOME_MENU_CLOSE)
    time.sleep(0.5)


def close_home_menu_and_reset(adb, vision):
    from emulator.ui2_zoom import zoom_out_home
    close_home_menu(adb, vision)
    zoom_out_home(vision)
    time.sleep(0.3)
    click_point(adb, fp.SAFE_CLOSE_POINT)
    time.sleep(0.4)


def claim_home_star_bonus(adb, vision, screen):
    """Tap Claim only on the identified 860x732 Star Bonus reward screen."""
    if getattr(screen, 'shape', ())[:2] != (732, 860):
        return False
    if not vision.match_template(screen, 'home_star_bonus_title', 0.88, region=(165, 150, 700, 235)):
        return False
    button = vision.match_template(screen, 'home_star_bonus_claim', 0.88, region=(288, 482, 573, 600))
    if not button:
        print('[HOME] Star Bonus screen visible, but Claim did not match')
        return False
    print(f'[HOME] Star Bonus Received: Claim at {button}')
    click_point_raw(adb, button)
    vision.home_claim_pending = True
    time.sleep(0.9)
    return True


def dismiss_home_star_bonus(adb, vision, timeout=3.0):
    v = vision
    deadline = time.time() + timeout
    while time.time() < deadline:
        screen = v.grab()
        if claim_home_star_bonus(adb, v, screen):
            return True
        if getattr(screen, 'shape', ())[:2] != (732, 860) and v.match_template(screen, 'home_star_bonus', 0.85):
            print('[HOME]Star bonus received, tapping Okay')
            click_point(adb, fp.HOME_STAR_BONUS_OKAY)
            time.sleep(1.0)
            dismiss_home_popups(adb, vision)
            return True
        time.sleep(0.5)
    # UPDATE (Clash of Titans, 16 Nov 2026): the Star Bonus now pays out in milestones (Snack Packs at
    # 2 and 5 stars, loot into the Clan Castle Treasury); close a window that leaves open with its X.
    return dismiss_home_popups(adb, vision) is not None


def tap_return_home(adb, vision):
    """Battle end screen: tap Return Home where it actually is (the update adds an emote picker to the
    victory screen, which may move it), falling back to the classic position."""
    pos = vision.match_template(vision.grab(), 'return_home', 0.8, region=RETURN_HOME_REGION)
    click_point(adb, pos if pos else fp.BATTLE_RETURN_HOME_BUTTON)
    return bool(pos)


# UPDATE (seen 20 Nov): "Welcome Back Chief! / While you were away..." opens at login (e.g. "Your
# Village was Attacked"). It has no close X, only a green Okay. The window is recognised by its title,
# so this Okay cannot be the Okay of a confirmation dialog.
#
# 860x732: measured on the real popup (3 Dec) - the title sits at y 140..186 / x 250..620 and the
# green Okay at x 387..495 / y 518..564. Templates cut from that frame score 1.0000 in these
# regions and below 0.62 on other screens. The Okay is only tapped where the template matches:
# a guessed point on a dialogue can confirm a gem purchase.


def dismiss_welcome_back(adb, vision, screen=None):
    """Tap Okay on the "Welcome Back Chief!" window. True when the window was there."""
    if not vision.templates.get('welcome_back'):
        return False
    if screen is None:
        screen = vision.grab()
    if not vision.match_template(screen, 'welcome_back', 0.8, region=WELCOME_BACK_TITLE_REGION):
        return False
    okay = None
    if vision.templates.get('welcome_back_okay'):
        okay = vision.match_template(screen, 'welcome_back_okay', 0.8, region=WELCOME_BACK_OKAY_REGION)
    if not okay:
        # Never tap a guessed point: a wrong tap on a dialogue can confirm a gem purchase.
        print('[HOME]Welcome Back window, but its Okay was not found - leaving it')
        return False
    print('[HOME]Welcome Back window, tapping Okay')
    click_point(adb, okay)
    time.sleep(1.0)
    return True


def dismiss_home_popups(adb, vision, rounds=3):
    """Close windows over the home village: the red close X, and the Okay of the Welcome Back window.
    Returns 'close', 'okay', 'star_bonus' or None.
    A generic green Okay is deliberately NOT tapped: across 737 saved screens it matched confirmation
    dialogs ("End battle?", "Remove challenge?"), and an Okay can confirm spending gems."""
    tapped = None
    for _ in range(rounds):
        screen = vision.grab()
        if claim_home_star_bonus(adb, vision, screen):
            return 'star_bonus'
        if (getattr(vision, 'home_claim_pending', False) is True
                and getattr(screen, 'shape', ())[:2] == (732, 860)
                and (find_streak_reward_chest(vision, screen) or looks_like_snack_table(screen))
                and village_buttons_hidden(vision, screen)
                and resolve_reward_scene(adb, vision, allow_hits=True)):
            return 'star_bonus_followup'
        if dismiss_welcome_back(adb, vision, screen=screen):
            tapped = 'okay'
            continue
        if getattr(vision, 'compact_display', False):
            close, tap = find_red_close_button(vision, screen), click_point_raw
        else:
            close = vision.match_template(screen, 'upgrade_window_close', 0.6, region=WINDOW_CLOSE_REGION)
            tap = click_point
        if close:
            print('[HOME]Window over the village, tapping its close X')
            tap(adb, close)
            tapped = 'close'
            time.sleep(1.0)
            continue
        break
    return tapped


# UPDATE (Clash of Titans): a Star Bonus Snack Pack opens on a full-screen scene (kitchen table, no
# village buttons): tap the pack a few times, the snack appears, then a green Continue button closes it.
# It is the same Continue button as on the chest screen, so the chest template finds it.
REWARD_CONTINUE_SCALES = [1.0, 0.97, 0.94, 0.9, 0.86, 0.82, 0.78, 0.74, 1.04, 1.08]
# Measured on 860x732: the chest sits at x 330..510, y 255..425 â€” the old box was the empty
# right half of the table, so every "tap the pack" hit nothing.
REWARD_PACK_TAPS = 6                        # maximum taps per reveal pass


# 860x732 screen. The Continue button of a reward scene sits in the lower middle.
REWARD_TEXT_SCALES = [1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8]


def find_continue_button(vision):
    """Green Continue button: the whole button first, then just its lettering (any button width)."""
    pos = None
    # The 860x732 Battle Bake button can start at y=516, above the text region.
    if vision.templates.get('gift_continue'):
        pos = vision.match_template_region_multiscale(BATTLE_BAKE_CONTINUE_REGION, 'gift_continue', 0.8,
                                                     scales=[1.0, 0.95, 1.05, 0.9, 1.1])
        if pos:
            return pos
    # the Snack Pack / Battle Bake reward (20 Nov: its Continue is ~15 % bigger than the chest one and
    # neither older picture reached 0.7 on it)
    if vision.templates.get('snack_continue'):
        pos = vision.match_template_region_multiscale(REWARD_TEXT_REGION, 'snack_continue', 0.8,
                                                      scales=[1.0, 0.95, 0.92, 0.9, 0.87, 0.84, 0.8])
        if pos:
            return pos
    if vision.templates.get('chest_continue'):
        pos = vision.match_template_region_multiscale(fp.CHEST_CONTINUE_SEARCH_REGION, 'chest_continue', 0.8,
                                                      scales=REWARD_CONTINUE_SCALES)
    if not pos and vision.templates.get('card_continue'):
        pos = vision.match_template_region_multiscale(REWARD_TEXT_REGION, 'card_continue', 0.8,
                                                      scales=REWARD_TEXT_SCALES)
    return pos


def looks_like_snack_table(screen):
    """The Snack Pack scene is a wooden kitchen table filling the screen: in the video of the update
    87-91 % of the middle band is wood-coloured; no other saved game screen gets above 52 %."""
    import cv2
    h, w = screen.shape[:2]
    band = cv2.cvtColor(screen[int(h * 0.50):int(h * 0.80), int(w * 0.10):int(w * 0.90)], cv2.COLOR_BGR2HSV)
    wood = (band[..., 0] >= 6) & (band[..., 0] <= 24) & (band[..., 1] >= 90) & (band[..., 2] >= 70)
    return float(wood.mean()) >= 0.68


def find_streak_reward_chest(vision, screen):
    if screen is None:
        return None
    return vision.match_template(screen, 'streak_reward_chest', 0.88,
                                 region=STREAK_REWARD_CHEST_REGION)


def village_buttons_hidden(vision, screen):
    """True when no home-village button is on screen at all, lit or dimmed: a full-screen scene, not a
    window over the village (a window leaves the dimmed buttons visible round it)."""
    from vision.vision import HOME_MARKERS
    return not any(vision.match_template(screen, key, 0.7, region=region) for key, region in HOME_MARKERS)


def resolve_reward_scene(adb, vision, allow_hits=False):
    """Full-screen reward scene (Snack Pack, chest): tap Continue when it is there; with allow_hits,
    tap the pack on the Snack Pack table a few times to open it first.
    Returns 'continue', 'hit' or None (nothing done)."""
    # Several rewards can follow each other, and a resumed chest may already be partway open.
    done = None
    pos = None
    x1, y1, x2, y2 = REWARD_HIT_AREA
    deadline = time.time() + 30.0
    quiet = 0                                    # looks in a row with nothing to tap
    while pos or (time.time() < deadline and quiet < 6):
        pos = pos or find_continue_button(vision)
        if pos:
            print('[HOME]Reward screen, tapping Continue')
            click_point(adb, pos)
            time.sleep(0.8)
            done, quiet = 'continue', 0
            pos = None
            continue
        if not allow_hits:
            break
        screen = vision.grab()
        if vision.is_home_village():
            break
        chest_pos = find_streak_reward_chest(vision, screen)
        if ((not chest_pos and not looks_like_snack_table(screen))
                or not village_buttons_hidden(vision, screen)
                or vision.is_in_battle() or vision.is_battle_end()):
            if done is None:
                break                            # not a reward scene at all
            quiet += 1                           # between two rewards (flash, fade): look again
            time.sleep(0.4)
            continue
        if done != 'hit' or quiet == 0:
            print('[HOME]Snack Pack screen, tapping the pack to open it')
        # A streak chest usually needs five or six taps. Stop tapping it when Continue appears.
        for _ in range(REWARD_PACK_TAPS):
            point = chest_pos or (random.randint(x1, x2), random.randint(y1, y2))
            click_point(adb, point)
            time.sleep(random.uniform(0.18, 0.3))
            if chest_pos:
                pos = find_continue_button(vision)
                if pos:
                    break
        done = done or 'hit'
        quiet += 1 if done == 'continue' else 0
        if not pos:
            time.sleep(0.5)
    return done


def click_point(adb, pos):
    x, y = pos
    adb.tap(x, y)


def click_point_raw(adb, pos):
    x, y = pos
    adb.tap_raw(x, y)


def scroll_down(adb):
    adb.swipe(*fp.ARMY_LIST_SCROLL_DOWN)


def scroll_up(adb):
    adb.swipe(*fp.ARMY_LIST_SCROLL_UP)


def wait_for_chest_continue(vision, timeout=10.0, poll_interval=0.3):
    v = vision
    deadline = time.time() + timeout
    while time.time() < deadline:
        if v.templates.get('chest_continue'):
            match = v.match_template_region_multiscale(
                fp.CHEST_CONTINUE_SEARCH_REGION,
                'chest_continue',
                fp.CHEST_CONTINUE_MATCH_THRESHOLD,
                scales=[1.0, 0.97],
            )
            if match:
                return match
        time.sleep(poll_interval)
    return None


def resolve_chest_reward_sequence(vision, tap_fn, save_screenshot_fn=None):
    tap = tap_fn
    save_shot = save_screenshot_fn
    time.sleep(1)
    match = None
    deadline = time.time() + 20.0
    while time.time() < deadline:
        match = wait_for_chest_continue(vision, timeout=0.1, poll_interval=0.1)
        if match:
            break
        # Tap random spots in the middle of the screen to skip the chest animation.
        for _ in range(3):
            tap(random.randint(*fp.LEGACY_TREASURE_ANIMATION_TAP_X), random.randint(*fp.LEGACY_TREASURE_ANIMATION_TAP_Y))
            time.sleep(0.1)
    if match:
        if save_shot:
            save_shot()
        tap(*match)
    else:
        if save_shot:
            save_shot()
        tap(*fp.EVENT_CHEST_CONTINUE_BUTTON)
    time.sleep(1)
