"""Regression tests for config, wall thresholds, paths and debug dump.

Behaviour under test is what the bot does today (captured by reading the code), not what it
"should" do. External I/O is replaced by mocks and temporary folders, so no emulator, game or
user config is touched.
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))

import debug_dump                      # noqa: E402
import defaults                        # noqa: E402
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
