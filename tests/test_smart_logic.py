"""Regression tests for the pure decision logic in smart/ and scheduler.

All of these are side-effect free once their inputs are provided; nothing here touches the
game, the emulator or the user's config files.
"""
import sys
import time
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))

import scheduler                     # noqa: E402
from smart import economy, goals, ledger   # noqa: E402


class GoalParseTest(unittest.TestCase):
    def test_stop_after_attacks(self):
        changes, unknown = goals.parse('stop after 20 attacks')
        keys = {key: value for key, value, _why in changes}
        self.assertIs(keys['END_CONDITIONS_ENABLED'], True)
        self.assertEqual(keys['END_AFTER_ATTACKS'], 20)
        self.assertEqual(unknown, [])

    def test_stop_after_hours(self):
        changes, _ = goals.parse('stop after 2 hours')
        keys = {key: value for key, value, _why in changes}
        self.assertEqual(keys['END_AFTER_HOURS'], 2)

    def test_minimum_gold(self):
        changes, _ = goals.parse('at least 500k gold')
        keys = {key: value for key, value, _why in changes}
        self.assertEqual(keys['ATTACK_MIN_GOLD'], 500_000)

    def test_negated_switch_is_turned_off(self):
        changes, _ = goals.parse('do not upgrade walls')
        keys = {key: value for key, value, _why in changes}
        self.assertIs(keys['UPGRADE_WALLS'], False)

    def test_unrelated_text_is_reported_as_unknown(self):
        changes, unknown = goals.parse('make me a sandwich')
        self.assertEqual(changes, [])
        self.assertEqual(len(unknown), 1)


class EconomyTest(unittest.TestCase):
    def test_worth_ignores_a_resource_that_is_full(self):
        offer = (1_000_000, 1_000_000, 0)
        both = economy.worth(offer, full={'gold': False, 'elixir': False, 'dark': False},
                             dark_weight=60)
        gold_full = economy.worth(offer, full={'gold': True, 'elixir': False, 'dark': False},
                                  dark_weight=60)
        self.assertGreater(both, gold_full)

    def test_best_cutoff_returns_a_cutoff_inside_the_observed_range(self):
        values = [100, 200, 300, 400, 500, 600, 700, 800]
        cutoff, best_rate, base_rate, skips = economy.best_cutoff(
            values, bonus_value=50, cycle=90, next_seconds=5, next_cost=0, max_skips=5)
        self.assertGreaterEqual(cutoff, min(values))
        self.assertLessEqual(cutoff, max(values))
        self.assertGreaterEqual(best_rate, 0)
        self.assertGreaterEqual(skips, 0)


class LedgerCheckTest(unittest.TestCase):
    def test_a_consistent_attack_has_no_flags(self):
        self.assertEqual(ledger.check_attack((1000, 2000, 0), stars=1,
                                             won=(1000, 2000, 0), known_bonus={}), [])

    def test_three_stars_with_less_loot_than_offered_is_flagged(self):
        # TOLERANCE['gold'] is 1,500, so the drop must be larger than that.
        flags = ledger.check_attack((5_000, 2_000, 0), stars=3,
                                    won=(1_000, 2_000, 0), known_bonus={})
        self.assertTrue(any('gold' in f for f in flags), flags)

    def test_a_drop_inside_the_tolerance_is_not_flagged(self):
        flags = ledger.check_attack((2_000, 2_000, 0), stars=3,
                                    won=(1_000, 2_000, 0), known_bonus={})
        self.assertEqual(flags, [])

    def test_no_offer_means_nothing_to_check(self):
        self.assertEqual(ledger.check_attack((0, 0, 0), stars=2, won=(10, 10, 10),
                                             known_bonus={}), [])


class SchedulerTest(unittest.TestCase):
    def test_active_hours_wraps_midnight(self):
        cfg = {'SCHED_ACTIVE_HOURS_ENABLED': True, 'SCHED_START_HOUR': 22,
               'SCHED_END_HOUR': 6}
        self.assertTrue(scheduler.in_active_hours(cfg, now=datetime(2026, 1, 1, 23)))
        self.assertTrue(scheduler.in_active_hours(cfg, now=datetime(2026, 1, 1, 2)))
        self.assertFalse(scheduler.in_active_hours(cfg, now=datetime(2026, 1, 1, 12)))

    def test_active_hours_disabled_always_passes(self):
        self.assertTrue(scheduler.in_active_hours(
            {'SCHED_ACTIVE_HOURS_ENABLED': False}, now=datetime(2026, 1, 1, 3)))

    def test_start_equal_end_means_always(self):
        cfg = {'SCHED_ACTIVE_HOURS_ENABLED': True, 'SCHED_START_HOUR': 7,
               'SCHED_END_HOUR': 7}
        self.assertTrue(scheduler.in_active_hours(cfg, now=datetime(2026, 1, 1, 4)))

    def test_end_condition_after_attacks(self):
        class Stats:
            total_attacks = 5

        reason = scheduler.end_condition(Stats(), {'END_CONDITIONS_ENABLED': True,
                                                   'END_AFTER_ATTACKS': 5})
        self.assertIn('5 attacks', reason)

    def test_end_condition_after_hours_uses_the_session_start(self):
        class Stats:
            total_attacks = 0

        original = scheduler._state.get('session_start')
        try:
            scheduler._state['session_start'] = time.time() - 2 * 3600
            reason = scheduler.end_condition(Stats(), {'END_CONDITIONS_ENABLED': True,
                                                       'END_AFTER_HOURS': 1})
        finally:
            scheduler._state['session_start'] = original
        self.assertIn('hours played', reason)

    def test_disabled_end_conditions_return_none(self):
        self.assertIsNone(scheduler.end_condition(object(), {'END_CONDITIONS_ENABLED': False}))


if __name__ == '__main__':
    unittest.main()
