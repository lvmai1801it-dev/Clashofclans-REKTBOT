"""Unit checks for tools/win32_capture_research.py pure helpers (no Windows calls needed)."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'tools'))

import win32_capture_research as cr  # noqa: E402


class StatsAndMetricsTest(unittest.TestCase):
    def test_stats_of_median_p95(self):
        s = cr.stats_of([10.0, 20.0, 30.0, 40.0, 50.0], 1, 'm')
        self.assertEqual(s['n'], 5)
        self.assertEqual(s['failures'], 1)
        self.assertEqual(s['median_ms'], 30.0)
        self.assertEqual(s['max_ms'], 50.0)
        self.assertEqual(s['p95_ms'], 50.0)          # nearest-rank: ceil(0.95*5)=5th value
        self.assertEqual(s['p95_rank'], 5)
        many = cr.stats_of([float(i) for i in range(1, 51)], 0, 'm')
        self.assertEqual(many['p95_ms'], 48.0)       # ceil(0.95*50)=48th value

    def test_frame_correctness_black_is_not_a_pass(self):
        ref = np.full((732, 860, 3), 90, np.uint8)
        black = np.zeros((732, 860, 3), np.uint8)
        verdict = cr.frame_correctness(black, ref)
        self.assertTrue(verdict['api_ok'])           # the API returned a frame...
        self.assertFalse(verdict['correct'])         # ...that is still wrong
        self.assertTrue(cr.frame_correctness(ref.copy(), ref)['correct'])
        self.assertIsNone(cr.frame_correctness(ref.copy(), None)['correct'])
        self.assertIsNone(cr.frame_correctness(None, ref)['correct'])

    def test_frame_metrics_black_frame(self):
        arr = np.zeros((732, 860, 3), np.uint8)
        self.assertFalse(cr.frame_metrics(arr)['ok'])
        self.assertTrue(cr.frame_metrics(arr)['black_frame'])

    def test_diff_ratio_identical_and_shifted(self):
        arr = np.full((10, 10, 3), 100, np.uint8)
        self.assertEqual(cr.diff_ratio(arr, arr.copy()), 0.0)
        other = arr.copy()
        other[:, :, 0] = 255
        self.assertGreater(cr.diff_ratio(arr, other), 0.0)


if __name__ == '__main__':
    unittest.main()
