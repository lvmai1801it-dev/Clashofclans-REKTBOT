# home_core.py - the minimal native (860x732 / 160 DPI) Home Village loop.
#
#   HOME -> PREPARE -> SEARCH -> ATTACK -> BATTLE -> RETURN_HOME -> HOME (repeat)
#
# One step at a time, each with one precondition, one action, one confirmation and a finite budget.
# Stop is honoured by adb.check_stop() raising inside pause_if_needed(); Pause blocks there too.
#
# Deliberately NOT here (temporarily detached, see reports/PROJECT_STATUS.md):
# building upgrades, collect, donate, helper hut, obstacles, rewards, super troops, clan games, capital
# raids, ranked, clan war and smart features. Only the AllTroops attack
# engine runs; any other strategy is reported and stops the loop instead of switching silently.
import time

from core import debug_log, fixed_points as fp
from actions import (claim_home_star_bonus, click_point, dismiss_home_popups, dismiss_home_star_bonus,
                     resolve_chest_reward_sequence, tap_return_home)
from emulator.adb import save_treasure_screenshot, tap
from attack import alltroops
from emulator.ui2_zoom import zoom_out
from vision import home_storage
import village.walls as walls

HOME, PREPARE, SEARCH, ATTACK, BATTLE, RETURN_HOME = (
    'HOME', 'PREPARE', 'SEARCH', 'ATTACK', 'BATTLE', 'RETURN_HOME')

POLL = 1.0                 # seconds between two screen reads inside a step
HOME_FRAMES = 10           # reads allowed before "the home village is not there"
SEARCH_TIMEOUT = 180       # seconds to find an opponent that passes the loot filter
MAX_SKIPS = 15             # opponents skipped in one search before attacking anyway
NEXT_WAIT = 1.5            # seconds after Next, before reading the next opponent
UNABLE_WAIT = 60           # seconds to wait when the game refuses to search at all
BATTLE_TIMEOUT = 240       # a real battle is over well before this
RETURN_HOME_TIMEOUT = 60   # seconds for the result screen to give the village back
HIGH_LOOT = 2_000_000      # attack this base even when a filter says otherwise


def _detached_notice():
    print('[HOME_CORE] detached from this loop: building upgrades, collect, donate, helper hut, '
          'obstacles, rewards, super troops, clan games, capital, ranked, war, smart')


def _wait(seconds, pause_if_needed):
    """Sleep `seconds` in POLL slices so Stop and Pause are honoured during a wait."""
    deadline = time.time() + seconds
    while time.time() < deadline:
        pause_if_needed()
        time.sleep(min(POLL, max(0.0, deadline - time.time())))


def _worth_attacking(cfg, gold, elixir, dark):
    """The loot filter the bot always had: any threshold, XP farming, or a very rich base."""
    if cfg.get('XP_FARMING', False) or gold >= HIGH_LOOT or elixir >= HIGH_LOOT:
        return True
    return (gold >= cfg.get('ATTACK_MIN_GOLD', 0)
            and elixir >= cfg.get('ATTACK_MIN_ELIXIR', 0)
            and dark >= cfg.get('ATTACK_MIN_DARK', 0))


@debug_log.debug_trace('home')
def _home(adb, vision, pause_if_needed):
    """HOME: confirm the village, closing login windows first. False = not recognised in time."""
    for _ in range(HOME_FRAMES):
        pause_if_needed()
        frame = vision.grab()
        if not vision.is_on_builder_base(frame) and vision.is_home_village(frame):
            debug_log.debuglog_img('home', 'navigation', frame, 'confirmed',
                                   marks=(('state', None, 'Expected: HOME | Actual: HOME'),))
            return True
        if vision.is_on_builder_base(frame):
            print('[HOME_CORE] state=HOME expected=home actual=builder_base '
                  '(mode switching is detached)')
            return False
        handled = dismiss_home_popups(adb, vision)
        if handled:
            print(f'[HOME_CORE] HOME covered by {handled}; checking village again')
        time.sleep(POLL)
    debug_log.debuglog_img('home', 'navigation', frame, 'unknown_screen')
    print(f'[HOME_CORE] state=HOME expected=home actual=unknown retries={HOME_FRAMES} '
          f'timeout={HOME_FRAMES * POLL:.0f}s')
    return False


def _main_hud(vision, frame):
    return frame is not None and vision.is_home_village(frame) and not vision.is_on_builder_base(frame)


def _upgrade_walls_if_ready(adb, vision, cfg, stats, pause_if_needed, storage_max, amounts):
    """Do not enter the wall menu without stable eligible balances and a verified builder."""
    start, _stop = walls._fill_limits(cfg)
    fills = {name: home_storage.fill(amounts[name], storage_max.get(name)) or 0
             for name in ('gold', 'elixir')}
    eligible = [name for name, ratio in fills.items() if ratio >= start]
    print(f'[HOME_CORE] wall gate: start={start:.0%}, eligible={eligible}')
    if eligible:
        frame = vision.grab()
        if not _main_hud(vision, frame):
            return False
        settled = home_storage.read_current(vision, frame, storage_max)
        if any(settled[name] != amounts[name] for name in eligible):
            print('[HOME_CORE] wall gate: eligible balance not stable')
            return True
        free = vision.read_builders_free(frame)
        if free is None or free < 1:
            print('[HOME_CORE] wall gate: no verified free builder')
            return True
        walls.upgrade_walls(adb, vision, stats, cfg, pause_if_needed, storage_max=storage_max)
        frame = vision.grab()
        return vision.is_home_village(frame) and not vision.is_on_builder_base(frame)
    return True


def _prepare(adb, vision, cfg, stats, pause_if_needed, storage_max):
    frame = vision.grab()
    if not _main_hud(vision, frame):
        if not _home(adb, vision, pause_if_needed):
            return False
        frame = vision.grab()
        if not _main_hud(vision, frame):
            return False
    if getattr(vision, 'home_claim_pending', False) is True:
        # Claim briefly replaces the normal HUD with Treasury counters while loot flies.
        previous = None
        for _ in range(8):
            pause_if_needed()
            f = vision.grab()
            values = vision.read_loot(f) if f is not None and vision.is_home_village(f) else None
            if values and values[0] is not None and values[1] is not None and values == previous:
                frame = f
                vision.home_claim_pending = False
                print('[HOME_CORE] HUD counters stable after Star Bonus Claim')
                break
            previous = values
            time.sleep(0.65)
        else:
            print('[HOME_CORE] HUD counters did not settle after Star Bonus Claim')
            return False
    amounts = home_storage.read_current(vision, frame, storage_max)
    print(f'[HOME_CORE] home_loot={amounts["gold"]}/{amounts["elixir"]}/{amounts["dark"]}')
    if getattr(frame, 'shape', ())[:2] != (732, 860):
        return True

    for name, amount in amounts.items():
        cap = storage_max.get(name)
        if amount is not None and (cap is None or amount > cap):
            pause_if_needed()
            storage_max.pop(name, None)
            cap, frame = home_storage.read_max(adb, vision, name, amount)
            if not _main_hud(vision, frame):
                print('[HOME_CORE] PREPARE could not recover the main village HUD')
                return False
            if cap is not None:
                storage_max[name] = cap
    amounts = home_storage.read_current(vision, frame, storage_max)
    full = {name: (ratio >= 1) if (ratio := home_storage.fill(value, storage_max.get(name)))
            is not None else None for name, value in amounts.items()}
    print(f'[HOME_CORE] storage_current={amounts} storage_max={storage_max} full={full}')
    return not cfg.get('UPGRADE_WALLS') or _upgrade_walls_if_ready(
        adb, vision, cfg, stats, pause_if_needed, storage_max, amounts)


@debug_log.debug_trace('home')
def _search(adb, vision, cfg, pause_if_needed):
    """SEARCH: open Battle, Next until an opponent passes the filter.

    'ok' = in battle with an acceptable opponent, 'retry' = the game refused the search (waited
    out here), 'timeout' = no battle screen inside SEARCH_TIMEOUT."""
    click_point(adb, fp.HOME_FIND_BATTLE_BUTTON)
    time.sleep(1.0)                      # the My Army window needs a full second on 860
    click_point(adb, fp.HOME_FIND_A_MATCH_BUTTON)
    time.sleep(1.0)                      # the My Army window needs a full second on 860
    click_point(adb, fp.HOME_CONFIRM_ATTACK_BUTTON)
    print('[HOME_CORE] searching for an opponent')
    deadline = time.time() + SEARCH_TIMEOUT
    skips = 0
    while time.time() < deadline:
        pause_if_needed()
        if vision.is_in_battle():
            loot = vision.stable_loot_read()
            if loot is None:
                print('[HOME_CORE] opponent loot unreadable, skipping')
                click_point(adb, fp.BATTLE_NEXT_BUTTON)
                skips += 1
                time.sleep(NEXT_WAIT)
                continue
            gold, elixir, dark = loot
            print(f'[HOME_CORE] opponent_loot={gold}/{elixir}/{dark} skips={skips}')
            if _worth_attacking(cfg, gold, elixir, dark) or skips >= MAX_SKIPS:
                return 'ok'
            click_point(adb, fp.BATTLE_NEXT_BUTTON)
            skips += 1
            time.sleep(NEXT_WAIT)
            continue
        if vision.match_template_region(fp.SEARCH_UNABLE_REGION, 'search_unable_to_attack', 0.8):
            okay = vision.match_template_region(fp.DIALOG_OKAY_REGION, 'battle_end_okay', 0.8)
            tap(*(okay or fp.DIALOG_OKAY_POINT))
            print(f'[HOME_CORE] state=SEARCH result=unable_to_attack; waiting {UNABLE_WAIT}s')
            _wait(UNABLE_WAIT, pause_if_needed)
            return 'retry'
        time.sleep(POLL)
    print(f'[HOME_CORE] state=SEARCH expected=battle actual=unknown retries={skips} '
          f'timeout={SEARCH_TIMEOUT}s')
    return 'timeout'


@debug_log.debug_trace('attack')
def _attack(adb, vision, cfg):
    """ATTACK: confirm the battle after zoom, then hand it to AllTroops."""
    try:
        if getattr(adb, 'EMULATOR_NAME', '') == 'memu':
            from emulator.startup import zoom_out_memu
            if not zoom_out_memu(adb):
                print('[HOME_CORE] MEmu zoom not sent; stopping instead of dragging the map')
                return 'END_CONDITION'
            print('[HOME_CORE] MEmu native zoom-out sent')
        else:
            zoom_out()
        time.sleep(0.8)
        if not vision.is_in_battle():
            print('[HOME_CORE] state=ATTACK expected=battle actual=unknown')
            return 'RECOVERY'
        if alltroops.run_attack(adb, vision, cfg) == alltroops.NO_TROOPS:
            print('[HOME_CORE] state=ATTACK expected=troop cards actual=none; stopping safely')
            return 'END_CONDITION'
        return 'ok'
    except Exception as exc:                     # noqa: BLE001 - a crash must not kill the loop
        print(f'[HOME_CORE] state=ATTACK result=crashed {exc.__class__.__name__}: {exc}')
        return 'RECOVERY'


def _compact_reward_choice(vision, screen):
    # Match the header and choose only a recognized reward within its card.
    if not vision.match_template(screen, 'pick_battle_reward', 0.87, region=fp.PICK_BATTLE_REWARD_REGION):
        return None
    slots = ((95, 291), (325, 540), (550, 775))
    full = [vision.match_template(screen, 'battle_reward_full', 0.87, region=(left, 230, right, 316))
            for left, right in slots]
    for (left, right), filled in zip(slots, full):
        if not filled:
            currency = vision.match_template(screen, 'battle_reward_currency', 0.84,
                                             region=(left, 412, right, 510))
            if currency:
                return 'material', (currency[0], currency[1] - 55)
    if not any(full):
        return None
    for (left, right), filled in zip(slots, full):
        if filled:
            continue
        # Check a known troop label: the spell reward uses a similar x-count icon.
        for key in ('battle_reward_troop_frost_yeti', 'battle_reward_troop_ice_minion',
                    'battle_reward_troop_frostmites', 'battle_reward_troop_cookie',
                    'battle_reward_troop_ice_hound', 'battle_reward_troop_icegolem',
                    'battle_reward_troop_ramrider'):
            label = vision.match_template(screen, key, 0.85, region=(left, 408, right, 510))
            if label:
                return key.removeprefix('battle_reward_troop_'), (label[0], label[1] - 78)
    return None


def _claim_battle_reward(adb, vision):
    """The in-battle reward picker blocks the result screen until it is tapped."""
    if not fp.PICK_BATTLE_REWARD_ENABLED:
        return False
    screen = vision.grab()
    if screen is None:
        return False
    if getattr(screen, 'shape', ())[:2] == (732, 860):
        choice = _compact_reward_choice(vision, screen)
        if choice is None:
            if (getattr(vision, 'event_popup_captured', False) is not True
                    and vision.match_template(screen, 'pick_battle_reward', 0.87,
                                              region=fp.PICK_BATTLE_REWARD_REGION)):
                alltroops.capture_reward_evidence(screen, 'unclassified-picker')
                vision.event_popup_captured = True
            return False
        kind, point = choice
        print(f'[HOME_CORE] choosing event reward {kind} at {point}')
        adb.tap_raw(*point)
        time.sleep(1.0)
        if kind != 'material':
            alltroops.deploy_reward_troop(vision, kind)
        return True
    pick = vision.match_template(screen, 'pick_battle_reward', fp.PICK_BATTLE_REWARD_THRESHOLD,
                                 region=fp.PICK_BATTLE_REWARD_REGION)
    end = None if pick else vision.match_template(
        screen, 'pick_end_battle_reward', fp.PICK_BATTLE_REWARD_THRESHOLD,
        region=fp.PICK_BATTLE_REWARD_REGION)
    if not (pick or end):
        return False
    print('[HOME_CORE] claiming the in-battle reward')
    time.sleep(2)
    tap(*(fp.PICK_BATTLE_REWARD_TAP if pick else fp.PICK_END_BATTLE_REWARD_TAP))
    return True


def _battle(adb, vision, cfg, stats, pause_if_needed, strategy):
    """BATTLE: wait for the result screen (BATTLE_TIMEOUT cap), then read the result once."""
    started = time.time()
    while not vision.is_battle_end():
        pause_if_needed()
        if _claim_battle_reward(adb, vision):
            continue
        if time.time() - started > BATTLE_TIMEOUT:
            print(f'[HOME_CORE] state=BATTLE expected=result actual=unknown '
                  f'timeout={BATTLE_TIMEOUT}s; forcing Return Home')
            tap_return_home(adb, vision)
            time.sleep(3)
            return 'ok' if vision.is_home_village() else 'RECOVERY'
        time.sleep(POLL)
    gold, elixir, dark = vision.read_battle_end_loot()
    stars = vision.detect_battle_end_stars()
    stats.gold_gained += gold
    stats.elixir_gained += elixir
    stats.dark_gained += dark
    stats.update_hourly_rates()
    stats.total_attacks += 1
    stats.record_stars(stars)
    print(f'[HOME_CORE] result stars={stars} loot={gold}/{elixir}/{dark} strategy={strategy}')
    return 'ok'


def _return_home(adb, vision, pause_if_needed):
    """RETURN_HOME: leave the result screen, then require the village before the next cycle."""
    frame = vision.grab()
    if vision.templates.get('card_claim') and vision.match_template(frame, 'card_claim', 0.85):
        print('[HOME_CORE] state=RETURN_HOME popup=battle_card BLOCKED: BATTLE_CARD_CONTINUE_POINT '
              'is outside 860x732 (needs a native screenshot); stopping instead of tapping blind')
        return 'END_CONDITION'
    chest = (vision.match_template(frame, 'claim_reward', 0.85)
             if vision.templates.get('claim_reward') else None)
    if chest:
        print('[HOME_CORE] claiming the treasure chest')
        tap(*chest)
        resolve_chest_reward_sequence(vision, tap, save_treasure_screenshot)
    else:
        tap_return_home(adb, vision)
    deadline = time.time() + RETURN_HOME_TIMEOUT
    while time.time() < deadline:
        pause_if_needed()
        frame = vision.grab()
        if vision.is_home_village(frame) and not vision.is_on_builder_base(frame):
            dismiss_home_star_bonus(adb, vision)
            vision.cached_siege_tab = None
            return 'ok'
        if claim_home_star_bonus(adb, vision, frame):
            continue
        if getattr(vision, 'home_claim_pending', False) is True:
            dismiss_home_popups(adb, vision, rounds=1)
        time.sleep(POLL)
    print(f'[HOME_CORE] state=RETURN_HOME expected=home actual=unknown '
          f'timeout={RETURN_HOME_TIMEOUT}s')
    return 'RECOVERY'


def run(adb, vision, cfg, stats, pause_if_needed, *, max_cycles=0, switch_at=None):
    """Run home-village cycles until Stop ('RECOVERY'/'END_CONDITION' hand back to main)."""
    strategy = str(cfg.get('SELECTED_ATTACK_STRATEGY', '') or '').strip()
    if strategy != 'alltroops':
        print(f'[HOME_CORE] strategy={strategy or "?"} is not supported by the native core '
              f'(AllTroops only); stopping instead of switching strategy silently')
        return 'END_CONDITION'
    if cfg.get('LOOTMAX_ENABLED', False):
        print('[HOME_CORE] LOOTMAX_ENABLED is set but 50% Loot Maxxing is detached; '
              'AllTroops runs instead')
    _detached_notice()
    storage_max = {}  # These capacities belong to this home-village run only.
    walls.reset_village_cache()
    cycles = 0
    while True:
        pause_if_needed()
        print('[HOME_CORE] state=HOME')
        if not _home(adb, vision, pause_if_needed):
            return 'RECOVERY'
        if switch_at is not None and time.time() >= switch_at:
            print('[HOME_CORE] profile time reached at verified Home Village')
            return 'SWITCH_PROFILE'
        print('[HOME_CORE] state=PREPARE')
        if not _prepare(adb, vision, cfg, stats, pause_if_needed, storage_max):
            return 'RECOVERY'
        print('[HOME_CORE] state=SEARCH')
        found = _search(adb, vision, cfg, pause_if_needed)
        if found == 'retry':
            continue
        if found != 'ok':
            return 'RECOVERY'
        print('[HOME_CORE] state=ATTACK')
        outcome = _attack(adb, vision, cfg)
        if outcome != 'ok':
            return outcome
        print('[HOME_CORE] state=BATTLE')
        previous_attacks = stats.total_attacks
        outcome = _battle(adb, vision, cfg, stats, pause_if_needed, strategy)
        if outcome != 'ok':
            return outcome
        print('[HOME_CORE] state=RETURN_HOME')
        outcome = _return_home(adb, vision, pause_if_needed)
        if outcome != 'ok':
            return outcome
        if max_cycles and stats.total_attacks != previous_attacks + 1:
            print('[HOME_CORE] No verified result for the battle quota; stopping safely')
            return 'RECOVERY'
        cycles += 1
        print(f'[HOME_CORE] cycle_finished count={cycles}')
        if max_cycles and cycles >= max_cycles:
            return 'SWITCH_PROFILE'
