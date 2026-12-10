"""Resolution contract: 860x732 @ 160 DPI is the ONLY screen the core runtime is calibrated for.

Nothing in the core rescales coordinates, so a frame of another size must be refused with a clear
message instead of being used. These tests lock one definition of the native screen (fixed_points),
the ADB guard that reports a mismatch, and the list of legacy 1600x900 points still waiting to be
re-measured (a new out-of-screen coordinate fails the suite).
"""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))

from emulator import adb          # noqa: E402
from core import fixed_points as fp  # noqa: E402

# Constants still measured on the 1600x900 screen. Every entry is a migration task for the next
# agents, not a licence: remove a name from here when its coordinates are re-cut for 860x732.
LEGACY_COORDINATES = {
    'BATTLE_CARD_CONTINUE_POINT': 'reward-card Continue button (farming battle card)',
    'CAPITAL_ATTACK_CONFIRM_FALLBACK': 'Clan Capital flow, never re-cut for 860',
    'CAPITAL_DISTRICTS': 'Clan Capital district taps',
    'CAPITAL_DISTRICT_ATTACK_POINT': 'Clan Capital district attack',
    'CAPITAL_DISTRICT_PANEL_CLOSE': 'Clan Capital district panel',
    'CAPITAL_MAP_BUTTON': 'Clan Capital map button',
    'CAPITAL_RAID_MAP_BUTTON': 'Clan Capital raid map button',
    'CAPITAL_RETURN_HOME_BUTTON': 'Clan Capital return home',
    'DEPLOY_FOUR_SIDES': 'legacy deploy edges, fallback only (attack.geometry)',
    'DEPLOY_FOUR_SIDES_REVERSED': 'legacy deploy edges, fallback only (attack.geometry)',
    'EVENTS_BUTTON': 'free event rewards chore (disabled on 860)',
    'EVENTS_CLOSE': 'free event rewards chore (disabled on 860)',
    'LEGACY_HOME_SAFE_CLOSE_POINT': 'legacy home tap, disabled chores only',
    'LEGACY_TEMPLATE_CANARY_CLOSE_POINT': 'smart template canary (off by default)',
    'PIGGY_BANK_CONTINUE_POINT': 'login reward popup in main recovery',
    'RETURN_BONUS_CLAIM_POINT': 'return bonus popup in main recovery',
    'RETURN_BONUS_CLOSE_POINT': 'return bonus popup in main recovery',
    'SUPER_TROOP_ACTIVATE_FALLBACK': 'super troop chore (disabled on 860)',
    'SUPER_TROOP_CARD_ROWS': 'super troop chore (disabled on 860)',
    'SUPER_TROOP_DIALOG_CLOSE_FALLBACK': 'super troop chore (disabled on 860)',
    'SUPER_TROOP_POTION_FALLBACK': 'super troop chore (disabled on 860)',
    'SUPER_TROOP_WINDOW_CLOSE_FALLBACK': 'super troop chore (disabled on 860)',
    'WAR_ICON_FALLBACK': 'Clan War button fallback, never re-cut for 860',
    'CLAN_GAMES_ROW_MINUS_OFFSET': 'relative offset, not a screen point',
}

# Name suffixes that hold ranges/offsets/crops, not screen points.
NOT_A_POINT = ('_X', '_DX', '_DY', '_OFFSETS', '_CROP', '_RANGE', '_STEP', '_PITCH', '_SHIFT',
               'PIXEL_CHECKS', 'SELF_HEAL_LABELS', 'GAME_SIZE')


def _pairs(value):
    if isinstance(value, (tuple, list)):
        if len(value) == 2 and all(isinstance(v, (int, float)) for v in value):
            yield tuple(value)
        else:
            for item in value:
                yield from _pairs(item)
    elif isinstance(value, dict):
        for item in value.values():
            yield from _pairs(item)


def _outside_native():
    """{constant: [offending points]} for every coordinate constant outside 860x732."""
    out = {}
    for name in (n for n in dir(fp) if n.isupper()):
        if name.endswith(NOT_A_POINT):
            continue
        bad = [p for p in _pairs(getattr(fp, name))
               if not (0 <= p[0] <= fp.GAME_WIDTH and 0 <= p[1] <= fp.GAME_HEIGHT)]
        if bad:
            out[name] = bad
    return out


class NativeScreenContractTest(unittest.TestCase):
    def test_native_screen_has_one_definition(self):
        self.assertEqual(fp.GAME_SIZE, (860, 732))
        self.assertEqual((fp.GAME_WIDTH, fp.GAME_HEIGHT), fp.GAME_SIZE)
        self.assertEqual(fp.GAME_DPI, 160)
        self.assertEqual((fp.OCR_GAME_WIDTH, fp.OCR_GAME_HEIGHT), fp.GAME_SIZE)

    def test_adb_guard_uses_the_same_definition(self):
        self.assertEqual(adb.EXPECTED_SIZE, fp.GAME_SIZE)
        self.assertEqual(adb.EXPECTED_DPI, fp.GAME_DPI)
        self.assertEqual(adb.DISPLAY_MODES, {'860x732': (860, 732, 160)})

    def test_is_native_takes_a_frame_shape_or_a_screen_size(self):
        self.assertTrue(fp.is_native((860, 732)))          # (w, h) from `wm size`
        self.assertTrue(fp.is_native((732, 860)))          # frame.shape[:2]
        self.assertFalse(fp.is_native((1600, 900)))
        self.assertFalse(fp.is_native((859, 732)))
        self.assertFalse(fp.is_native(None))

    def test_check_screen_size_silent_on_native_and_loud_on_legacy(self):
        with patch.object(adb, 'adb_target', return_value='Physical size: 860x732'), \
                patch.object(adb, 'screen_density', return_value=160), \
                patch('builtins.print') as printed:
            self.assertEqual(adb.check_screen_size(), (860, 732))
        self.assertFalse(any('ERROR' in str(c) or 'WARNING' in str(c) for c in printed.call_args_list))
        with patch.object(adb, 'adb_target', return_value='Physical size: 1600x900'), \
                patch.object(adb, 'screen_density', return_value=300), \
                patch('builtins.print') as printed:
            self.assertEqual(adb.check_screen_size(), (1600, 900))
        said = ' '.join(str(c) for c in printed.call_args_list)
        self.assertIn('ERROR', said)                       # not a silent mismatch
        self.assertIn('860x732', said)                     # and it says which screen is required
        self.assertIn('does not scale', said)

    def test_no_new_coordinate_outside_the_native_screen(self):
        outside = _outside_native()
        self.assertEqual(sorted(outside), sorted(LEGACY_COORDINATES))   # new leaks fail here
        for name, points in outside.items():
            self.assertTrue(points, name)
