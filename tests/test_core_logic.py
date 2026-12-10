"""Regression tests for config, wall thresholds, paths and debug dump.

Behaviour under test is what the bot does today (captured by reading the code), not what it
"should" do. External I/O is replaced by mocks and temporary folders, so no emulator, game or
user config is touched.
"""
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))

from core import debug_dump  # noqa: E402
from core import defaults  # noqa: E402
import walls                           # noqa: E402
from profiles import config_manager    # noqa: E402


class ConfigManagerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        ctx = patch.object(config_manager, 'BASE_DIR', self.tmp.name)
        ctx.start()
        self.addCleanup(ctx.stop)

    def test_global_defaults_are_written_on_first_load(self):
        cfg = config_manager.ConfigManager().load()
        self.assertIn('WALL_START_FILL_PERCENT', cfg)
        self.assertEqual(cfg['WALL_START_FILL_PERCENT'], 90)
        self.assertTrue((Path(self.tmp.name) / 'config.json').is_file())

    def test_profile_file_is_filled_with_defaults_and_merged_over_global(self):
        cm = config_manager.ConfigManager()
        cm.save(dict(cm.load(), VILLAGE_SWITCH_MINUTES=42), None)
        cm.save({'SELECTED_ARMY_SLOT': 3}, 'alpha')
        merged = cm.load('alpha')
        # Global-only key comes from the global file.
        self.assertEqual(merged['VILLAGE_SWITCH_MINUTES'], 42)
        # Profile keys are re-filled from defaults.py, so a profile keeps its own copy.
        self.assertEqual(merged['WALL_STOP_FILL_PERCENT'],
                         defaults.WALL_STOP_FILL_PERCENT)
        self.assertEqual(merged['SELECTED_ARMY_SLOT'], 3)
        saved = json.loads((Path(self.tmp.name) / 'alpha' / 'config.json')
                           .read_text(encoding='utf-8'))
        self.assertNotIn('MULTI_VILLAGE_ENABLED', saved)

    def test_none_values_are_read_back_as_false(self):
        path = Path(self.tmp.name) / 'config.json'
        path.write_text(json.dumps({'UPGRADE_WALLS': None, 'VILLAGE_SWITCH_MINUTES': 15}),
                        encoding='utf-8')
        cfg = config_manager.ConfigManager().load()
        self.assertIs(cfg['UPGRADE_WALLS'], False)

    def test_broken_json_falls_back_to_defaults(self):
        (Path(self.tmp.name) / 'config.json').write_text('{not json', encoding='utf-8')
        cfg = config_manager.ConfigManager().load()
        self.assertEqual(cfg['WALL_START_FILL_PERCENT'], 90)

    def test_profile_save_excludes_global_keys_by_removing_them_from_the_input(self):
        # Documented trap: saving to a profile pops GLOBAL_KEYS out of the dict IN PLACE.
        # Callers that reuse the dict afterwards must pass a copy (form_window does).
        cm = config_manager.ConfigManager()
        cfg = dict(cm.load('alpha'))
        self.assertIn('MULTI_VILLAGE_ENABLED', cfg)
        cm.save(cfg, 'alpha')
        self.assertNotIn('MULTI_VILLAGE_ENABLED', cfg)          # mutated in place
        saved = json.loads((Path(self.tmp.name) / 'alpha' / 'config.json')
                           .read_text(encoding='utf-8'))
        self.assertNotIn('MULTI_VILLAGE_ENABLED', saved)

    def test_two_profiles_keep_independent_values(self):
        cm = config_manager.ConfigManager()
        cm.save({'ATTACK_MIN_GOLD': 1000}, 'alpha')
        cm.save({'ATTACK_MIN_GOLD': 2000}, 'beta')
        self.assertEqual(cm.load('alpha')['ATTACK_MIN_GOLD'], 1000)
        self.assertEqual(cm.load('beta')['ATTACK_MIN_GOLD'], 2000)

    def test_unknown_keys_survive_a_round_trip(self):
        cm = config_manager.ConfigManager()
        cm.save({'MY_UNKNOWN_KEY': 'kept'}, 'alpha')
        self.assertEqual(cm.load('alpha')['MY_UNKNOWN_KEY'], 'kept')

    def test_a_deleted_profile_key_is_refilled_with_its_default(self):
        cm = config_manager.ConfigManager()
        cm.save({'ATTACK_MIN_GOLD': 1234}, 'alpha')
        cfg = cm.load('alpha')
        del cfg['ATTACK_MIN_GOLD']
        cm.save(cfg, 'alpha')
        self.assertEqual(cm.load('alpha')['ATTACK_MIN_GOLD'],
                         defaults.ATTACK_MIN_GOLD)          # _ensure_profile_defaults refills

    def test_temporary_strategy_override_is_a_copy_not_persisted(self):
        # war.py / ranked.py pattern: build war_cfg = copy.copy(cfg), override the strategy,
        # never call ConfigManager.save — the persistent profile config stays untouched.
        import copy
        cfg = {'SELECTED_ATTACK_STRATEGY': 'edragon', 'CSV_ATTACK_SCRIPT': None}
        override = copy.copy(cfg)
        override['SELECTED_ATTACK_STRATEGY'] = 'csv'
        override['CSV_ATTACK_SCRIPT'] = 'my_script.csv'
        self.assertEqual(cfg['SELECTED_ATTACK_STRATEGY'], 'edragon')
        self.assertIsNone(cfg['CSV_ATTACK_SCRIPT'])


class BotConfigConcurrencyTest(unittest.TestCase):
    """bot.config has three whole-file read-modify-writers (crb.store 'crb_ui',
    updates.client 'updates', startup 'emulator_config_state'). Without ONE shared lock,
    an interleaved read-modify-write silently loses the other writer's section."""

    def setUp(self):
        import crb.store as store
        import updates.client as client
        from emulator import startup
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'bot.config'
        for module, attr in ((store, 'resolve_writable_path'),):
            ctx = patch.object(module, attr, lambda rel: self.path)
            ctx.start()
            self.addCleanup(ctx.stop)
        # updates.client resolves the path inside its functions; patch the shared module.
        from utils import runtime_paths
        ctx = patch.object(runtime_paths, 'resolve_writable_path', lambda rel: self.path)
        ctx.start()
        self.addCleanup(ctx.stop)
        ctx = patch.object(startup, 'BOT_CONFIG_PATH', self.path)
        ctx.start()
        self.addCleanup(ctx.stop)

    def test_all_three_writers_share_one_lock(self):
        # The ownership contract: one lock object guards every read-modify-write of the file.
        from utils.runtime_paths import BOT_CONFIG_LOCK
        import crb.store as store
        import updates.client as client
        from emulator import startup
        self.assertIs(store.BOT_CONFIG_LOCK, BOT_CONFIG_LOCK)
        self.assertIs(client.BOT_CONFIG_LOCK, BOT_CONFIG_LOCK)
        self.assertIs(startup.BOT_CONFIG_LOCK, BOT_CONFIG_LOCK)

    def test_concurrent_section_saves_keep_every_section(self):
        import threading
        import crb.store as store
        import updates.client as client
        self.path.write_text(json.dumps({'updates': {'check': True},
                                         'crb_ui': {'scheme': 'night'}}), encoding='utf-8')
        errors = []

        def ui_writer():
            try:
                for i in range(25):
                    store.SettingsStore.save_ui_prefs(store.SettingsStore(),
                                                      scheme=f'day{i}', text_scale=1.0)
            except Exception as exc:      # pragma: no cover
                errors.append(repr(exc))

        def update_writer():
            try:
                for i in range(25):
                    client.save_prefs(check=bool(i % 2), last_check=float(i))
            except Exception as exc:      # pragma: no cover
                errors.append(repr(exc))

        threads = [threading.Thread(target=ui_writer),
                   threading.Thread(target=update_writer)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(30)
        self.assertEqual(errors, [])
        final = json.loads(self.path.read_text(encoding='utf-8'))
        self.assertIn('crb_ui', final)
        self.assertIn('updates', final)
        self.assertTrue(final['crb_ui'].get('scheme', '').startswith('day'))
        self.assertIn('check', final['updates'])


class WallThresholdTest(unittest.TestCase):
    def test_defaults_when_nothing_is_set(self):
        start, stop = walls._fill_limits({})
        self.assertAlmostEqual(start, 0.90)
        self.assertAlmostEqual(stop, 0.05)

    def test_values_are_clamped_to_a_sane_range(self):
        # start is clamped to 1..100 and stop to 0..99 (percent -> fraction).
        self.assertEqual(walls._fill_limits({'WALL_START_FILL_PERCENT': 500}), (1.0, 0.05))
        self.assertEqual(walls._fill_limits({'WALL_START_FILL_PERCENT': -5,
                                            'WALL_STOP_FILL_PERCENT': 0}), (0.01, 0.0))

    def test_stop_is_always_below_start(self):
        start, stop = walls._fill_limits({'WALL_START_FILL_PERCENT': 50,
                                          'WALL_STOP_FILL_PERCENT': 90})
        self.assertLess(stop, start)

    def test_storage_fill_reads_the_bars_and_tolerates_missing_values(self):
        class V:
            def get_loot_bar_fill_ratios(self, screen=None):
                return {'gold': 0.42, 'elixir': 0.77}

        fills = walls._storage_fill(V())
        self.assertEqual(set(fills), {'gold', 'elixir', 'dark'})
        self.assertAlmostEqual(fills['gold'], 0.42)
        self.assertEqual(fills['dark'], 0.0)

    def test_storage_fill_returns_zeros_when_the_bar_reader_raises(self):
        class V:
            def get_loot_bar_fill_ratios(self, screen=None):
                raise RuntimeError('no frame')

        self.assertEqual(walls._storage_fill(V()),
                         {'gold': 0.0, 'elixir': 0.0, 'dark': 0.0})

    def test_zero_balance_is_a_number_not_an_unreadable_counter(self):
        class V:
            def grab(self):
                return object()

            def read_loot(self, screen=None):
                return 0, 0, None

        self.assertEqual(walls._read_storage_amounts(V()), (0, 0))

    def test_unreadable_counter_stays_none(self):
        class V:
            def grab(self):
                return object()

            def read_loot(self, screen=None):
                return None, None, None

        self.assertEqual(walls._read_storage_amounts(V()), (None, None))


class WallCostRegionTest(unittest.TestCase):
    """The price probe box: width/height around the tile button, y moved by the feature offset."""

    def test_gold_and_elixir_boxes_sit_above_the_button(self):
        self.assertEqual(walls.cost_region_from_gold_button((100, 200)), (54, 162, 146, 182))
        self.assertEqual(walls.cost_region_from_elixir_button((100, 200)), (54, 162, 146, 182))

    def test_add_button_uses_its_own_offset(self):
        self.assertEqual(walls.cost_region_from_add_button((100, 200)), (54, 242, 146, 262))


class FeatureDueTest(unittest.TestCase):
    """The shared due() predicate that six feature modules import."""

    def test_disabled_feature_is_never_due(self):
        from utils import feature_due
        self.assertFalse(feature_due({}, 'X', 0))

    def test_enabled_and_cooldown_passed(self):
        from utils import feature_due
        self.assertTrue(feature_due({'X': True}, 'X', 0))

    def test_enabled_but_still_cooling_down(self):
        from utils import feature_due
        self.assertFalse(feature_due({'X': True}, 'X', time.time() + 3600))


class RuntimePathsTest(unittest.TestCase):
    def test_writable_path_follows_the_launch_directory(self):
        from utils import runtime_paths
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {'APP_LAUNCH_DIR': tmp}):
                resolved = runtime_paths.resolve_writable_path('profiles/config.json')
        self.assertEqual(Path(resolved), Path(tmp) / 'profiles' / 'config.json')

    def test_absolute_paths_are_passed_through(self):
        from utils import runtime_paths
        with tempfile.TemporaryDirectory() as tmp:
            absolute = Path(tmp) / 'x.json'
            self.assertEqual(runtime_paths.resolve_writable_path(str(absolute)), absolute)


class AdbPathTest(unittest.TestCase):
    """Locks the bundled-first / PATH / loose-copy order the bot has always used."""

    def setUp(self):
        from utils import runtime_paths
        self.rp = runtime_paths
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'app'
        self.root.mkdir()
        for ctx in (patch.dict(os.environ, {'APP_LAUNCH_DIR': str(self.root)}),
                    patch.object(runtime_paths, 'bundle_root',
                                 lambda: Path(self.tmp.name) / 'bundle')):
            ctx.start()
            self.addCleanup(ctx.stop)
        self.exe = 'adb.exe' if os.name == 'nt' else 'adb'

    def test_candidates_keep_the_bundled_order(self):
        got = [Path(p) for p in self.rp.adb_candidates()]
        parent = self.root.parent
        self.assertEqual(got, [
            self.root / 'Tools' / 'adb' / self.exe,
            self.root / 'Tools' / 'platform-tools' / self.exe,
            parent / 'runtime' / 'Tools' / 'platform-tools' / self.exe,
            parent / 'runtime' / 'Tools' / 'adb' / self.exe,
            parent / '.crb' / 'venv' / 'Lib' / 'site-packages' / 'adbutils' / 'binaries' / self.exe,
            self.root / 'adb' / self.exe,
            self.root / self.exe,
        ])

    def test_bundled_copy_wins_over_path(self):
        bundled = self.root / 'Tools' / 'platform-tools' / self.exe
        bundled.parent.mkdir(parents=True)
        bundled.write_bytes(b'')
        with patch.object(self.rp.shutil, 'which', lambda name: '/from/path/adb'):
            self.assertEqual(self.rp.resolve_adb_path(), str(bundled))

    def test_path_wins_over_loose_copy(self):
        loose = self.root / self.exe
        loose.write_bytes(b'')
        with patch.object(self.rp.shutil, 'which', lambda name: '/from/path/adb'):
            self.assertEqual(self.rp.resolve_adb_path(), '/from/path/adb')

    def test_loose_copy_is_the_last_resort(self):
        loose = self.root / self.exe
        loose.write_bytes(b'')
        with patch.object(self.rp.shutil, 'which', lambda name: None):
            self.assertEqual(self.rp.resolve_adb_path(), str(loose))

    def test_nothing_found_returns_none(self):
        with patch.object(self.rp.shutil, 'which', lambda name: None):
            self.assertIsNone(self.rp.resolve_adb_path())


class WaitUntilTest(unittest.TestCase):
    """The shared poll loop that builder_base / capital / ranked import as _wait."""

    def test_true_condition_returns_at_once(self):
        from utils import wait_until
        self.assertTrue(wait_until(lambda: True, 10, step=5))

    def test_a_condition_that_never_holds_returns_false(self):
        from utils import wait_until
        calls = []
        self.assertFalse(wait_until(lambda: calls.append(1) or False, 0, step=5))
        self.assertEqual(len(calls), 1)   # one last check after the deadline

    def test_polls_until_the_condition_holds(self):
        from utils import wait_until
        state = {'n': 0}

        def cond():
            state['n'] += 1
            return state['n'] >= 3

        self.assertTrue(wait_until(cond, 10, step=0.001))
        self.assertEqual(state['n'], 3)


class DebugDumpTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        for ctx in (patch.object(debug_dump, 'resolve_writable_path',
                                 lambda rel: Path(self.tmp.name) / rel),
                    patch.object(defaults, 'DEBUG_IMAGES', True)):
            ctx.start()
            self.addCleanup(ctx.stop)
        debug_dump.reset()

    def test_disabled_writes_nothing(self):
        with patch.object(defaults, 'DEBUG_IMAGES', False):
            self.assertIsNone(debug_dump.dump('walls', _frame(), 'x'))

    def test_enabled_writes_under_the_feature_folder(self):
        path = debug_dump.dump(debug_dump.WALLS, _frame(), 'run', caption='demo')
        self.assertIsNotNone(path)
        self.assertIn(f'{os.sep}walls{os.sep}', path)
        self.assertTrue(Path(path).is_file())

    def test_budget_caps_the_number_of_images(self):
        written = sum(1 for _ in range(debug_dump.MAX_IMAGES_PER_FEATURE + 3)
                      if debug_dump.dump('attack', _frame(), 'b'))
        self.assertEqual(written, debug_dump.MAX_IMAGES_PER_FEATURE)


def _frame():
    import numpy as np
    return np.zeros((732, 860, 3), dtype=np.uint8)


if __name__ == '__main__':
    unittest.main()
