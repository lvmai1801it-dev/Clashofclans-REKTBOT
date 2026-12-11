import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'source'))
import home_core
from vision import home_storage


class HomeStorageTest(unittest.TestCase):
    def setUp(self):
        self.frame = np.zeros((732, 860, 3), dtype=np.uint8)
        self.device = Mock()
        self.vision = Mock()
        self.vision.grab.return_value = self.frame
        self.vision.is_home_village.return_value = True
        self.vision.is_on_builder_base.return_value = False
        self.vision.read_loot.return_value = (90, 80, 20)
        self.vision.read_builders_free.return_value = 1

    def test_cache_and_upgrade_gate(self):
        cache = {}
        caps = {'gold': 100, 'elixir': 100, 'dark': 20}
        cfg = {'UPGRADE_WALLS': True, 'WALL_START_FILL_PERCENT': 100}
        with patch.object(home_storage, 'read_max',
                          side_effect=lambda _a, _v, n, _cur: (caps[n], self.frame)) as read, \
                patch.object(home_core.walls, 'upgrade_walls') as upgrade:
            run = lambda: home_core._prepare(self.device, self.vision, cfg, None, lambda: None, cache)
            self.assertTrue(run())
            self.assertEqual(cache, caps)
            upgrade.assert_not_called()  # Dark is full, but cannot pay for walls.
            cfg['WALL_START_FILL_PERCENT'] = 90
            self.assertTrue(run())
            self.assertEqual(read.call_count, 3)  # Max was retained across checks.
            self.assertEqual(upgrade.call_count, 1)
            self.assertEqual(upgrade.call_args.kwargs['storage_max'], caps)
            cfg['WALL_START_FILL_PERCENT'] = 50
            self.vision.read_loot.return_value = (49, 50, 20)
            self.assertTrue(run())
            self.assertEqual(upgrade.call_count, 2)  # Elixir qualifies even with Gold below threshold.
            self.vision.read_builders_free.return_value = 0
            self.assertTrue(run())
            self.assertEqual(upgrade.call_count, 2)

    def test_max_requires_matching_ocr_then_dismisses_tooltip(self):
        self.vision.match_template.side_effect = [(600, 56)] * 3 + [None] * 3
        self.vision._read_autoit_counter.return_value = 100
        self.vision._read_compact_home_counter.return_value = 101
        with patch.object(home_storage.time, 'sleep'):
            maximum, frame = home_storage.read_max(self.device, self.vision, 'gold', 90)
        self.assertIsNone(maximum)
        self.assertIs(frame, self.frame)
        self.assertEqual([c.args for c in self.device.tap_raw.call_args_list], [(770, 29), home_storage.DISMISS])

    def test_wall_execution_uses_verified_max_and_passes_exact_reserve_budget(self):
        cfg = {'WALL_START_FILL_PERCENT': 50, 'WALL_STOP_FILL_PERCENT': 5}
        self.vision.read_loot.return_value = (90, 70, 20)
        execution = home_core.walls
        with patch.object(execution, '_no_walls_until', 0), \
                patch.object(execution, 'find_wall_entry', return_value=True), \
                patch.object(execution, 'perform_wall_upgrade', return_value='reserve') as purchase, \
                patch.object(execution, 'close_home_menu_and_reset'):
            execution.upgrade_walls(self.device, self.vision, cfg=cfg,
                                    storage_max={'gold': 100, 'elixir': 120})
        self.assertEqual([c.kwargs['budget'] for c in purchase.call_args_list], [85, 64])

    def test_invalid_or_prefixed_hud_counter_uses_verified_second_read(self):
        self.vision.read_loot.return_value = (812_096_121, 80, 20)
        self.vision._read_autoit_counter.return_value = 12_096_121
        self.vision._read_compact_home_counter.return_value = 12_096_121
        amounts = home_storage.read_current(self.vision, self.frame,
                                           {'gold': 16_000_000, 'elixir': 100, 'dark': 20})
        self.assertEqual(amounts['gold'], 12_096_121)
        self.assertEqual(amounts['elixir'], 80)

    def test_wall_debit_uses_confirmed_price_to_crosscheck_secondary_ocr(self):
        self.vision._read_compact_home_counter.return_value = 7_519_539
        verify = home_core.walls._verified_wall_balance
        self.assertEqual(verify(self.vision, self.frame, 'gold', 71_519_539, 7_519_539), 7_519_539)
        self.assertIsNone(verify(self.vision, self.frame, 'gold', 71_519_539, 7_519_538))
