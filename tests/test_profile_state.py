"""Regression tests for profile state isolation (Phase 4, Batch 3).

Characterization tests: they lock the CURRENT cooldown / failure semantics of
check_and_switch_profile_if_needed() offline (fakes for profile_manager, recovery and vision),
plus the loot-full set lifecycle that must not leak across profiles.
"""
import sys
import time as time_mod
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'source'))

import control                          # noqa: E402
import main as main_mod                 # noqa: E402


class FakeVision:
    """Vision stand-in: the switch path applies the merged config to it."""

    def __init__(self):
        self.applied = []

    def apply_runtime_config(self, cfg):
        self.applied.append(dict(cfg))


def _setup_profiles(profiles=('alpha', 'beta')):
    """Install a clean two-profile session state and restore it after the test."""
    saved = {name: getattr(main_mod, name) for name in (
        'active_config', 'active_profiles', 'last_profile_switch', 'current_profile_index',
        'loot_full_confirmed_profiles', 'pending_under_attack_check', 'profile_handoff',
        'handoff_recoveries')}
    main_mod.active_config = {'MULTI_VILLAGE_ENABLED': True,
                              'VILLAGE_SWITCH_MINUTES': 30}
    main_mod.active_profiles = list(profiles)
    main_mod.last_profile_switch = time_mod.time() - 10      # fresh session
    main_mod.current_profile_index = 0
    main_mod.loot_full_confirmed_profiles = set()
    main_mod.pending_under_attack_check = False
    main_mod.profile_handoff = 'ready'
    main_mod.handoff_recoveries = 0
    control.BotControl.reset_session()

    def restore():
        for name, value in saved.items():
            setattr(main_mod, name, value)
    return restore


class ProfileSwitchCooldownTest(unittest.TestCase):
    def setUp(self):
        self._restore = _setup_profiles()
        self.addCleanup(self._restore)

    def _switch(self, force=False, switch_result=True):
        calls = []

        class FakeManager:
            def switch_to_profile(self, name):
                calls.append(name)
                return switch_result

        vision = FakeVision()
        with patch.object(main_mod, '_ensure_mode_screen', return_value='home'), \
             patch.object(main_mod, '_confirm_handoff', return_value=True) as confirm, \
             patch.object(main_mod.recovery, 'run') as recovery_run:
            switched = main_mod.check_and_switch_profile_if_needed(
                FakeManager(), adb=None, vision=vision, global_config=main_mod.active_config,
                recovery=main_mod.recovery, clan_games=None, force=force)
        return switched, calls, confirm, recovery_run

    def test_multi_village_disabled_never_switches(self):
        main_mod.active_config = {'MULTI_VILLAGE_ENABLED': False}
        switched, calls, _confirm, _recovery = self._switch()
        self.assertFalse(switched)
        self.assertEqual(calls, [])
        self.assertEqual(main_mod.current_profile_index, 0)   # unchanged

    def test_cooldown_not_reached_does_not_switch(self):
        switched, calls, _confirm, _recovery = self._switch()
        self.assertFalse(switched)
        self.assertEqual(calls, [])

    def test_force_switches_even_inside_the_cooldown(self):
        main_mod.last_profile_switch = time_mod.time()        # just switched
        switched, calls, confirm, recovery_run = self._switch(force=True)
        self.assertTrue(switched)
        self.assertEqual(calls, ['beta'])
        self.assertEqual(main_mod.current_profile_index, 1)   # advanced AFTER success
        self.assertEqual(main_mod.loot_full_confirmed_profiles, set())
        confirm.assert_called_once()
        recovery_run.assert_not_called()

    def test_failed_switch_keeps_the_same_account_and_does_not_advance(self):
        # Regression lock (5 Dec bug): a failed switch must not grant a fresh play timer or
        # skip the current account; the index only moves after a successful switch.
        main_mod.loot_full_confirmed_profiles.add('alpha')
        main_mod.pending_under_attack_check = False
        switched, calls, _confirm, recovery_run = self._switch(force=True, switch_result=False)
        self.assertTrue(switched)
        self.assertEqual(calls, ['beta'])                     # tried beta...
        self.assertEqual(main_mod.current_profile_index, 0)   # ...but stayed on alpha
        self.assertEqual(main_mod.loot_full_confirmed_profiles, {'alpha'})
        self.assertTrue(main_mod.pending_under_attack_check)
        recovery_run.assert_called_once()

    def test_switch_rotation_wraps_around(self):
        main_mod.current_profile_index = 1
        _switched, calls, _confirm, _recovery = self._switch(force=True)
        self.assertEqual(calls, ['alpha'])

    def test_loot_full_set_survives_a_profile_switch_on_purpose(self):
        # The set is a cross-profile accumulator ("how many accounts are currently full").
        # farming.py clears it the moment any checked profile is NOT full; the switch itself
        # must not touch it or the full-loot STOP_BOT decision would lose its history.
        main_mod.loot_full_confirmed_profiles.add('alpha')
        _switched, _calls, _confirm, _recovery = self._switch(force=True)
        self.assertEqual(main_mod.loot_full_confirmed_profiles, {'alpha'})


class ProfileHandoffStateTest(unittest.TestCase):
    def setUp(self):
        self._restore = _setup_profiles()
        self.addCleanup(self._restore)

    def test_ready_handoff_resets_recovery_counter(self):
        main_mod.handoff_recoveries = 2
        main_mod._set_profile_handoff('ready', 'alpha')
        self.assertEqual(main_mod.profile_handoff, 'ready')
        self.assertEqual(main_mod.handoff_recoveries, 0)

    def test_unconfirmed_handoff_keeps_the_counter(self):
        main_mod.handoff_recoveries = 2
        main_mod._set_profile_handoff('unconfirmed', 'alpha')
        self.assertEqual(main_mod.profile_handoff, 'unconfirmed')
        self.assertEqual(main_mod.handoff_recoveries, 2)

    def test_home_handoff_blocked_until_ready_and_never_for_bb_only(self):
        main_mod.profile_handoff = 'unconfirmed'
        self.assertTrue(main_mod._home_handoff_blocked({}))
        self.assertFalse(main_mod._home_handoff_blocked({'BB_ONLY': True}))
        main_mod._set_profile_handoff('ready', 'alpha')
        self.assertFalse(main_mod._home_handoff_blocked({}))


if __name__ == '__main__':
    unittest.main()
