"""Full-cycle tests for the native Home Village core (Agent 2 rebuild).

Every test drives the REAL `home_core.run()` against a scripted screen and stub ADB: no emulator,
no game, no real taps. Detached features are checked by source inspection because the core must
not import them at all.
"""
import inspect
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))

from core import control  # noqa: E402
from core import fixed_points as fp  # noqa: E402
import home_core      # noqa: E402

DETACHED = ('upgrades', 'collect', 'donate', 'helperhut', 'obstacles', 'rewards',
            'supertroop', 'clangames', 'capital', 'ranked', 'war', 'smart', 'scheduler')
RUN_TIMEOUT = 5.0
_RUN_ALLTROOPS = home_core.alltroops.run_attack


class _Stats:
    def __init__(self):
        self.gold_gained = self.elixir_gained = self.dark_gained = 0
        self.total_attacks = 0
        self.stars = 0

    def update_hourly_rates(self):
        pass

    def record_stars(self, stars):
        self.stars = stars


class _World:
    """The screen script: what the bot sees and what the attack engine / taps do to it."""

    def __init__(self):
        self.screen = 'home'                  # home|search|result|battle|nowhere|builder_base
        self.tabs = {'troop_archer': (180, 800)}
        self.tab_reads = []
        self.loot_home = (3_000_000, 3_000_000, 0)
        self.opponents = [(1_000_000, 1_000_000, 0)]
        self.index = 0                        # opponent shown right now
        self.attacks = 0
        self.grabs = 0
        self.taps = []
        self.cycles = 1                       # after this many attacks the village is gone
        self.lose_after_first_read = False    # Return Home confirms, the next HOME check does not
        self.home_reads = 0
        self.open_battle = True               # False = the Battle window never opens a fight
        self.battle_never_ends = False
        self.unable_left = 0                  # "Unable to attack" popups left to show
        self.stop_after_attacks = None        # Stop once this many battles started
        self.paused = False
        self.stop_at_pause_call = None
        self.pause_calls = 0

    def pause_if_needed(self):
        self.pause_calls += 1
        while self.paused:
            time.sleep(0.01)
        if self.stop_at_pause_call is not None and self.pause_calls >= self.stop_at_pause_call:
            raise control.BotStopped()
        if self.stop_after_attacks is not None and self.attacks >= self.stop_after_attacks:
            raise control.BotStopped()

    def click(self, _adb, point):
        self.taps.append(tuple(point))
        if point == fp.HOME_FIND_BATTLE_BUTTON and self.open_battle:
            self.screen = 'searching'
        elif point == fp.HOME_CONFIRM_ATTACK_BUTTON and self.open_battle:
            self.screen = 'searching' if self.unable_left else 'search'
        elif point == fp.BATTLE_NEXT_BUTTON:
            self.index = min(self.index + 1, len(self.opponents) - 1)

    def engine(self, _adb, _vision, _cfg):
        """The attack engine: deploy once, then the game shows the result screen."""
        assert _vision.detect_tabs()
        self.attacks += 1
        self.screen = 'battle' if self.battle_never_ends else 'result'

    def return_home(self, _adb, _vision):
        self.taps.append('return_home')
        self.screen = 'home'
        self.home_reads = 0
        self.lose_after_first_read = self.attacks >= self.cycles


class _Vision:
    def __init__(self, world):
        self.w = world
        self.templates = {}
        self.cached_siege_tab = 'seeded'

    def grab(self):
        self.w.grabs += 1
        return 'frame'

    def is_home_village(self, frame=None):
        if self.w.screen != 'home':
            return False
        if self.w.lose_after_first_read:
            self.w.home_reads += 1
            return self.w.home_reads <= 1          # Return Home sees it, the next HOME state does not
        return True

    def is_on_builder_base(self, frame=None):
        return self.w.screen == 'builder_base'

    def is_in_battle(self):
        return self.w.screen == 'search'

    def is_battle_end(self):
        return self.w.screen == 'result'

    def stable_loot_read(self):
        return self.w.opponents[self.w.index]

    def detect_tabs(self):
        self.w.tab_reads.append(self.w.screen)
        return dict(self.w.tabs) if self.w.screen in ('search', 'battle') else {}

    def read_loot(self, screen=None):
        return self.w.loot_home

    def read_battle_end_loot(self):
        return 100_000, 50_000, 500

    def detect_battle_end_stars(self):
        return 2

    def match_template(self, *a, **k):
        return None

    def match_template_region(self, _region, key, *_a, **_k):
        if key == 'search_unable_to_attack' and self.w.unable_left:
            self.w.unable_left -= 1
            return (1, 1)
        return None


class HomeCoreTest(unittest.TestCase):
    def setUp(self):
        self.reset()
        for target, kwargs in ((patch.object(home_core, 'POLL', 0.001), {}),
                               (patch.object(home_core, 'HOME_FRAMES', 3), {}),
                               (patch.object(home_core, 'SEARCH_TIMEOUT', 0.2), {}),
                               (patch.object(home_core, 'NEXT_WAIT', 0.001), {}),
                               (patch.object(home_core, 'UNABLE_WAIT', 0.001), {}),
                               (patch.object(home_core, 'BATTLE_TIMEOUT', 0.2), {}),
                               (patch.object(home_core, 'RETURN_HOME_TIMEOUT', 0.05), {})):
            target.start()
            self.addCleanup(target.stop)
        for target in (patch.object(home_core, 'zoom_out'),
                       patch.object(home_core, 'dismiss_home_popups'),
                       patch.object(home_core, 'dismiss_home_star_bonus'),
                       patch.object(home_core, 'tap')):
            target.start()
            self.addCleanup(target.stop)
        # Every wait inside the core is instant: the suite must not depend on timer granularity.
        sleeper = patch('time.sleep')
        sleeper.start()
        self.addCleanup(sleeper.stop)
        # Lambdas look the current world up on every call, so a test may swap behaviour freely.
        for target in (patch.object(home_core, 'click_point',
                                    side_effect=lambda adb, p: self.world.click(adb, p)),
                       patch.object(home_core, 'tap_return_home',
                                    side_effect=lambda adb, v: self.world.return_home(adb, v)),
                       patch.object(home_core.alltroops, 'run_attack',
                                    side_effect=lambda adb, v, c: self.world.engine(adb, v, c))):
            target.start()
            self.addCleanup(target.stop)
        capture = patch('builtins.print',
                        side_effect=lambda *a, **k: self.logs.append(' '.join(map(str, a))))
        capture.start()
        self.addCleanup(capture.stop)

    def reset(self):
        self.world = _World()
        self.vision = _Vision(self.world)
        self.stats = _Stats()
        self.logs = []
        self.cfg = {'SELECTED_ATTACK_STRATEGY': 'alltroops', 'ATTACK_MIN_GOLD': 1_000_000,
                    'ATTACK_MIN_ELIXIR': 0, 'ATTACK_MIN_DARK': 0}

    def run_core(self, cfg=None, **opts):
        """Run the core on a thread with a hard timeout, so a loop bug fails instead of hanging."""
        box = {}

        def target():
            try:
                box['result'] = home_core.run(None, self.vision, cfg or self.cfg, self.stats,
                                              self.world.pause_if_needed, **opts)
            except BaseException as exc:              # noqa: BLE001 - reported below
                box['error'] = exc

        thread = threading.Thread(target=target, daemon=True)
        thread.start()
        thread.join(RUN_TIMEOUT)
        if thread.is_alive():
            self.fail(f'home_core.run() did not return within {RUN_TIMEOUT}s')
        if 'error' in box:
            raise box['error']
        return box['result']

    # ------------------------------------------------------------------ happy path
    def test_two_complete_cycles_then_hand_back_to_main(self):
        self.world.cycles = 2                       # the village disappears after the 2nd battle
        self.world.opponents = [(1_500_000, 0, 0)]
        self.assertEqual(self.run_core(), 'RECOVERY')       # HOME of cycle 3 is gone -> main
        self.assertEqual(self.world.attacks, 2)             # the engine ran once per battle
        self.assertEqual(self.stats.total_attacks, 2)
        self.assertEqual(self.stats.gold_gained, 200_000)
        self.assertEqual(self.stats.stars, 2)
        self.assertEqual(self.world.tab_reads, ['search', 'search'])
        self.assertTrue(any('home_loot=3000000/3000000/0' in line for line in self.logs))
        states = [line.split('state=')[1].split()[0] for line in self.logs if 'state=' in line]
        self.assertEqual(states[:6], ['HOME', 'PREPARE', 'SEARCH', 'ATTACK', 'BATTLE', 'RETURN_HOME'])
        self.assertEqual(sum('cycle_finished' in line for line in self.logs), 2)
        self.assertIsNone(self.vision.cached_siege_tab)     # reset after Return Home

    def test_switch_handoff_only_after_five_completed_home_cycles(self):
        self.world.cycles = 10
        self.assertEqual(self.run_core(max_cycles=5), 'SWITCH_PROFILE')
        self.assertEqual(self.stats.total_attacks, 5)
        self.assertEqual(self.world.taps.count('return_home'), 5)

    def test_state_log_format_is_stable(self):
        self.run_core()
        self.assertTrue(any(line.startswith('[HOME_CORE] state=HOME') for line in self.logs))
        self.assertTrue(any('detached from this loop' in line for line in self.logs))

    # ------------------------------------------------------------------ HOME / PREPARE
    def test_home_not_recognised_returns_recovery_without_attacking(self):
        self.world.screen = 'nowhere'
        self.assertEqual(self.run_core(), 'RECOVERY')
        self.assertEqual(self.world.attacks, 0)
        self.assertTrue(any('state=HOME expected=home actual=unknown' in line for line in self.logs))

    def test_builder_base_is_not_the_home_village(self):
        self.world.screen = 'builder_base'
        self.assertEqual(self.run_core(), 'RECOVERY')
        self.assertEqual(self.world.attacks, 0)
        self.assertTrue(any('actual=builder_base' in line for line in self.logs))

    def test_no_troop_cards_stops_safely_on_confirmed_battle_screen(self):
        for tabs in ({}, {'hero_queen': (260, 680), 'spell_rage': (340, 680)}):
            with self.subTest(tabs=tabs):
                self.reset()
                self.world.tabs = tabs
                with patch.object(home_core.alltroops, 'run_attack', _RUN_ALLTROOPS), \
                     patch.object(home_core.alltroops, 'read_battle_snapshot') as snapshot, \
                     patch.object(home_core.alltroops, 'deploy_troop') as deploy:
                    self.assertEqual(self.run_core(), 'END_CONDITION')
                snapshot.assert_not_called()
                deploy.assert_not_called()
                self.assertEqual(self.world.tab_reads, ['search'])
                self.assertEqual(self.world.taps, [fp.HOME_FIND_BATTLE_BUTTON,
                                                   fp.HOME_FIND_A_MATCH_BUTTON,
                                                   fp.HOME_CONFIRM_ATTACK_BUTTON])
                self.assertEqual(self.stats.total_attacks, 0)
                self.assertTrue(any('state=ATTACK expected=troop cards actual=none' in line
                                    for line in self.logs))

    def test_screen_lost_after_search_never_reads_battle_bar(self):
        with patch.object(home_core, 'zoom_out', side_effect=lambda: setattr(self.world, 'screen', 'home')):
            self.assertEqual(self.run_core(), 'RECOVERY')
        self.assertEqual(self.world.tab_reads, [])
        self.assertEqual(self.world.attacks, 0)
        self.assertIn(fp.HOME_CONFIRM_ATTACK_BUTTON, self.world.taps)

    def test_other_strategy_is_reported_and_stops_without_tapping(self):
        self.assertEqual(self.run_core({'SELECTED_ATTACK_STRATEGY': 'edragon'}), 'END_CONDITION')
        self.assertEqual(self.world.taps, [])
        self.assertEqual(self.world.attacks, 0)
        self.assertTrue(any('AllTroops only' in line for line in self.logs))

    def test_lootmax_is_reported_as_detached(self):
        self.run_core({'SELECTED_ATTACK_STRATEGY': 'alltroops', 'LOOTMAX_ENABLED': True})
        self.assertTrue(any('Loot Maxxing is detached' in line for line in self.logs))

    # ------------------------------------------------------------------ SEARCH
    def test_bad_opponent_is_skipped_then_a_good_one_attacked(self):
        self.world.opponents = [(10_000, 0, 0), (5_000_000, 0, 0)]
        self.run_core()
        self.assertEqual(self.world.taps.count(fp.BATTLE_NEXT_BUTTON), 1)
        self.assertEqual(self.world.attacks, 1)

    def test_search_timeout_returns_recovery(self):
        self.world.open_battle = False
        self.assertEqual(self.run_core(), 'RECOVERY')
        self.assertEqual(self.world.attacks, 0)
        self.assertTrue(any('state=SEARCH expected=battle actual=unknown' in line for line in self.logs))

    def test_unable_to_attack_closes_the_dialog_and_retries_the_cycle(self):
        self.world.unable_left = 1
        self.assertEqual(self.run_core(), 'RECOVERY')        # HOME is gone on the retry
        self.assertEqual(self.world.attacks, 0)
        home_core.tap.assert_any_call(*fp.DIALOG_OKAY_POINT)
        self.assertTrue(any('result=unable_to_attack' in line for line in self.logs))

    # ------------------------------------------------------------------ BATTLE / RETURN_HOME
    def test_battle_timeout_forces_return_home(self):
        self.world.battle_never_ends = True
        self.assertEqual(self.run_core(), 'RECOVERY')
        self.assertTrue(any('state=BATTLE expected=result actual=unknown' in line for line in self.logs))
        self.assertIn('return_home', self.world.taps)

    def test_return_home_timeout_returns_recovery(self):
        self.world.return_home = lambda _adb, _v: None       # the village never comes back
        self.assertEqual(self.run_core(), 'RECOVERY')
        self.assertTrue(any('state=RETURN_HOME expected=home actual=unknown' in line
                            for line in self.logs))

    def test_battle_card_popup_blocks_the_cycle(self):
        self.vision.templates = {'card_claim': {'img': 'x'}}
        self.vision.match_template = lambda *a, **k: (400, 300)
        self.assertEqual(self.run_core(), 'END_CONDITION')
        self.assertTrue(any('BATTLE_CARD_CONTINUE_POINT is outside 860x732' in line
                            for line in self.logs))

    # ------------------------------------------------------------------ Stop / Pause
    def test_stop_in_every_state_ends_the_loop(self):
        for calls in (1, 2, 3, 5):
            with self.subTest(stop_at_pause_call=calls):
                self.reset()
                self.world.stop_at_pause_call = calls
                with self.assertRaises(control.BotStopped):
                    self.run_core()
                self.assertLessEqual(self.world.attacks, 1)

    def test_pause_holds_the_loop_until_resumed(self):
        self.world.paused = True
        box = {}

        def run():
            box['result'] = self.run_core()

        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        threading.Event().wait(0.15)                        # real wait: time.sleep is patched out
        self.assertEqual(self.world.grabs, 0)               # paused before the first frame
        self.world.paused = False
        thread.join(RUN_TIMEOUT)
        self.assertFalse(thread.is_alive())
        self.assertEqual(box.get('result'), 'RECOVERY')
        self.assertEqual(self.world.attacks, 1)

    # ------------------------------------------------------------------ detached features
    def test_no_detached_feature_is_imported_by_the_core(self):
        source = inspect.getsource(home_core)
        imports = [line for line in source.splitlines()
                   if line.lstrip().startswith(('import ', 'from '))]
        for name in DETACHED:
            self.assertFalse(any(line.split()[1].split('.')[0] == name for line in imports),
                             f'{name} must not be imported by home_core')


if __name__ == '__main__':
    unittest.main()
