"""Independent verification tests for Phase 2 refactors (Task 1).

Covers:
  1.1 Vision.find_treasure_hunt / Vision.find_treasure_chest behavior
  1.2 utils.wait_until contract with mocked clock (no real sleeps)
  1.3 utils.feature_due contract and short-circuiting
  1.4 Re-exported ADB path helpers and cost_region_from_* compatibility
"""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))

from emulator import adb             # noqa: E402
from core import control  # noqa: E402
from emulator import startup         # noqa: E402
import utils           # noqa: E402
from vision import vision  # noqa: E402
import walls           # noqa: E402


def _make_vision_stub():
    """Minimal Vision instance without loading on-disk templates or OCR models."""
    v = object.__new__(vision.Vision)
    v.templates = {}
    v.cc_request_templates = {}
    return v


def _make_pattern(h: int, w: int, seed: int = 11) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.integers(20, 235, (h, w), dtype=np.uint8)


class FindTreasureVerificationTest(unittest.TestCase):
    def _screen_with_patch(self, patch_gray: np.ndarray, x: int, y: int) -> np.ndarray:
        screen_gray = np.full((120, 160), 128, dtype=np.uint8)
        ph, pw = patch_gray.shape[:2]
        screen_gray[y:y + ph, x:x + pw] = patch_gray
        return np.repeat(screen_gray[:, :, None], 3, axis=2)

    def test_main_template_exists_returns_center_and_grabs_once(self):
        v = _make_vision_stub()
        tpl_gray = _make_pattern(20, 24, seed=3)
        v.templates['treasure_hunt'] = {'img': tpl_gray, 'w': 24, 'h': 20}
        screen = self._screen_with_patch(tpl_gray, 50, 30)
        grabs = []
        v.grab = lambda: grabs.append(1) or screen

        pos = v.find_treasure_hunt()
        self.assertEqual(pos, (50 + 24 // 2, 30 + 20 // 2))
        self.assertEqual(len(grabs), 1)

    def test_treasure_chest_uses_treasure_chest_key(self):
        v = _make_vision_stub()
        tpl_gray = _make_pattern(18, 22, seed=5)
        v.templates['treasure_chest'] = {'img': tpl_gray, 'w': 22, 'h': 18}
        screen = self._screen_with_patch(tpl_gray, 70, 40)
        grabs = []
        v.grab = lambda: grabs.append(1) or screen

        pos = v.find_treasure_chest()
        self.assertEqual(pos, (70 + 22 // 2, 40 + 18 // 2))
        self.assertEqual(len(grabs), 1)

    def test_missing_template_returns_none_and_still_grabs_once(self):
        v = _make_vision_stub()
        screen = np.zeros((120, 160, 3), dtype=np.uint8)
        grabs = []
        v.grab = lambda: grabs.append(1) or screen

        self.assertIsNone(v.find_treasure_hunt())
        self.assertEqual(len(grabs), 1)

    def test_fallback_cc_request_templates_behavior_documented(self):
        # Phase 2 switched find_treasure_* to match_template(), which falls back to
        # cc_request_templates when templates lacks the key (pre-Phase-2 only checked templates).
        v = _make_vision_stub()
        tpl_gray = _make_pattern(16, 16, seed=9)
        v.cc_request_templates['treasure_hunt'] = {'img': tpl_gray, 'w': 16, 'h': 16}
        screen = self._screen_with_patch(tpl_gray, 20, 25)
        v.grab = lambda: screen

        self.assertEqual(v.find_treasure_hunt(), (28, 33))

    def test_no_match_returns_none(self):
        v = _make_vision_stub()
        tpl_gray = _make_pattern(20, 20, seed=13)
        v.templates['treasure_hunt'] = {'img': tpl_gray, 'w': 20, 'h': 20}
        # Uniform screen -> TM_CCOEFF_NORMED is 0.0 everywhere.
        screen = np.full((120, 160, 3), 50, dtype=np.uint8)
        v.grab = lambda: screen

        self.assertIsNone(v.find_treasure_hunt())

    def test_multiple_matches_returns_best_scoring_location(self):
        v = _make_vision_stub()
        tpl_gray = _make_pattern(20, 20, seed=17)
        v.templates['treasure_chest'] = {'img': tpl_gray, 'w': 20, 'h': 20}
        screen = self._screen_with_patch(tpl_gray, 20, 20)
        # Second slightly degraded copy -> lower correlation than exact copy at (20, 20).
        noisy = np.clip(tpl_gray.astype(np.int16) + 25, 0, 255).astype(np.uint8)
        noisy[0, 0] = (int(noisy[0, 0]) + 80) % 256
        screen[70:90, 100:120] = np.repeat(noisy[:, :, None], 3, axis=2)
        v.grab = lambda: screen

        self.assertEqual(v.find_treasure_chest(), (30, 30))

    def test_threshold_boundary_accepts_085_and_rejects_below(self):
        v = _make_vision_stub()
        tpl_gray = _make_pattern(16, 16, seed=21)
        v.templates['treasure_hunt'] = {'img': tpl_gray, 'w': 16, 'h': 16}
        screen = np.zeros((100, 100, 3), dtype=np.uint8)
        v.grab = lambda: screen

        res_at = np.zeros((85, 85), dtype=np.float32)
        res_at[10, 15] = 0.85
        with patch.object(vision.cv2, 'matchTemplate', return_value=res_at):
            self.assertEqual(v.find_treasure_hunt(), (15 + 8, 10 + 8))

        res_below = np.zeros((85, 85), dtype=np.float32)
        res_below[10, 15] = 0.8499
        with patch.object(vision.cv2, 'matchTemplate', return_value=res_below):
            self.assertIsNone(v.find_treasure_hunt())


class WaitUntilVerificationTest(unittest.TestCase):
    def test_true_immediately_calls_cond_once_without_sleeping(self):
        clock = [100.0]
        sleeps = []
        calls = []

        def fake_time():
            return clock[0]

        def fake_sleep(dt):
            sleeps.append(dt)
            clock[0] += dt

        with patch.object(utils.time, 'time', fake_time), \
             patch.object(utils.time, 'sleep', fake_sleep):
            res = utils.wait_until(lambda: calls.append(1) or True, 5.0, step=1.0)

        self.assertIs(res, True)
        self.assertEqual(len(calls), 1)
        self.assertEqual(sleeps, [])

    def test_zero_and_negative_timeout_skip_loop_and_check_once(self):
        for timeout in (0, -3.5):
            calls = []
            sleeps = []
            with patch.object(utils.time, 'time', return_value=50.0), \
                 patch.object(utils.time, 'sleep', side_effect=sleeps.append):
                res = utils.wait_until(lambda: calls.append(1) or False, timeout, step=1.0)
            self.assertIs(res, False)
            self.assertEqual(len(calls), 1)
            self.assertEqual(sleeps, [])

    def test_polling_interval_and_true_at_deadline(self):
        clock = [10.0]
        sleeps = []
        seen_times = []

        def fake_time():
            return clock[0]

        def fake_sleep(dt):
            sleeps.append(dt)
            clock[0] += dt

        def cond():
            seen_times.append(clock[0])
            return clock[0] >= 12.0

        with patch.object(utils.time, 'time', fake_time), \
             patch.object(utils.time, 'sleep', fake_sleep):
            res = utils.wait_until(cond, 2.0, step=1.0)

        self.assertIs(res, True)
        # t=10.0 (False) -> sleep(1.0) -> t=11.0 (False) -> sleep(1.0) -> t=12.0 (loop exits) -> final cond()
        self.assertEqual(sleeps, [1.0, 1.0])
        self.assertEqual(seen_times, [10.0, 11.0, 12.0])

    def test_exception_and_bot_stopped_propagate(self):
        with patch.object(utils.time, 'time', return_value=0.0):
            with self.assertRaises(ValueError):
                utils.wait_until(lambda: (_ for _ in ()).throw(ValueError('boom')), 5.0)
            with self.assertRaises(control.BotStopped):
                utils.wait_until(lambda: (_ for _ in ()).throw(control.BotStopped('stop')), 5.0)

    def test_final_check_preserves_cond_return_value(self):
        with patch.object(utils.time, 'time', return_value=0.0):
            self.assertEqual(utils.wait_until(lambda: 42, 0), 42)
            self.assertIsNone(utils.wait_until(lambda: None, 0))


class FeatureDueVerificationTest(unittest.TestCase):
    def test_disabled_or_missing_key_short_circuits_time_call(self):
        with patch.object(utils.time, 'time', side_effect=AssertionError('time.time must not run')):
            self.assertIs(utils.feature_due({}, 'X', 0), False)
            self.assertIs(utils.feature_due({'X': False}, 'X', 0), False)
            self.assertIs(utils.feature_due({'X': None}, 'X', 0), False)

    def test_deadline_boundaries_and_mutated_profile_state(self):
        cfg = {'X': True}
        with patch.object(utils.time, 'time', return_value=100.0):
            self.assertIs(utils.feature_due(cfg, 'X', 100.0), True)   # equal to deadline
            self.assertIs(utils.feature_due(cfg, 'X', 99.9), True)    # past deadline
            self.assertIs(utils.feature_due(cfg, 'X', 100.1), False)  # before deadline
            cfg['X'] = False
            self.assertIs(utils.feature_due(cfg, 'X', 99.9), False)


class Phase2ApiCompatibilityTest(unittest.TestCase):
    def test_adb_and_startup_reexport_path_helpers(self):
        self.assertIs(adb._adb_candidates, startup._adb_candidates)
        self.assertIs(adb._resolve_adb_path, startup._resolve_adb_path)

    def test_require_adb_path_keeps_module_specific_prefix(self):
        with patch.object(adb, '_resolve_adb_path', return_value=None):
            with self.assertRaises(FileNotFoundError) as ctx:
                adb._require_adb_path()
            self.assertIn('[ADB]', str(ctx.exception))
        with patch.object(startup, '_resolve_adb_path', return_value=None):
            with self.assertRaises(FileNotFoundError) as ctx:
                startup._require_adb_path()
            self.assertIn('[STARTUP]', str(ctx.exception))

    def test_cost_region_signatures_and_return_types(self):
        for fn in (walls.cost_region_from_gold_button,
                   walls.cost_region_from_elixir_button,
                   walls.cost_region_from_add_button):
            box = fn((100, 200))
            self.assertIsInstance(box, tuple)
            self.assertEqual(len(box), 4)


if __name__ == '__main__':
    unittest.main()
