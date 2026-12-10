"""Regression tests for the HUD storage-bar percentage.

These run the real Vision measurement on synthetic 860x732 frames: no emulator, no game, no
screenshots. They lock the behaviour that the wall thresholds depend on.
"""
import sys
import unittest
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))

from vision import vision as vision_mod  # noqa: E402

VISION = vision_mod.Vision(display_size=(860, 732))


def make_frame(name, fill):
    """A 860x732 frame whose `name` bar is `fill` (0..1) of the way lit, right-aligned."""
    frame = np.zeros((732, 860, 3), dtype=np.uint8)
    box = VISION._BAR_BOXES[name]
    x1, x2 = box['x']
    y1, y2 = box['rows']
    lo, hi = box['hue']
    hue_mid = (lo + hi) // 2

    hsv = np.zeros((732, 860, 3), dtype=np.uint8)
    # The empty part of the bar is dull: same hue, low saturation and value.
    hsv[y1:y2, x1:x2] = (hue_mid, 60, 90)
    width = x2 - x1
    filled = int(round(width * fill))
    if filled:
        hsv[y1:y2, x2 - filled:x2] = (hue_mid, 230, 235)
    frame = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
    return frame


class BarFillTest(unittest.TestCase):
    def test_empty_bar_reads_zero(self):
        ratios = VISION.get_loot_bar_fill_ratios(make_frame('gold', 0.0))
        self.assertLess(ratios['gold'], 0.05)

    def test_full_bar_reads_one(self):
        ratios = VISION.get_loot_bar_fill_ratios(make_frame('gold', 1.0))
        self.assertGreater(ratios['gold'], 0.95)

    def test_ratio_tracks_the_fill(self):
        for fill in (0.25, 0.5, 0.75):
            ratios = VISION.get_loot_bar_fill_ratios(make_frame('gold', fill))
            self.assertAlmostEqual(ratios['gold'], fill, delta=0.06,
                                   msg=f'fill={fill} -> {ratios["gold"]}')

    def test_each_resource_is_measured_on_its_own_bar(self):
        frame = make_frame('gold', 1.0)
        frame = np.where(make_frame('elixir', 0.0) > 0, make_frame('elixir', 0.0), frame)
        ratios = VISION.get_loot_bar_fill_ratios(frame)
        self.assertGreater(ratios['gold'], 0.95)
        self.assertLess(ratios['elixir'], 0.05)

    def test_a_short_frame_returns_zeros_instead_of_raising(self):
        ratios = VISION.get_loot_bar_fill_ratios(np.zeros((100, 100, 3), dtype=np.uint8))
        self.assertEqual(ratios, {'gold': 0.0, 'elixir': 0.0, 'dark': 0.0})

    def test_none_and_empty_frames_are_safe(self):
        self.assertEqual(VISION.get_loot_bar_fill_ratios(np.zeros((0, 0, 3), np.uint8)),
                         {'gold': 0.0, 'elixir': 0.0, 'dark': 0.0})


class DigitHelperTest(unittest.TestCase):
    def test_digits_are_extracted_from_ocr_text(self):
        self.assertEqual(vision_mod._digits_to_int('1 234 567'), 1234567)

    def test_text_without_digits_returns_none(self):
        # None means "could not read"; callers rely on that to stay distinct from a 0 balance.
        self.assertIsNone(vision_mod._digits_to_int('x'))


if __name__ == '__main__':
    unittest.main()
