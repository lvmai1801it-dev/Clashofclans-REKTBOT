"""Offline tests for the attack deployment engine (deploy_zone + AllTroops grouping).

No emulator, model or real battle: frames and masks are synthetic and every ONNX / red-line /
edge source is mocked. These lock the behaviour added by ATTACK ENGINE V1.0.
"""
import random
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))

from attack import alltroops, deploy_zone   # noqa: E402

SHAPE = (732, 860)


def _frame():
    return np.zeros((SHAPE[0], SHAPE[1], 3), np.uint8)


def _ring(count=30):
    return [(60 + i * 15, 300) for i in range(count)]


class DeployZoneValidationTest(unittest.TestCase):
    def test_valid_point_rejects_margin_bounds_and_forbidden_pixels(self):
        mask = np.zeros(SHAPE, bool)
        mask[300, 200] = True
        self.assertTrue(deploy_zone._valid_point((201, 300), SHAPE, mask))
        self.assertFalse(deploy_zone._valid_point((200, 300), SHAPE, mask))
        self.assertFalse(deploy_zone._valid_point((0, 300), SHAPE, None))
        self.assertFalse(deploy_zone._valid_point((859, 300), SHAPE, None))
        self.assertFalse(deploy_zone._valid_point((200, 731), SHAPE, None))

    def test_dedupe_is_stable_and_drops_out_of_bounds_after_validation(self):
        points = [(10, 20), (10, 20), (11.4, 20.4), (5, 5)]
        self.assertEqual(deploy_zone._dedupe(points), [(10, 20), (11, 20), (5, 5)])

    def test_onnx_ring_is_validated_and_stats_name_the_real_source(self):
        mask = np.zeros(SHAPE, bool)
        mask[300, 310] = True
        raw = _ring() + [_ring()[0], (900, 300), (310, 300)]
        with patch.object(deploy_zone, 'forbidden_mask', return_value=mask), \
                patch.object(deploy_zone, '_onnx_ring', return_value=raw), \
                patch.object(deploy_zone, '_redline_ring') as redline, \
                patch.object(deploy_zone, '_edge_ring') as edge:
            log = []
            ring = deploy_zone.deploy_ring(_frame(), center=(430, 366), source_log=log)
        self.assertEqual(len(ring), 30)
        self.assertEqual(log, ['deploy_zone.onnx (30 points)'])
        stats = deploy_zone.last_stats()
        self.assertEqual((stats['raw'], stats['validated'], stats['rejected']), (32, 30, 2))
        self.assertEqual(stats['source'], log[0])
        redline.assert_not_called()
        edge.assert_not_called()
        for x, y in ring:
            self.assertTrue(deploy_zone._valid_point((x, y), SHAPE, mask))

    def test_fallback_order_red_line_then_outer_edges(self):
        with patch.object(deploy_zone, 'forbidden_mask', return_value=None), \
                patch.object(deploy_zone, '_redline_ring', return_value=[]), \
                patch.object(deploy_zone, '_edge_ring', return_value=_ring(40)):
            log = []
            ring = deploy_zone.deploy_ring(_frame(), source_log=log)
        self.assertEqual(len(ring), 40)
        self.assertEqual(log, ['outer deploy edges (fallback, 40 points)'])
        self.assertIn('outer deploy edges', deploy_zone.last_stats()['source'])

    def test_missing_source_returns_empty_ring_and_says_so(self):
        with patch.object(deploy_zone, 'forbidden_mask', return_value=None), \
                patch.object(deploy_zone, '_redline_ring', return_value=[]), \
                patch.object(deploy_zone, '_edge_ring', return_value=[]):
            log = []
            ring = deploy_zone.deploy_ring(_frame(), source_log=log)
        self.assertEqual(ring, [])
        self.assertEqual(log, ['no validated drop points'])

    def test_disabled_model_uses_fallback_and_clears_stale_class_map(self):
        deploy_zone._last_cls = np.ones(SHAPE, np.uint8)
        deploy_zone.ENABLED['on'] = False
        try:
            with patch.object(deploy_zone, 'forbidden_mask') as forbidden, \
                    patch.object(deploy_zone, '_redline_ring', return_value=_ring(30)):
                deploy_zone.deploy_ring(_frame())
        finally:
            deploy_zone.ENABLED['on'] = True
        forbidden.assert_not_called()
        self.assertIsNone(deploy_zone.last_mask())
        self.assertIsNone(deploy_zone.last_classes())

    def test_mask_center_uses_the_largest_class_one_blob(self):
        cls = np.zeros(SHAPE, np.uint8)
        cls[100:200, 400:500] = 1
        cls[400:430, 100:130] = 1
        cx, cy = deploy_zone._mask_center(cls, SHAPE)
        self.assertAlmostEqual(cx, 449.5, delta=1.0)
        self.assertAlmostEqual(cy, 149.5, delta=1.0)


class AllTroopsGroupingTest(unittest.TestCase):
    def test_spread_is_deterministic_and_evenly_anchored_from_shared_offset(self):
        ring = [(80 + i * 20, 300) for i in range(24)]
        random.seed(11)
        first = alltroops._spread(ring, 10, start=3)
        random.seed(11)
        second = alltroops._spread(ring, 10, start=3)
        self.assertEqual(first, second)
        self.assertEqual(len(first), 10)
        # 10 troops / 3 per spot -> 4 anchors: 3, 9, 15, 21 (evenly spaced 6 apart)
        for point, anchor in zip(first, [ring[i] for i in (3, 3, 3, 9, 9, 9, 15, 15, 21, 21)]):
            self.assertLessEqual(abs(point[0] - anchor[0]), 7)
            self.assertLessEqual(abs(point[1] - anchor[1]), 6)

    def test_jitter_that_leaves_safe_ground_falls_back_to_the_ring_point(self):
        ring = [(200, 300), (240, 300), (280, 300)]
        mask = np.ones(SHAPE, bool)          # every jittered pixel is forbidden
        stats = {'corrected': 0}
        with patch.object(alltroops, 'jitter', side_effect=lambda x, y: (x + 5, y + 1)):
            points = alltroops._spread(ring, 3, mask, start=0, stats=stats)
        self.assertEqual(points, [ring[0], ring[1], ring[2]])
        self.assertEqual(stats['corrected'], 3)

    def test_empty_ring_never_crashes(self):
        self.assertEqual(alltroops._spread([], 10), [])

    def test_safe_jitter_without_mask_only_jitters(self):
        with patch.object(alltroops, 'jitter', return_value=(201, 299)):
            self.assertEqual(alltroops._safe_jitter((200, 300)), (201, 299, False))

    def test_nearest_anchor_is_the_validated_ring_point_closest_to_the_townhall(self):
        ring = [(100, 100), (500, 300), (200, 600)]
        self.assertEqual(alltroops._nearest(ring, (480, 310)), (500, 300))


if __name__ == '__main__':
    unittest.main()
