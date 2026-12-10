"""Integration test: main() must not call home_core.run() when the account was never
confirmed, even though the Battle button is detected.

main() itself runs for real (the whole startup + first loop passes). Everything below the
boundary is a spy/stub: adb, Vision, ProfileManager, ConfigManager, the error-popup watcher,
recovery, and home_core.run. The assertions are about CALLS, not source text.

Run:  .venv\\Scripts\\python.exe -u tools/test_main_handoff.py
"""
import sys
import types

sys.path.insert(0, r'F:\ForkCOC\Clashofclans-REKTBOT\source')

import numpy as np

PASS, FAIL = [], []


def check(name, cond, detail=''):
    (PASS if cond else FAIL).append(name)
    print(f'{"PASS" if cond else "FAIL"}  {name}' + (f'  [{detail}]' if detail else ''))


FRAME = np.zeros((732, 860, 3), np.uint8)

from core import control
import main as bot


class Clock:
    def __init__(self):
        self.t = 0.0

    def monotonic(self):
        return self.t

    def sleep(self, seconds):
        self.t += max(float(seconds), 0.0)

    def strftime(self, fmt):
        return 'stub'

    def time(self):
        return self.t


class AdbStub:
    DISPLAY_MODES = {'860x732': (860, 732, 160)}
    EXPECTED_SIZE = (860, 732)
    EXPECTED_DPI = 160
    _CACHED_TARGET = None
    DEBUG_VISION = None

    def __init__(self):
        self.taps = []
        self.swipes = []

    def set_emulator(self, name):
        pass

    def display_endpoint(self, host, port):
        return '127.0.0.1:21523'

    def configured_display(self, cfg, target):
        return '860x732'

    def prepare_display(self, target, mode, wait_seconds=0, check_cancel=None):
        return '127.0.0.1:21523', (860, 732), 160

    def is_app_in_foreground(self, pkg):
        return True

    def is_app_running(self, pkg):
        return True

    def launch_app(self, pkg):
        pass

    def force_stop(self, pkg):
        pass

    def app_display_id(self, pkg):
        return None

    def tap(self, *a):
        self.taps.append(a)

    def tap_raw(self, *a):
        self.taps.append(a)

    def swipe(self, *a, **k):
        self.swipes.append(a)

    def back(self):
        pass

    def check_stop(self):
        pass

    def ensure_ready(self, timeout=0):
        pass

    def screenshot(self):
        return FRAME


class VisionStub:
    """Home HUD present, Battle button present, counters NEVER readable (no_counters).

    _error_popup_watcher_enabled = True keeps main() from spawning the watcher process: its
    multiprocessing child would re-import this test module and run it again.
    """

    compact_display = True
    templates = {}
    template_dir = 'stub'
    tab_matches = {}
    last_th_pos = None
    _error_popup_watcher_enabled = True

    def __init__(self):
        self.loot_reads = 0
        self.grabs = 0
        self._storage_state = None

    def grab(self):
        self.grabs += 1
        return FRAME

    def grab_full(self):
        return FRAME

    def is_on_builder_base(self, screen=None):
        return False

    def is_home_village(self, screen=None):
        return True

    def village_covered(self, screen=None):
        return False

    def read_loot(self, screen=None):
        self.loot_reads += 1
        return None, None, None

    def read_builders_free(self, screen=None, region=None):
        return None

    def match_template(self, screen, key, threshold=0.85, region=None):
        return None

    def match_template_region(self, region, key, threshold=0.85):
        if key == 'attack_button':
            return (60, 640)          # the Battle button IS there
        return None

    def match_template_region_multiscale(self, *a, **k):
        return None

    def is_in_battle(self):
        return False

    def is_battle_end(self):
        return False

    def find_error_dialog(self):
        return None

    def find_treasure_chest(self):
        return None

    def apply_runtime_config(self, cfg):
        pass

    def is_loot_full(self, screen=None):
        return {'gold': False, 'elixir': False, 'dark': False}


class ProfileManagerStub:
    def __init__(self, vision=None):
        self.vision = vision
        self.current_profile = 'A'

    def get_calibrated_profile_count(self):
        return 2

    def profiles_initialized(self):
        return True

    def get_enabled_profiles(self):
        return ['A', 'B']

    def switch_to_profile(self, name):
        self.current_profile = name
        print(f'[stub] switch_to_profile({name}) -> True')
        return True

    def calibrate_profiles(self, n):
        pass


class SharedPrefsStub:
    def __init__(self):
        pass

    def list_saved_profiles(self):
        return ['A', 'B']

    def root_mode(self):
        return True


class ConfigManagerStub:
    def __init__(self, *a, **k):
        pass

    def load(self, profile=None):
        return {'MULTI_VILLAGE_ENABLED': True, 'START_PROFILE': 'B',
                'VILLAGE_SWITCH_MINUTES': 20, 'BB_ONLY': False,
                'CLAN_GAMES': False, 'EMULATOR_IP': '127.0.0.1', 'EMULATOR_PORT': '21523'}


class ClanGamesStub:
    def __init__(self, vision, cfg):
        self.active_config = cfg
        self.cached_cg_super = None
        self.cg_super_selected = False
        self.cached_cg_edit_challenge = None
        self.cg_army_temp_active = False
        self.cg_army_restore_pending = False

    def consume_cg_army_restore_pending(self):
        return False


calls = {'home_core_run': 0, 'recovery': 0}


def run_main_once(vision, pass_budget=4):
    """Run main() for real, then Stop it after a bounded number of loop passes."""
    bot.time = Clock()
    bot.adb = AdbStub()
    bot.Vision = lambda *a, **k: vision
    bot.ProfileManager = ProfileManagerStub
    bot.ConfigManager = ConfigManagerStub
    bot.ClanGames = ClanGamesStub
    bot.start_adb = lambda: None
    bot.ensure_emulator_config_ready = lambda *a, **k: None
    bot.get_selected_emulator = lambda: 'MEmu'
    bot._warn_missing_error_templates = lambda v: None
    bot._disable_unmigrated_chores = lambda: None
    bot._check_compact_display = lambda v=None: (True, 'ready')
    bot.run_pre_home_village_checks = lambda *a, **k: None
    bot.new_ui_intro = types.SimpleNamespace(run_new_ui_intro_if_present=lambda v: None)
    bot.wait_for_village_under_attack_to_clear = lambda *a, **k: None

    from core import scheduler
    scheduler.reset = lambda: None

    import profiles.shared_prefs as sp_mod
    sp_mod.SharedPrefsManager = SharedPrefsStub

    def recovery_stub(adb, vision, pause):
        calls['recovery'] += 1
        if calls['recovery'] >= 3:
            control.BotControl.running = False

    bot.recovery = types.SimpleNamespace(run=recovery_stub)

    def home_core_spy(**kwargs):
        calls['home_core_run'] += 1
        control.BotControl.running = False
        return 'STOP_BOT'

    bot.home_core.run = home_core_spy

    passes = {'n': 0}
    real_pause = bot.pause_if_needed

    def pause():
        passes['n'] += 1
        if passes['n'] > pass_budget:
            control.BotControl.running = False
            raise control.BotStopped()

    bot.pause_if_needed = pause
    control.BotControl.running = True
    control.BotControl.paused = False
    try:
        bot.main(types.SimpleNamespace())
    except control.BotStopped:
        pass
    except Exception as exc:
        print(f'[test] main() raised {exc.__class__.__name__}: {exc}')
    finally:
        bot.pause_if_needed = real_pause
        control.BotControl.running = True


class GoodVision(VisionStub):
    def read_loot(self, screen=None):
        self.loot_reads += 1
        return 5_000_000, 6_000_000, 100_000


def main():
    print('=' * 78)
    print('A  no_counters after switch -> run_farming() must not be called')
    print('=' * 78)
    calls['home_core_run'] = 0
    calls['recovery'] = 0
    bot.profile_handoff = 'unconfirmed'
    bot.handoff_recoveries = 0
    run_main_once(VisionStub())
    check('A1 home_core.run was never called', calls['home_core_run'] == 0, str(calls))
    check('A2 the bot went to recovery instead', calls['recovery'] >= 1, str(calls))

    print()
    print('=' * 78)
    print('B  control: a confirmed account does reach run_farming()')
    print('=' * 78)
    calls['home_core_run'] = 0
    calls['recovery'] = 0
    bot.profile_handoff = 'unconfirmed'
    bot.handoff_recoveries = 0
    run_main_once(GoodVision(), pass_budget=8)
    check('B1 a confirmed account does reach run_farming', calls['home_core_run'] == 1,
          f"{calls['home_core_run']} call(s)")
    check('B2 handoff state is ready at handoff', bot.profile_handoff == 'ready',
          bot.profile_handoff)

    print()
    print('=' * 78)
    print(f'RESULT: {len(PASS)} passed, {len(FAIL)} failed')
    for f in FAIL:
        print('   FAILED:', f)
    return 0 if not FAIL else 1


if __name__ == '__main__':
    sys.exit(main())
