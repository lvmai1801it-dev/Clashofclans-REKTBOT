# Reconstructed from Pyarmor-protected bytecode (main.dis.txt, Python 3.10).
# Local variable names are reconstructed; globals/attributes/strings are original.
from startup import get_selected_emulator, start_adb, ensure_emulator_config_ready
import adb
import time
import threading
from vision import Vision
from stats import Stats
from profiles.profile_manager import ProfileManager
from profiles.config_manager import ConfigManager
from clangames import ClanGames
import control
from control import BotControl
from adb import tap, swipe, save_treasure_screenshot
import actions
from actions import resolve_chest_reward_sequence
import fixed_points as fp
from error_popup_watcher import ErrorPopupWatcher
import farming
import recovery
import new_ui_intro

# RECON: the module body uses STORE_GLOBAL for the names below, which implies a
# module-level `global` declaration in the original source.
global active_config, active_profiles, last_profile_switch, current_profile_index
global loot_full_confirmed_profiles, pending_under_attack_check

PACKAGE = 'com.supercell.clashofclans'
MAX_STARTUP_RELAUNCHES = 3         # then stop with a clear message (e.g. the game needs an update)
LAUNCH_GRACE_SECONDS = 90          # a just-launched game may sit on splash / loading screens this long
MAX_HANDOFF_RECOVERIES = 3         # then stop: a broken OCR must not become a recovery loop
GLOBAL_STATS = None
GLOBAL_VISION = None
MAIN_DEBUG = False
active_config = {}
active_profiles = []
last_profile_switch = None
current_profile_index = 0
loot_full_confirmed_profiles = set()
pending_under_attack_check = True
# Result of the last post-switch check of the account that is playing now.
#   'ready'        - the current account's own HUD was read twice and agreed
#   'builder_base' - BB_ONLY, so no home HUD is expected
#   'unconfirmed'  - the switch happened but the account's counters were never read
# farm_home_gate() blocks the home-village handoff while this is not 'ready'.
profile_handoff = 'unconfirmed'
# Recoveries spent on one unconfirmed handoff. Bounded so a broken OCR cannot turn into a
# recovery loop; reset as soon as a confirmation succeeds.
handoff_recoveries = 0
runtime_recovery_state = {'active_profile': '__global__', 'mode': 'startup', 'updated_at': 0.0}
REQUIRED_ERROR_TEMPLATES = (
    'error_rating', 'error_rating_button',
    'error_client', 'error_client_button',
    'error_connection', 'error_connection_button',
    'error_device', 'error_device_button',
    'error_inactivity', 'error_inactivity_button',
)


def apply_config(cfg):
    for key, value in cfg.items():
        globals()[key] = value


def _set_runtime_recovery_state(profile=None, mode=None):
    if profile is not None:
        runtime_recovery_state['active_profile'] = profile
    if mode is not None:
        runtime_recovery_state['mode'] = mode
    runtime_recovery_state['updated_at'] = time.time()


def _get_runtime_recovery_profile():
    profile = runtime_recovery_state.get('active_profile')
    if profile and profile != '__global__':
        return profile
    if active_profiles and 0 <= current_profile_index < len(active_profiles):
        return active_profiles[current_profile_index]
    return None


def stop_error_popup_watchdog_for_cleanup():
    vision = globals().get('GLOBAL_VISION')
    stop_event = getattr(vision, '_error_popup_thread_stop', None) if vision else None
    if stop_event is not None:
        stop_event.set()
    watcher = getattr(vision, '_error_popup_watcher', None) if vision else None
    if watcher is not None:
        try:
            watcher.stop()
        except Exception:
            pass
    thread = getattr(vision, '_error_popup_thread', None)
    if thread is not None and thread is not threading.current_thread() and thread.is_alive():
        thread.join(timeout=2)


def pause_if_needed():
    adb.check_stop()
    vision = globals().get('GLOBAL_VISION')
    process_events = getattr(vision, 'process_error_popup_events', None) if vision else None
    if callable(process_events):
        process_events()
    while control.BotControl.paused:
        if callable(process_events):
            process_events()
        time.sleep(0.2)
    # 'Another device is connecting' hold: wait here until the popup handler reconnects (or Stop).
    while control.BotControl.hold_until and control.BotControl.running:
        if callable(process_events):
            process_events()
        time.sleep(0.5)
    adb.check_stop()


def device_conflict_wait_seconds():
    """How long to leave the village to the other device before reconnecting (setting, minutes)."""
    try:
        minutes = float(active_config.get('DEVICE_CONFLICT_WAIT_MINUTES', 2))
    except (TypeError, ValueError):
        minutes = 2.0
    return max(0.0, minutes) * 60.0


def _warn_missing_error_templates(vision):
    missing = [name for name in REQUIRED_ERROR_TEMPLATES if name not in vision.templates]
    if missing:
        print(f'[WATCHDOG] Missing popup templates: {missing}')


def wait_for_village_under_attack_to_clear(vision, max_wait_seconds=180, poll_interval_seconds=5):
    under_attack = vision.match_template(vision.grab(), 'village_under_attack', 0.85)
    if not under_attack:
        return
    print('[MAIN]Village under attack, waiting until finish')
    deadline = time.time() + max_wait_seconds
    while time.time() < deadline:
        time.sleep(poll_interval_seconds)
        still_attacked = vision.match_template(vision.grab(), 'village_under_attack', 0.85)
        if not still_attacked:
            return


def _handle_return_bonus(vision, settle_frame=None):
    if settle_frame is None:
        settle_frame = vision.grab()
    region = fp.RETURN_BONUS_REGION
    claim = vision.match_template(settle_frame, 'claim_daily', 0.85, region=region)
    if not claim:
        return None
    print('[MAIN]Return bonus detected, claiming daily reward')
    tap(*fp.RETURN_BONUS_OPEN_POINT)
    time.sleep(0.8)
    tap(*fp.RETURN_BONUS_CLAIM_POINT)
    time.sleep(0.6)
    tap(*fp.RETURN_BONUS_CLOSE_POINT)
    time.sleep(0.8)
    return 'return_bonus'


def run_pre_home_village_checks(vision, settle_frame=None, maintenance_wait_seconds=0):
    if settle_frame is None:
        settle_frame = vision.grab()

    if vision.match_template(settle_frame, 'maintenance_break', 0.85):
        if maintenance_wait_seconds > 0:
            print('[STARTUP]Maintenance break detected, waiting')
            time.sleep(maintenance_wait_seconds)
        else:
            print('[MAIN]Maintenance break detected during settle')
        return 'maintenance_break'

    # UPDATE (20 Nov): the "Welcome Back Chief!" window at login has only an Okay; without this the
    # bot waited out the launch grace period and relaunched the game.
    from actions import dismiss_welcome_back
    if dismiss_welcome_back(adb, vision, settle_frame):
        return 'welcome_back'

    if actions.find_streak_reward_chest(vision, settle_frame):
        if actions.resolve_reward_scene(adb, vision, allow_hits=True):
            return 'streak_reward'

    event_dialog = vision.match_template(settle_frame, 'event_dialog', 0.85)
    if event_dialog:
        import new_ui_intro as intro_mod
        if intro_mod.run_new_ui_intro_if_present(vision):
            return 'new_ui'
        print('[MAIN]Event dialog detected, dismissing')
        for _ in range(10):
            if intro_mod.run_new_ui_intro_if_present(vision):
                return 'new_ui'
            tap(*fp.SAFE_CLOSE_POINT)
            time.sleep(0.5)
        card_continue = None
        if vision.templates.get('card_continue'):
            card_continue = vision.match_template(vision.grab(), 'card_continue', 0.85)
        if card_continue:
            print('[MAIN]Card detected, continuing')
            tap(*card_continue)
            time.sleep(0.5)
        return 'event_dialog'

    piggy = None
    if vision.templates.get('piggy_bank'):
        piggy = vision.match_template(settle_frame, 'piggy_bank', 0.85)
    if piggy:
        print('[MAIN]Piggy bank detected, tapping through')
        for _ in range(4):
            tap(*fp.PIGGY_BANK_CONTINUE_POINT)
            time.sleep(0.4)
        return 'piggy_bank'

    card = None
    if vision.templates.get('card_screen'):
        card = vision.match_template(settle_frame, 'card_screen', 0.85)
    if card:
        print('[MAIN]Card detected, tapping through')
        for _ in range(3):
            tap(int(card[0]), int(card[1]))
            time.sleep(0.4)
        time.sleep(2)
        card_continue = None
        if vision.templates.get('card_continue'):
            card_continue = vision.match_template(vision.grab(), 'card_continue', 0.85)
        if card_continue:
            print('[MAIN]Continuing')
            tap(*card_continue)
            time.sleep(0.5)
        return 'card_open'

    chest = vision.find_treasure_chest()
    if chest:
        print('[TREASURE]Chest detected, opening')
        resolve_chest_reward_sequence(vision, tap, save_treasure_screenshot)
        return 'treasure_chest'

    bonus = _handle_return_bonus(vision, settle_frame=settle_frame)
    if bonus:
        return bonus
    return None


def _ensure_mode_screen(vision, cfg):
    """Put the bot on the village the effective config wants. Returns a screen tag.

    Called AFTER the profile config is merged, because BB_ONLY lives in the profile config and
    the preflight at Start cannot know it.

    Tags:
      'builder_base' - BB_ONLY is on; the Builder Base is the right place. The home HUD is never
                       required and the farm loop's BB branch takes over (it sails there itself
                       if the game is still on a loading screen).
      'home'         - home farming: the bot is on (or was returned to) the home village.
      'bb_stuck'     - home farming but the boat could not leave the Builder Base.
      'unknown'      - neither screen recognised yet; the caller's own wait loop continues.
    """
    if bool((cfg or {}).get('BB_ONLY', False)):
        # Deliberately before any screen check: with BB_ONLY the bot must not be taken off the
        # Builder Base, and must not wait for a home HUD it will never use.
        frame = vision.grab()
        on_bb = frame is not None and vision.is_on_builder_base(frame)
        print(f'[STARTUP] BB_ONLY is on: staying on the Builder Base'
              f'{" (already there)" if on_bb else " (the BB flow will sail there)"}')
        return 'builder_base'
    frame = vision.grab()
    at_bb = frame is not None and vision.is_on_builder_base(frame)
    if at_bb:
        import builder_base
        print('[STARTUP] Builder Base with BB_ONLY off: going home')
        if not builder_base.go_home(vision):
            print('[STARTUP] Could not leave the Builder Base, recovering')
            return 'bb_stuck'
        return 'home'
    if frame is not None and vision.is_home_village(frame):
        return 'home'
    # Neither: let the caller's own wait loop handle loading / dialogs.
    return 'unknown'


def _set_profile_handoff(status, profile=None):
    """Record whether the account on screen was confirmed for the mode it will run in."""
    global profile_handoff, handoff_recoveries
    profile_handoff = status
    if status in ('ready', 'builder_base'):
        handoff_recoveries = 0
    if profile is not None:
        print(f'[PROFILE] handoff={status} profile={profile}')


def _home_handoff_blocked(cfg):
    """True while home farming must not start because the account was never confirmed.

    BB_ONLY does not read the home HUD at all, so it is never blocked. Everything else needs
    status 'ready', which only _confirm_profile_ready() sets after two agreeing readings of
    the current account's own counters.
    """
    if (cfg or {}).get('BB_ONLY', False):
        return False
    return profile_handoff != 'ready'


def _confirm_handoff(vision, name, mode_screen):
    """Shared post-switch step: confirm the current account and record whether farming may start.

    Identity comes from profile_manager.switch_to_profile() having returned True (it waits for
    the account to load); this step only proves that the HUD on screen is readable and stable
    twice, so the numbers handed to the farm loop belong to the account that is now playing.
    """
    if mode_screen == 'builder_base':
        # BB mode needs no home HUD; the BB flow sails there itself.
        print(f'[PROFILE] {name}: BB mode, no home counters required')
        _set_profile_handoff('builder_base', name)
        return True
    ready = _confirm_profile_ready(vision, builder_base=False)
    if ready['status'] == 'ready':
        print(f'[PROFILE] {name} ready: gold={ready["gold"]!r} '
              f'elixir={ready["elixir"]!r} dark={ready["dark"]!r} '
              f'builders={ready["builders"]!r}')
        _set_profile_handoff('ready', name)
        return True
    print(f'[PROFILE] {name}: village not confirmed after the switch '
          f'({ready["status"]}), home farming stays blocked')
    _set_profile_handoff('unconfirmed', name)
    return False


def _confirm_profile_ready(vision, timeout=15.0, builder_base=False):
    """Confirm the account that was just loaded really is on screen, and read its counters.

    Shared by both switch paths (start_profile at Start and the periodic rotation) so neither
    can log 'ready' from a stale frame or from the account that just left.

    Every number comes from a frame grabbed here, never from state read before the switch.
    Two consecutive home reads must agree: while the game reloads the old account the HUD can
    still be on screen for a moment, and a single read would then be attributed to the new
    account.

    Returns a dict:
      {'status': 'ready'|'no_village'|'no_counters'|'builder_base',
       'gold', 'elixir', 'dark', 'builders'}
    status is 'ready' only when the required counters were actually read. Gold and elixir are
    required; 0 is a valid balance, only None means "unreadable". Dark is optional (a village
    without a Dark Elixir storage never gets a number). Builders may be None: callers that
    upgrade check it themselves and must defer rather than treat None as 0.
    """
    last = {'status': 'no_village', 'gold': None, 'elixir': None, 'dark': None, 'builders': None}
    previous = None
    settle = time.monotonic() + timeout
    while True:
        frame = vision.grab()
        if frame is not None:
            if builder_base:
                at_bb = getattr(vision, 'is_on_builder_base', None)
                if callable(at_bb) and at_bb(frame):
                    last = {'status': 'builder_base', 'gold': None, 'elixir': None,
                            'dark': None, 'builders': None}
                    return last
            if vision.is_home_village(frame):
                gold, elixir, dark = vision.read_loot(frame)
                if gold is not None and elixir is not None:
                    if (gold, elixir, dark) == previous:
                        # Stable across two frames: this is the account's real HUD, not a
                        # half-reloaded one.
                        builders = vision.read_builders_free(frame)
                        return {'status': 'ready', 'gold': gold, 'elixir': elixir,
                                'dark': dark, 'builders': builders}
                    previous = (gold, elixir, dark)
                    last = {'status': 'no_counters', 'gold': gold, 'elixir': elixir,
                            'dark': dark, 'builders': None}
                else:
                    previous = None
                    last = {'status': 'no_counters', 'gold': gold, 'elixir': elixir,
                            'dark': dark, 'builders': None}
            else:
                previous = None
                last = {'status': 'no_village', 'gold': None, 'elixir': None,
                        'dark': None, 'builders': None}
        if time.monotonic() >= settle:
            return last
        time.sleep(1.0)


def check_and_switch_profile_if_needed(profile_manager, adb, vision, global_config, recovery,
                                       clan_games=None, force=False):
    global current_profile_index, last_profile_switch, pending_under_attack_check, active_config
    if not (active_config.get('MULTI_VILLAGE_ENABLED', False) and active_profiles and last_profile_switch):
        return False
    now = time.time()
    interval = active_config.get('VILLAGE_SWITCH_MINUTES', 30) * 60
    elapsed = int(now - last_profile_switch)
    if MAIN_DEBUG:
        print(f'[PROFILE TIMER]Elapsed: {elapsed}s / Interval: {interval}s (Need {interval - elapsed}s more)')
    if force or now - last_profile_switch >= interval:
        if not force:
            print(f'[PROFILE] Max play time reached ({elapsed / 60:.1f}m >= {interval / 60:.0f}m), forcing profile switch')
        # Advance the index only AFTER the switch succeeds: bumping it first skipped an
        # account entirely whenever the switch failed (the counter had already moved on).
        next_index = (current_profile_index + 1) % len(active_profiles)
        next_profile = active_profiles[next_index]
        _set_runtime_recovery_state(profile=next_profile)
        print(f'[PROFILE]Switching to {next_profile}')
        if not profile_manager.switch_to_profile(next_profile):
            recovery.run(adb, vision, pause_if_needed)
            # Do NOT reset the play timer here: the switch FAILED, so the same account keeps
            # playing. Resetting made it look freshly started and granted another full
            # interval (seen 5 Dec: accounts ran 6 min and 18 min instead of 40).
            pending_under_attack_check = True
            return True
        current_profile_index = next_index
        # The storages belong to the account that just left: drop the sticky "full" flags or
        # the next account inherits them and never attacks.
        state = getattr(vision, '_storage_state', None)
        if state is not None:
            try:
                state.reset()
            except Exception:
                pass
        profile_config = ConfigManager().load(next_profile)
        merged = global_config.copy()
        merged.update(profile_config)
        active_config = merged
        apply_config(active_config)
        vision.apply_runtime_config(active_config)
        BotControl.emit_config(active_config, next_profile)
        if clan_games:
            clan_games.active_config = active_config
        if clan_games:
            clan_games.cached_cg_super = None
            clan_games.cg_super_selected = False
            clan_games.cached_cg_edit_challenge = None
            clan_games.cg_army_temp_active = False
            clan_games.cg_army_restore_pending = False
        last_profile_switch = time.time()
        pending_under_attack_check = True
        # The new profile has its own BB_ONLY: put the bot on the screen that profile wants
        # before confirming anything (a profile that farms home must not be left on the BB).
        mode_screen = _ensure_mode_screen(vision, active_config)
        print(f'[PROFILE] {next_profile} mode screen: {mode_screen}')
        if mode_screen == 'bb_stuck':
            recovery.run(adb, vision, pause_if_needed)
            return True
        # Confirm the NEW account is really on screen and read its counters. Anything read
        # before the switch belongs to the account we just left and must not drive decisions.
        _confirm_handoff(vision, next_profile, mode_screen)
        return True
    return False


def _disable_unmigrated_chores():
    """Village chores whose 1600 taps/templates were never re-cut for 860. Tapping a 1600 point
    on the 860 screen can land on any building (the helper hut spends gems), so they stay off."""
    for name in ('collect', 'helperhut', 'supertroop', 'obstacles', 'rewards', 'donate'):
        try:
            mod = __import__(name)
        except Exception:
            continue
        if getattr(mod, '_COMPACT_DISABLED', False):
            continue
        mod._COMPACT_DISABLED = True
        mod.due = lambda *a, **k: False
        mod.run = lambda *a, **k: None
        print(f'[860x732] {name} paused until its coordinates/templates are migrated.')


def _inactivity_dialog(vision, frame):
    """Tap target of the 'You have been disconnected due to inactivity' dialog, else None.

    It dims the whole village, so it looks like a covered HUD: it has to be recognised on its
    own and dismissed by its RELOAD GAME button, not by Back.
    """
    if frame is None:
        return None
    region = fp.INACTIVITY_DIALOG_REGION
    title = (vision.match_template(frame, 'error_inactivity', 0.9, region=region)
             or vision.match_template(frame, 'error_inactivity1', 0.9, region=region))
    if not title:
        return None
    return vision.match_template(frame, 'error_inactivity_button', 0.9, region=region)


def _check_compact_display(vision=None):
    """Wait until the 860x732 home village is genuinely ready. Returns (ready, reason).

    ready  - True only when the HUD was confirmed AND two loot reads agreed. Seeing the village
             is not enough: read_loot() can return (None, None, None) while AutoItOcr is still
             warming up, and the farm loop would then attack on garbage thresholds.
    reason - short machine tag for the caller's log: 'ready', 'counters', 'lost_home',
             'battle_menu', 'builder_base', 'loading', 'not_home', 'timeout'.

    vision is passed in from main() so the same Vision (one template load, one OCR load) is
    reused: the old code built a throw-away Vision here and main() built another one right
    after, doubling startup time and leaving two template sets alive.
    """
    if vision is None:
        vision = Vision(display_size=(860, 732))
    print(f'[860x732] Loaded {len(vision.templates)} UI templates from {vision.template_dir}.')
    if not adb.is_app_in_foreground(PACKAGE):
        print('[860x732] Opening Clash of Clans.')
        adb.launch_app(PACKAGE)
        deadline = time.monotonic() + 20
    else:
        deadline = time.monotonic() + 3
    reloaded = False
    loading_seen = False
    home_seen = False
    home_lost = False
    bb_seen = False
    menu_seen = False
    reward_seen = False
    previous_resources = None
    loop_started = time.monotonic()
    # Hard cap so a flickering HUD cannot keep extending the per-home deadline forever.
    hard_deadline = loop_started + 120
    reason = 'timeout'
    while True:
        t_capture = time.monotonic()
        frame = vision.grab()
        capture_ms = (time.monotonic() - t_capture) * 1000
        t_detect = time.monotonic()
        # is_home_village() also matches the Builder Base (shared Shop/chat markers, and the BB
        # resource bar sits in the same place), so exclude it explicitly. Without this the BB
        # HUD is reported as "home resources" and startup declares the home village ready.
        on_bb = vision.is_on_builder_base(frame)
        at_home = vision.is_home_village(frame) and not on_bb
        detect_ms = (time.monotonic() - t_detect) * 1000
        if not at_home:
            # The HUD left before the counters settled: any earlier 'home seen' is stale and must
            # not be used to report ready (case c).
            if home_seen:
                print('[860x732] Home HUD disappeared before the counters settled, waiting again')
                home_seen = False
                home_lost = True
            previous_resources = None
        if at_home:
            if not home_seen:
                print(f'[860x732] Home village detected (capture {capture_ms:.0f} ms, '
                      f'detect {detect_ms:.0f} ms).')
                home_seen = True
                deadline = max(deadline, time.monotonic() + 5)
            t_ocr = time.monotonic()
            resources = vision.read_loot(frame)
            gold, elixir, dark = resources
            ocr_ms = (time.monotonic() - t_ocr) * 1000
            # 0 is a real balance; only None means "could not read". Dark is optional on a village
            # that has no Dark Elixir storage, so it may stay None and is not required here.
            if gold is not None and elixir is not None and resources == previous_resources:
                print(f'[860x732] Home resources: gold {gold:,}, elixir {elixir:,}, '
                      f'dark {dark:,}.' if dark is not None else
                      f'[860x732] Home resources: gold {gold:,}, elixir {elixir:,}.')
                print(f'[860x732] Ready after {time.monotonic() - loop_started:.1f}s '
                      f'(capture {capture_ms:.0f} ms, detect {detect_ms:.0f} ms, '
                      f'ocr {ocr_ms:.0f} ms this pass)')
                reason = 'ready'
                break
            previous_resources = resources
        elif vision.match_template(frame, 'attack_screen_confirm', 0.9,
                                   region=fp.BATTLE_MENU_HEADER_REGION):
            # The Battle menu is open: it is not a ready village. Report it so the caller can
            # close the menu and retry instead of handing a menu to the farm loop.
            print('[860x732] Multiplayer menu detected. Close it to check village resources.')
            reason = 'battle_menu'
            break
        elif not reloaded and _inactivity_dialog(vision, frame) is not None:
            # Checked before the generic "window covering the village" branch: the inactivity
            # dialog also dims the HUD, and adb.back() does not dismiss it - only its RELOAD
            # GAME button does (seen live 7 Dec: Back left the dialog up and startup timed out).
            button = _inactivity_dialog(vision, frame)
            adb.tap_raw(*button)
            print('[860x732] Inactivity dialog detected. Reloading Clash of Clans.')
            reloaded = True
            deadline = time.monotonic() + 45
        elif actions.is_home_menu_open(frame) or vision.village_covered(frame):
            # A menu (Build, shop, ...) is on top of the village: is_home_village() says no
            # because the HUD is dimmed. Close it instead of reporting the village missing.
            if not menu_seen:
                print('[860x732] Window covering the village detected, closing it.')
                menu_seen = True
            if actions.is_home_menu_open(frame):
                actions.close_home_menu(adb, vision)
            else:
                adb.back()
            time.sleep(1.0)
        elif (not reward_seen
              and (actions.looks_like_snack_table(frame)
                   or actions.find_streak_reward_chest(vision, frame))
              and actions.village_buttons_hidden(vision, frame)
              and actions.resolve_reward_scene(adb, vision, allow_hits=True) == 'continue'):
            # Snack Pack / chest scene hides the HUD and would otherwise time out as
            # "village not detected"; work through it, then keep waiting for the HUD.
            # Gated on the frame we already have: resolve_reward_scene grabs and taps for up to
            # 30 s, so it must not run on every non-village frame.
            reward_seen = True
            print('[860x732] Reward Continue tapped. Waiting for the home village.')
            deadline = max(deadline, time.monotonic() + 20)
        elif vision.match_template(frame, 'app_loading', 0.88, region=fp.LOADING_LABEL_REGION):
            if not loading_seen:
                print('[860x732] Loading screen detected. Waiting for the game.')
                loading_seen = True
                deadline = max(deadline, time.monotonic() + 45)
        elif vision.is_on_builder_base(frame):
            # Mode is not known yet at this point; main() decides after loading the profile
            # (BB_ONLY). Report it instead of sailing home here.
            if not bb_seen:
                print('[860x732] Builder Base detected at startup (mode decided after profile load).')
                bb_seen = True
            reason = 'builder_base'
            break
        if time.monotonic() >= deadline or time.monotonic() >= hard_deadline:
            if home_seen:
                print('[860x732] Home resource counters did not settle (OCR returned no numbers).')
                reason = 'counters'
            elif home_lost:
                print('[860x732] Home HUD was seen but disappeared before the counters settled.')
                reason = 'lost_home'
            elif loading_seen:
                print('[860x732] Game loading did not finish. Check the game connection, then retry.')
                reason = 'loading'
            else:
                print('[860x732] Home village not detected. Open the village and close any menus, then retry.')
                reason = 'not_home'
            # Keep the last frame so the stuck screen can be inspected instead of guessed at.
            try:
                import cv2
                import os
                os.makedirs('logs', exist_ok=True)
                path = os.path.join('logs', f"startup_unknown_{time.strftime('%Y-%m-%d_%H-%M-%S')}.png")
                if frame is not None:
                    cv2.imwrite(path, frame)
                    print(f'[860x732] Last frame saved to {path}')
            except Exception as exc:
                print(f'[860x732] Could not save the last frame: {exc.__class__.__name__}: {exc}')
            break
        time.sleep(1)
    return reason == 'ready', reason


def main(stats):
    global pending_under_attack_check, active_config, active_profiles, loot_full_confirmed_profiles
    global handoff_recoveries
    global current_profile_index, last_profile_switch

    adb.check_stop()
    pending_under_attack_check = True
    _set_runtime_recovery_state(profile='__global__', mode='startup')
    print('[STARTUP]Launching bot + Starting ADB server')
    startup_clock = time.monotonic()

    def step(name):
        print(f'[STARTUP] +{time.monotonic() - startup_clock:5.1f}s {name}')

    emulator = get_selected_emulator()
    adb.set_emulator(emulator)
    emulator_config = ConfigManager().load()
    display_target = adb.display_endpoint(emulator_config.get('EMULATOR_IP'), emulator_config.get('EMULATOR_PORT'))
    display_mode = adb.configured_display(emulator_config, display_target)
    ensure_emulator_config_ready(emulator, managed_display=bool(display_mode))
    adb.check_stop()
    start_adb()
    step(f'adb ready (emulator={emulator} target={display_target})')
    _disable_unmigrated_chores()
    if display_mode:
        try:
            serial, (width, height), dpi = adb.prepare_display(
                display_target, display_mode, wait_seconds=240, check_cancel=adb.check_stop)
        except adb.DisplaySetupError as exc:
            print(f'[STARTUP] {exc}')
            BotControl.end_session()
            return
        print(f'[STARTUP] Display verified on {serial}: {width}x{height}, {dpi} DPI.')
        step(f'display verified {width}x{height} dpi={dpi}')
        adb.set_cached_target(serial)
        # One Vision for the whole session: startup check and the farming loop share it.
        vision = Vision(display_size=(860, 732))
        step(f'vision ready ({len(vision.templates)} templates)')
        try:
            ready, reason = _check_compact_display(vision)
        except Exception:
            BotControl.end_session()
            raise
        if reason == 'builder_base':
            # The profile is not loaded yet, so BB_ONLY is unknown. Defer the decision to
            # _ensure_mode_screen() after the profile config is merged (bug 3).
            step('builder base seen, mode decided after the profile loads')
        elif not ready:
            print(f'[STARTUP] Village not ready ({reason}), stopping before the farm loop')
            BotControl.end_session()
            return
        else:
            step('village ready')
    else:
        adb.ensure_ready()
        vision = Vision()
    adb.check_stop()
    adb.DEBUG_VISION = vision
    globals()['GLOBAL_VISION'] = vision
    _warn_missing_error_templates(vision)

    if not getattr(vision, '_error_popup_watcher_enabled', False):
        try:
            vision._error_popup_original_grab = vision.grab
            vision._error_popup_pending = None
            vision._hard_popup_reset_requested = False
            vision._error_popup_action_until = 0.0
            vision._error_popup_action_hard = False
            vision._error_popup_restarting = False
            vision._error_popup_latest_logic_frame = None
            vision._error_popup_latest_full_frame = None
            vision._error_popup_full_shape = None
            vision._error_popup_last_subprocess_result_at = 0.0
            vision._error_popup_last_local_check = 0.0
            vision._error_popup_last_health_check = 0.0
            vision._error_popup_last_tick = 0.0
            vision._error_popup_tick_interval_seconds = 60.0
            vision._error_popup_health_interval_seconds = 60.0
            vision._error_popup_popup_threshold = 0.8
            vision._error_popup_button_threshold = 0.8
            vision._error_popup_lock = threading.Lock()
            vision._error_popup_watcher = ErrorPopupWatcher(fp.ERROR_POPUP_CHECK_REGION)
            vision._error_popup_watcher.start()

            def _restart_after_hard_popup():
                global pending_under_attack_check
                if getattr(vision, '_error_popup_restarting', False):
                    return
                # FIX: Reload on the popup often brings the game back by itself, and the bot had already
                # moved on: this restart then killed the game in the middle of the next attack (seen
                # with error_inactivity: popup dismissed, attack started, game force-stopped at 20%).
                try:
                    if vision.is_in_battle():
                        print('[ERROR] Hard popup handled, the game recovered by itself (battle running)')
                        return
                except Exception:
                    pass
                vision._error_popup_restarting = True
                try:
                    try:
                        print('[ERROR] Hard popup handled, restarting bot flow')
                        vision._error_popup_pending = None
                        _set_runtime_recovery_state(mode='hard_popup_recovery')
                        profile = _get_runtime_recovery_profile()
                        if profile:
                            active_config['START_PROFILE'] = profile
                            _set_runtime_recovery_state(profile=profile)
                            print(f'[PROFILE] Preserving active profile in memory: {profile}')
                        adb.force_stop(PACKAGE)
                        time.sleep(1)
                        adb.launch_app(PACKAGE)
                        time.sleep(15)
                        deadline = time.time() + 90
                        while time.time() < deadline:
                            if not adb.is_app_in_foreground(PACKAGE):
                                adb.launch_app(PACKAGE)
                                time.sleep(15)
                                continue
                            frame = vision.grab()
                            if frame is not None and vision.match_template(frame, 'app_loading'):
                                time.sleep(2)
                                continue
                            if vision.is_home_village():
                                break
                            time.sleep(1)
                        pending_under_attack_check = True
                        vision._hard_popup_reset_requested = True
                        _set_runtime_recovery_state(mode='home')
                    except Exception as e:
                        print(f'[ERROR] Hard popup restart failed: {e}')
                        vision._hard_popup_reset_requested = True
                finally:
                    vision._error_popup_restarting = False

            def _watched_grab():
                frame = vision._error_popup_original_grab()
                if frame is not None:
                    vision._error_popup_latest_logic_frame = frame
                    full_frame = frame
                    full_shape = getattr(vision, '_error_popup_full_shape', None)
                    if full_shape is None:
                        full_frame = vision.grab_full()
                        if full_frame is not None:
                            vision._error_popup_full_shape = full_frame.shape[:2]
                    elif frame.shape[:2] != full_shape:
                        full_frame = vision.grab_full()
                    if full_frame is not None:
                        if vision._error_popup_full_shape is None:
                            vision._error_popup_full_shape = full_frame.shape[:2]
                        vision._error_popup_latest_full_frame = full_frame
                        vision._error_popup_watcher.submit_frame(full_frame)
                return frame

            def _device_popup_on_screen():
                """True when a fresh screenshot still shows 'Another device is connecting'."""
                try:
                    fresh = vision._error_popup_original_grab()
                    if fresh is None:
                        return True
                    x1, y1, x2, y2 = fp.ERROR_POPUP_CHECK_REGION
                    return bool(vision.match_template(fresh[y1:y2, x1:x2], 'error_device',
                                                      vision._error_popup_popup_threshold))
                except Exception:
                    return True                              # cannot tell: keep the old behaviour

            def _process_error_popup_events(force=False):
                now = time.time()
                lock = getattr(vision, '_error_popup_lock', None)
                if lock is None:
                    return None
                if not lock.acquire(blocking=False):
                    return None
                try:
                    # During an 'another device' hold the countdown is checked every second.
                    tick_interval = 1.0 if BotControl.hold_until else vision._error_popup_tick_interval_seconds
                    if not force and now - vision._error_popup_last_tick < tick_interval:
                        return None
                    vision._error_popup_last_tick = now
                    if now - vision._error_popup_last_health_check >= vision._error_popup_health_interval_seconds:
                        vision._error_popup_last_health_check = now
                        watcher = getattr(vision, '_error_popup_watcher', None)
                        if watcher and not watcher.is_alive():
                            print('[WATCHDOG] Popup watcher process died, restarting')
                            watcher.start()
                    detection = vision._error_popup_watcher.poll_detection()
                    if detection:
                        vision._error_popup_pending = detection
                        vision._error_popup_last_subprocess_result_at = now
                    subprocess_stale = now - vision._error_popup_last_subprocess_result_at > 1.5
                    if (not vision._error_popup_pending and subprocess_stale and not BotControl.hold_until
                            and now - vision._error_popup_last_local_check >= 0.4):
                        vision._error_popup_last_local_check = now
                        full_frame = getattr(vision, '_error_popup_latest_full_frame', None)
                        if full_frame is not None:
                            x1, y1, x2, y2 = fp.ERROR_POPUP_CHECK_REGION
                            crop = full_frame[y1:y2, x1:x2]
                            if crop.size:
                                for popup_key, button_key, is_hard in (
                                    ('error_rating', 'error_rating_button', False),
                                    ('error_client', 'error_client_button', True),
                                    ('error_connection', 'error_connection_button', True),
                                    ('error_device', 'error_device_button', True),
                                    ('error_inactivity', 'error_inactivity_button', True),
                                ):
                                    popup_match = vision.match_template(crop, popup_key, vision._error_popup_popup_threshold)
                                    if not popup_match:
                                        continue
                                    button_match = vision.match_template(crop, button_key, vision._error_popup_button_threshold)
                                    if not button_match:
                                        continue
                                    vision._error_popup_pending = {
                                        'popup_key': popup_key,
                                        'button_key': button_key,
                                        'is_hard': is_hard,
                                        'button_pos': (button_match[0] + x1, button_match[1] + y1),
                                    }
                                    print(f'[ERROR] Local fallback detected popup: {popup_key}')
                                    break
                    # NEW: 'Another device is connecting to this Village'. Someone is playing on another
                    # device, so leave them the village for DEVICE_CONFLICT_WAIT_MINUTES, then reconnect.
                    if BotControl.hold_until:
                        if now < BotControl.hold_until:
                            vision._error_popup_pending = None      # nothing is tapped while holding
                            return None
                        BotControl.clear_hold()
                        held = getattr(vision, '_device_conflict_pending', None)
                        vision._device_conflict_pending = None
                        vision._error_popup_pending = None
                        still_there = _device_popup_on_screen()     # the user may have tapped RELOAD already
                        if held and still_there:
                            print('[ERROR] Wait is over, reconnecting to the village')
                            vision._error_popup_pending = held
                        elif held:
                            print('[ERROR] Wait is over, the popup is gone - carrying on')
                        else:
                            print('[REMOTE] Back-off is over, carrying on')
                    elif (vision._error_popup_pending
                          and vision._error_popup_pending.get('popup_key') == 'error_device'):
                        wait_seconds = device_conflict_wait_seconds()
                        if not _device_popup_on_screen():
                            # A detection can be up to a minute old (see the tick interval): the popup
                            # was already dealt with, so there is nothing to wait for or to tap.
                            vision._error_popup_pending = None
                            return None
                        if wait_seconds > 0:
                            vision._device_conflict_pending = vision._error_popup_pending
                            vision._error_popup_pending = None
                            BotControl.set_hold(wait_seconds)
                            print(f'[ERROR] Another device is connecting to this village. '
                                  f'Reconnecting in {wait_seconds / 60:g} minute(s)')
                            return None
                    if now < vision._error_popup_action_until:
                        return None
                    if vision._error_popup_action_hard:
                        vision._error_popup_action_hard = False
                        _restart_after_hard_popup()
                        return None
                    pending = vision._error_popup_pending
                    if pending and pending.get('button_pos'):
                        vision._error_popup_pending = None
                        tap(*pending['button_pos'])
                        popup_key = pending.get('popup_key', 'error_popup')
                        print(f'[ERROR] Dismissed popup: {popup_key}')
                        if pending.get('is_hard', False):
                            vision._error_popup_action_hard = True
                            vision._error_popup_action_until = now + 15
                        else:
                            vision._error_popup_action_hard = False
                            vision._error_popup_action_until = now + 0.3
                        return pending
                    return None
                finally:
                    lock.release()

            vision.grab = _watched_grab
            vision.process_error_popup_events = _process_error_popup_events
            vision.check_error_popup_once = _process_error_popup_events
            vision._error_popup_thread_stop = threading.Event()

            def _watchdog_background_loop():
                while BotControl.running and not vision._error_popup_thread_stop.is_set():
                    try:
                        _process_error_popup_events()
                    except Exception as e:
                        print(f'[WATCHDOG] Background loop error: {e}')
                    time.sleep(0.2)

            vision._error_popup_thread = threading.Thread(
                target=_watchdog_background_loop, name='error-popup-watchdog', daemon=True)
            vision._error_popup_thread.start()
            vision._error_popup_watcher_enabled = True
        except Exception as e:
            print(f'[WATCHDOG] Failed to start subprocess watcher: {e}')

    try:
        try:
            print('[STARTUP] Checking game state')
            # ---- Startup: make sure CoC is running and sitting on the home village ----
            # FIX: the game was force-stopped and relaunched 5 s after a launch whenever the splash /
            # Supercell screen (no 'app_loading' template) was showing, so a cold emulator start
            # could loop. Now a fresh launch gets LAUNCH_GRACE_SECONDS to reach the village.
            launched_at = 0.0
            relaunches = 0
            while True:
                if not adb.is_app_running(PACKAGE):
                    adb.launch_app(PACKAGE)
                    launched_at = time.time()
                    time.sleep(5)
                frame = vision.grab()
                if frame is None:
                    print('[STARTUP] No frame available yet, retrying')
                    time.sleep(1)
                    continue
                fh, fw = frame.shape[:2]
                if display_mode:
                    expected_w, expected_h, expected_dpi = adb.DISPLAY_MODES[display_mode]
                    expected_size = (expected_w, expected_h)
                else:
                    expected_size = adb.EXPECTED_SIZE
                    expected_dpi = adb.EXPECTED_DPI
                if (fw, fh) != expected_size:
                    # Regions/taps are calibrated per display mode. A frame that does not match the
                    # configured mode means the emulator ignored it: stop cleanly instead of
                    # crash-looping through the watchdog (seen 22 Nov, 860x732 MEmu).
                    if display_mode:
                        hint = (f'The emulator did not apply the configured {display_mode} '
                                f'({expected_dpi} DPI) mode. Restart the emulator, then press Start again.')
                    else:
                        hint = (f'Set the emulator resolution to {expected_size[0]}x{expected_size[1]} '
                                f'({expected_dpi} DPI), or pick 860x732 in the display mode setting, '
                                f'then press Start again.')
                    print(f'[STARTUP] The emulator screen is {fw}x{fh}, but {expected_size[0]}x'
                          f'{expected_size[1]} (landscape) is configured. {hint} Stopping the bot.')
                    return
                pause_if_needed()
                if vision.match_template(frame, 'app_loading'):
                    print('[STARTUP] Loading screen detected, waiting 5s')
                    time.sleep(5)
                    continue
                pre_result = run_pre_home_village_checks(vision, settle_frame=frame, maintenance_wait_seconds=5)
                if pre_result:
                    continue
                if vision.is_home_village():
                    break
                if vision.is_on_builder_base(frame):
                    # BB_ONLY is not known yet (the profile config is loaded further down). Do
                    # not relaunch the game away from the Builder Base: hand it to
                    # _ensure_mode_screen(), which reads the effective BB_ONLY setting.
                    print('[STARTUP] On the Builder Base, mode decided after the profile loads')
                    break
                if time.time() - launched_at < LAUNCH_GRACE_SECONDS:
                    # UPDATE: a window or reward scene shown at login (Star Bonus reset, Snack Pack, news)
                    # must not cost a relaunch: close it with its X / Continue once the game has settled.
                    if time.time() - launched_at > 25:
                        from actions import dismiss_home_popups, resolve_reward_scene
                        if dismiss_home_popups(adb, vision) is None:
                            resolve_reward_scene(adb, vision, allow_hits=time.time() - launched_at > 30)
                    time.sleep(3)
                    continue
                # FIX (reported on MuMu Player 12, 17 Nov): with the emulator's keep-alive option on, the
                # game runs on a display of its own and the bot only ever sees the launcher. Relaunching
                # cannot help, so say what to change and stop.
                try:
                    game_display = adb.app_display_id(PACKAGE)
                except Exception:
                    game_display = None
                if game_display:
                    print(f'[STARTUP] Clash of Clans is running on Android display {game_display}, not on the '
                          'main display (0). The bot can only see and tap the main display, so it sees the '
                          "emulator's home screen instead of the game. On MuMu Player: Settings -> Other -> "
                          'turn off "Keep running in the background", restart MuMu, then press Start again.')
                    BotControl.end_session()
                    raise control.BotStopped()
                relaunches += 1
                if relaunches > MAX_STARTUP_RELAUNCHES:
                    # Usually a forced game update (new Clash of Clans version on the Play Store) or a
                    # screen the bot does not know: retrying forever would not help.
                    print(f'[STARTUP] Clash of Clans did not reach the village after {MAX_STARTUP_RELAUNCHES} '
                          'relaunches. If the game asks for an update, update it from the Play Store '
                          'inside the emulator, then press Start again. Screen saved to logs/.')
                    try:
                        import cv2, os
                        os.makedirs('logs', exist_ok=True)
                        cv2.imwrite(os.path.join('logs', f"startup_stuck_{time.strftime('%Y-%m-%d_%H-%M-%S')}.png"),
                                    vision.grab())
                    except Exception:
                        pass
                    BotControl.end_session()
                    raise control.BotStopped()
                print('[STARTUP]Not on home village, relaunching app')
                adb.force_stop(PACKAGE)
                time.sleep(1)
                adb.launch_app(PACKAGE)
                launched_at = time.time()
                time.sleep(15)

            print('[STARTUP]App ready')
            globals()['GLOBAL_STATS'] = stats
            import scheduler
            scheduler.reset()
            profile_manager = ProfileManager(vision)
            config_manager = ConfigManager()
            global_config = config_manager.load()
            apply_config(global_config)
            active_config = global_config
            vision.apply_runtime_config(active_config)
            if MAIN_DEBUG:
                print(f'[MAIN]Loaded global_config keys: {list(active_config.keys())}')
                print(f"[MAIN]CG_TROOP_CHALLENGES in config: {active_config.get('CG_TROOP_CHALLENGES', 'NOT FOUND')}")
            clan_games = ClanGames(vision, active_config)
            clan_games.active_config = active_config
            active_profiles = []
            loot_full_confirmed_profiles = set()

            # ---- Multi-village (profile) setup ----
            if active_config.get('MULTI_VILLAGE_ENABLED', False):
                from profiles.shared_prefs import SharedPrefsManager
                sp = SharedPrefsManager()
                sp_saved = sp.list_saved_profiles()
                has_sp = len(sp_saved) >= 2 and sp.root_mode()

                if not has_sp:
                    village_count = active_config.get('VILLAGE_COUNT', 0)
                    calibrated_count = profile_manager.get_calibrated_profile_count()
                    if not profile_manager.profiles_initialized() or village_count > calibrated_count:
                        print('[PROFILES]Calibrating profiles')
                        profile_manager.calibrate_profiles(village_count)
                        BotControl.emit_config(active_config, None)
                        print('[PROFILES]Closing profile screen')
                        tap(*fp.HOME_CLOSE_PROFILES)
                        time.sleep(1)
                        tap(*fp.HOME_CLOSE_SETTINGS)
                        time.sleep(1)
                        tap(*fp.SAFE_CLOSE_POINT)
                        time.sleep(2)
                        calib_start = time.time()
                        while not vision.is_home_village():
                            pause_if_needed()
                            if time.time() - calib_start > 30:
                                print('[WATCHDOG] Calibration home timeout')
                                recovery.run(adb, vision, pause_if_needed)
                                return None
                            print('[PROFILES]Waiting for home village after calibration')
                            time.sleep(1)
                    active_profiles = profile_manager.get_enabled_profiles()
                else:
                    print(f'[PROFILES] Using Shared_prefs multi-account rotation: {sp_saved}')
                    active_profiles = sp_saved
                if active_profiles:
                    if active_config.get('START_PROFILE') in active_profiles:
                        current_profile_index = active_profiles.index(active_config.get('START_PROFILE'))
                    start_profile = active_profiles[current_profile_index]
                    _set_runtime_recovery_state(profile=start_profile)
                    print(f'[PROFILES]Starting on {start_profile}')
                    if not profile_manager.switch_to_profile(start_profile):
                        recovery.run(adb, vision, pause_if_needed)
                        return None
                    time.sleep(3)
                    profile_config = config_manager.load(start_profile)
                    merged = global_config.copy()
                    merged.update(profile_config)
                    active_config = merged
                    apply_config(active_config)
                    vision.apply_runtime_config(active_config)
                    BotControl.emit_config(active_config, start_profile)
                    clan_games.active_config = active_config
                    last_profile_switch = time.time()
                    # The profile config is the only place BB_ONLY is known: decide the correct
                    # screen now, not in the preflight that ran before the profile was loaded.
                    mode_screen = _ensure_mode_screen(vision, active_config)
                    print(f'[STARTUP] Mode screen: {mode_screen}')
                    if mode_screen == 'bb_stuck':
                        recovery.run(adb, vision, pause_if_needed)
                        return None
                    # Same confirmation as the periodic rotation: log READY only from this
                    # account's own screen, never from counters read before the switch.
                    _confirm_handoff(vision, start_profile, mode_screen)
            else:
                # Single village: the global config is already the effective config. Nothing
                # was switched, so the confirmation has to run here as well or the gate would
                # block home farming forever.
                mode_screen = _ensure_mode_screen(vision, active_config)
                print(f'[STARTUP] Mode screen: {mode_screen}')
                if mode_screen == 'bb_stuck':
                    recovery.run(adb, vision, pause_if_needed)
                    return None
                _confirm_handoff(vision, _get_runtime_recovery_profile(), mode_screen)

            # ---- Main loop ----
            print('[BOT]Main loop started')
            while BotControl.running:
                pause_if_needed()

                frame = vision.grab()
                maintenance = vision.match_template(vision.grab(), 'maintenance_break', 0.85)
                if maintenance:
                    print('[MAIN]Maintenance break detected')
                    next_restart_at = 0.0
                    while BotControl.running:
                        pause_if_needed()
                        still_maintenance = vision.match_template(vision.grab(), 'maintenance_break', 0.85)
                        if not still_maintenance:
                            print('[MAIN]Maintenance break cleared')
                            break
                        now = time.time()
                        if now >= next_restart_at:
                            print('[MAIN]Restarting Clash of Clans for maintenance retry')
                            adb.force_stop(PACKAGE)
                            time.sleep(1)
                            adb.launch_app(PACKAGE)
                            time.sleep(20)
                            next_restart_at = now + 300
                        else:
                            time.sleep(2)
                    continue

                if pending_under_attack_check:
                    wait_for_village_under_attack_to_clear(vision, max_wait_seconds=180, poll_interval_seconds=5)
                    pending_under_attack_check = False

                print('[MAIN]Loading village...')
                settle_deadline = time.time() + 30
                while time.time() < settle_deadline:
                    pause_if_needed()
                    settle_frame = vision.grab()
                    if vision.match_template(settle_frame, 'bb_detection', 0.85):
                        if active_config.get('BB_ONLY', False):
                            # BB_ONLY wants the Builder Base: leave the screen alone. farming's
                            # BB branch takes over, and missing the boat here would be a
                            # needless detour back through the home village.
                            print('[MAIN]Builder Base with BB_ONLY on, staying here')
                            break
                        print('[MAIN]Detected Builder Base during settle, returning to home village')
                        swipe(*fp.BUILDER_SWIPE_DOWN)
                        time.sleep(0.5)
                        swipe(*fp.BUILDER_SWIPE_LEFT)
                        time.sleep(0.5)
                        bb_home = vision.match_template(vision.grab(), 'bb_home', 0.6)
                        if bb_home:
                            tap(*bb_home)
                        time.sleep(1)
                        continue
                    if vision.match_template(settle_frame, 'maintenance_break', 0.85):
                        print('[MAIN]Maintenance break detected during settle')
                        break
                    pre_result = run_pre_home_village_checks(vision, settle_frame=settle_frame)
                    if pre_result == 'maintenance_break':
                        break
                    if pre_result:
                        continue
                    # UPDATE: the Battle button changed look in the Clash of Titans update; the
                    # multi-marker home check (vision.HOME_MARKERS) also ends the wait.
                    if (vision.match_template_region(fp.HOME_ATTACK_BUTTON_REGION, 'attack_button')
                            or vision.is_home_village()):
                        break
                    time.sleep(1)

                new_ui_intro.run_new_ui_intro_if_present(vision)

                if check_and_switch_profile_if_needed(profile_manager, adb, vision, global_config, recovery, clan_games):
                    continue

                frame = vision.grab()
                if vision.match_template(frame, 'bb_detection', 0.85) and not active_config.get('BB_ONLY', False):
                    print('[HOME]Detected Builder Base, returning to home village')
                    swipe(*fp.BUILDER_SWIPE_DOWN)
                    time.sleep(0.5)
                    swipe(*fp.BUILDER_SWIPE_LEFT)
                    time.sleep(0.5)
                    bb_frame = vision.grab()
                    bb_home = vision.match_template(bb_frame, 'bb_home', 0.6)
                    if bb_home:
                        tap(*bb_home)
                    continue

                _set_runtime_recovery_state(mode='farming')
                if _home_handoff_blocked(active_config):
                    # The account on screen was never confirmed (no_village / no_counters).
                    # Seeing the Battle button is not proof the counters are readable, so retry
                    # the confirmation instead of starting a home farm on unknown numbers.
                    print('[MAIN]Profile handoff not confirmed, re-checking before home farming')
                    mode = _ensure_mode_screen(vision, active_config)
                    if mode == 'bb_stuck':
                        recovery.run(adb, vision, pause_if_needed)
                        continue
                    if not _confirm_handoff(vision, _get_runtime_recovery_profile(), mode):
                        if handoff_recoveries >= MAX_HANDOFF_RECOVERIES:
                            print(f'[MAIN]Profile handoff still unconfirmed after '
                                  f'{handoff_recoveries} recoveries, stopping the bot')
                            BotControl.end_session()
                            break
                        handoff_recoveries += 1
                        print(f'[MAIN]Handoff recovery {handoff_recoveries}/'
                              f'{MAX_HANDOFF_RECOVERIES}, not starting home farming')
                        recovery.run(adb, vision, pause_if_needed)
                        continue
                result = farming.run_farming(
                    adb=adb,
                    vision=vision,
                    stats=stats,
                    active_config=active_config,
                    pause_if_needed=pause_if_needed,
                    profile_manager=profile_manager,
                    global_config=global_config,
                    recovery=recovery,
                    clan_games=clan_games,
                )
                if result == 'RECOVERY':
                    recovery.run(adb, vision, pause_if_needed)
                    time.sleep(2)
                    continue
                elif result == 'STOP_BOT':
                    # Every account had full storages. Keep the bot alive: wait for the next
                    # harvest cycle and start over instead of ending the session, so a 24/7
                    # run resumes by itself once a storage drains (walls, upgrades, attacks).
                    print('[BOT] All profiles have full loot, waiting 30 min before retrying')
                    for _ in range(30 * 60):
                        if not BotControl.running:
                            break
                        time.sleep(1)
                    loot_full_confirmed_profiles.clear()
                    continue
                elif result == 'END_CONDITION':
                    print('[BOT] End condition reached, stopping the bot')
                    BotControl.end_session()
                    break
                elif result == 'PROFILE_SWITCH':
                    check_and_switch_profile_if_needed(profile_manager, adb, vision, global_config, recovery,
                                                       clan_games, force=True)
                    continue
            return stats
        except Exception as e:
            print(f'[WATCHDOG] Main loop error: {e.__class__.__name__}: {e}')
            raise
    finally:
        stop_error_popup_watchdog_for_cleanup()


if __name__ == '__main__':
    main(Stats())
