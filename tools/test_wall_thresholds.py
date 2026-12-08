"""Offline checks for the wall start threshold, stop level, and purchase accounting.

The wall logic reads the fill percentage from the HUD bar (fixed ROI, same for every account),
so these tests drive the percentage directly through a stubbed vision.
"""
import io
from contextlib import redirect_stdout
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'source'))

import walls


class WallThresholdTests(unittest.TestCase):
    def setUp(self):
        context = patch.object(walls, '_no_walls_until', 0)
        context.start()
        self.addCleanup(context.stop)

    def run_visit(self, gold, elixir, prices, fills=None, outcome='upgraded',
                  update_balance=True, bar_drop_per_buy=None):
        """gold/elixir are the counters; `fills` is the starting bar percentage (0..1).

        The bar is recomputed from the counter each read: `bar_drop_per_buy` is how much of
        the bar one purchase of that resource removes (default 0 = the bar never moves).
        """
        amounts = {'gold': gold, 'elixir': elixir}
        start_fills = fills or {'gold': 1.0, 'elixir': 0.0}
        drop = bar_drop_per_buy or {'gold': 0.0, 'elixir': 0.0}
        bought = {'gold': 0, 'elixir': 0}
        spent = []
        log = io.StringIO()

        def read_amounts(_vision, screen=None):
            return amounts['gold'], amounts['elixir']

        def read_fills(_vision, screen=None):
            return {
                'gold': max(0.0, min(1.0, start_fills['gold']
                                      - drop['gold'] * bought['gold'])),
                'elixir': max(0.0, min(1.0, start_fills['elixir']
                                        - drop['elixir'] * bought['elixir'])),
                'dark': 0.0,
            }

        def buy(_adb, _vision, _stats, use_gold, use_elixir):
            self.assertNotEqual(use_gold, use_elixir)
            name = 'gold' if use_gold else 'elixir'
            spent.append(name)
            if outcome == 'upgraded' and update_balance:
                amounts[name] -= prices.get(name, 1)
                bought[name] += 1
            return outcome

        cfg = {'WALL_START_FILL_PERCENT': 90, 'WALL_STOP_FILL_PERCENT': 5}
        vision = type('V', (), {
            'grab': staticmethod(lambda: None),
            'read_loot': staticmethod(lambda screen=None: (amounts['gold'], amounts['elixir'], 0)),
            'get_loot_bar_fill_ratios': staticmethod(read_fills),
        })()
        with (patch.object(walls, '_read_storage_amounts', side_effect=read_amounts),
              patch.object(walls, '_storage_fill', side_effect=read_fills),
              patch.object(walls, 'find_wall_entry', return_value=True) as search,
              patch.object(walls, 'perform_wall_upgrade', side_effect=buy),
              patch.object(walls, 'close_home_menu_and_reset'), redirect_stdout(log)):
            walls.upgrade_walls(None, vision, cfg=cfg)
        return amounts, spent, search.call_count, log.getvalue()

    def test_below_start_does_not_search(self):
        _, spent, searches, log = self.run_visit(500, 500, {}, fills={'gold': 0.5, 'elixir': 0.5})
        self.assertEqual((spent, searches), ([], 0))
        self.assertIn('waiting for 90%', log)

    def test_gold_spends_while_its_bar_is_above_the_stop_level(self):
        # Full gold bar, 5% stop. Each wall costs 20% of the bar, so the loop must run out of
        # bar before it reaches the per-visit cap.
        _, spent, _, _ = self.run_visit(
            160_000, 0, {'gold': 8_000},
            fills={'gold': 1.0, 'elixir': 0.0},
            bar_drop_per_buy={'gold': 0.20, 'elixir': 0.0})
        self.assertTrue(spent and set(spent) == {'gold'}, spent)
        self.assertLess(len(spent), walls.MAX_WALL_UPGRADES_PER_VISIT,
                        f'{len(spent)} purchases: the bar should have stopped it')

    def test_each_qualified_bar_is_spent_from(self):
        # Both bars full; one purchase takes a fifth of a bar, so both resources get used.
        _, spent, _, _ = self.run_visit(
            160_000, 160_000, {'gold': 8_000, 'elixir': 8_000},
            fills={'gold': 1.0, 'elixir': 1.0},
            bar_drop_per_buy={'gold': 0.20, 'elixir': 0.20})
        self.assertEqual(set(spent), {'gold', 'elixir'}, spent)

    def test_elixir_can_start_with_an_empty_gold_bar(self):
        _, spent, _, _ = self.run_visit(
            0, 50_000, {'elixir': 1},
            fills={'gold': 0.0, 'elixir': 1.0},
            bar_drop_per_buy={'gold': 0.0, 'elixir': 0.20})
        self.assertEqual(set(spent), {'elixir'}, spent)

    def test_unavailable_purchase_does_not_increment_the_summary(self):
        _, spent, searches, log = self.run_visit(
            50_000, 0, {}, fills={'gold': 1.0, 'elixir': 0.0}, outcome=None)
        self.assertEqual((spent, searches), (['gold'], 1))
        self.assertIn('no upgrade made', log)
        self.assertNotIn('wall upgrade(s) this cycle', log)

    def test_no_further_purchase_when_balance_did_not_decrease(self):
        _, spent, searches, log = self.run_visit(
            50_000, 0, {}, fills={'gold': 1.0, 'elixir': 0.0}, update_balance=False)
        self.assertEqual((spent, searches), (['gold'], 1))
        self.assertIn('could not verify a lower balance', log)


if __name__ == '__main__':
    unittest.main()
