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
    def test_is_safe_point_rejects_margin_bounds_and_forbidden_pixels(self):
        mask = np.zeros(SHAPE, bool)
        mask[300, 200] = True
        self.assertTrue(deploy_zone.is_safe_point((201, 300), SHAPE, mask))
        self.assertFalse(deploy_zone.is_safe_point((200, 300), SHAPE, mask))
        self.assertFalse(deploy_zone.is_safe_point((0, 300), SHAPE))
        self.assertFalse(deploy_zone.is_safe_point((859, 300), SHAPE))
        self.assertFalse(deploy_zone.is_safe_point((200, 731), SHAPE))
        # no mask (ONNX off): static UI rectangles still apply, without any allocation
        self.assertTrue(deploy_zone.is_safe_point((200, 300), SHAPE))
        self.assertFalse(deploy_zone.is_safe_point((100, 700), SHAPE))   # troop bar
        self.assertFalse(deploy_zone.is_safe_point((100, 100), SHAPE))   # loot panel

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
            self.assertTrue(deploy_zone.is_safe_point((x, y), SHAPE, mask))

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
        # only the jittered pixels (+5, +1) are forbidden; the ring anchors themselves are safe
        ring = [(200, 300), (240, 300), (280, 300)]
        mask = np.zeros(SHAPE, bool)
        for x, y in ring:
            mask[y + 1, x + 5] = True
        stats = {'corrected': 0}
        with patch.object(alltroops, 'jitter', side_effect=lambda x, y: (x + 5, y + 1)):
            points = alltroops._spread(ring, 3, mask, start=0, stats=stats)
        self.assertEqual(points, ring)
        self.assertEqual(stats['corrected'], 3)

    def test_empty_ring_never_crashes(self):
        self.assertEqual(alltroops._spread([], 10), [])

    def test_safe_jitter_without_mask_only_jitters(self):
        with patch.object(alltroops, 'jitter', return_value=(201, 299)):
            self.assertEqual(alltroops._safe_jitter((200, 300)), ((201, 299), False))

    def test_jitter_with_onnx_disabled_falls_back_away_from_ui(self):
        # ONNX off (no mask): jitter into the troop-bar UI falls back to the safe anchor instead
        with patch.object(alltroops, 'jitter', return_value=(100, 650)):
            self.assertEqual(alltroops._safe_jitter((200, 300)), ((200, 300), True))

    def test_jitter_near_screen_edge_never_returns_a_known_invalid_point(self):
        with patch.object(alltroops, 'jitter', return_value=(860, 300)):
            self.assertEqual(alltroops._safe_jitter((845, 300)), ((845, 300), True))
            self.assertEqual(alltroops._safe_jitter((855, 300)), (None, True))

    def test_invalid_original_anchor_is_skipped_not_returned(self):
        ring = [(100, 700), (200, 300)]        # first anchor sits in the troop-bar UI
        with patch.object(alltroops, 'jitter', side_effect=lambda x, y: (x, y)):
            self.assertEqual(alltroops._spread(ring, 2, start=0), [(200, 300)])

    def test_tank_and_dps_counts_share_compatible_grid_anchors(self):
        ring = [(60 + i * 8, 300) for i in range(96)]
        with patch.object(alltroops, 'jitter', side_effect=lambda x, y: (x, y)):
            tanks = alltroops._spread(ring, 4, start=8)
            dps = alltroops._spread(ring, 18, start=8)
        self.assertEqual(len(tanks), 4)
        self.assertEqual(len(dps), 18)
        self.assertTrue(set(tanks) <= set(dps))

    def test_nearest_anchor_is_the_validated_ring_point_closest_to_the_townhall(self):
        ring = [(100, 100), (500, 300), (200, 600)]
        self.assertEqual(alltroops._nearest(ring, (480, 310)), (500, 300))

    def test_debug_images_accept_siege_and_hero_tuple_coordinates(self):
        frame = _frame()
        stats = {'raw': 3, 'validated': 2, 'rejected': 1, 'origin': (430, 366),
                 'mask_center': (440, 330)}
        zone = alltroops._draw_zone_debug(frame, None, [(200, 300)], (430, 366), 'src', stats)
        waves = alltroops._draw_waves_debug(frame, [(200, 300)], (430, 366),
                                            [('wave', 'wave1', [(201, 300)])],
                                            siege_point=(202, 300), corrected=1)
        self.assertEqual(zone.shape, frame.shape)
        self.assertEqual(waves.shape, frame.shape)


class _Vision:
    """Minimal fake vision for run_attack: fixed tabs, frame and town hall, no device."""

    TABS = {'troop_giant': (100, 800), 'troop_archer': (180, 800), 'hero_queen': (260, 800),
            'hero_duke': (340, 800), 'siege_blimp': (420, 800)}

    def detect_tabs(self):
        return dict(self.TABS)

    def get_townhall_pos(self):
        return (430, 366)

    def grab(self):
        return _frame()


class RunAttackIntegrationTest(unittest.TestCase):
    def test_siege_hero_duke_and_leftover_receive_coordinate_tuples(self):
        ring = [(60 + i * 8, 300) for i in range(96)]
        siege_calls, hero_calls, troop_calls, events = [], [], [], []

        def deploy_siege(tabs, point, vision=None):
            siege_calls.append(point)
            events.append('siege')
            return True

        def deploy_troop(pos, pts):
            troop_calls.append((pos, list(pts)))
            events.append(('troop', pos))

        with patch.object(alltroops, 'set_attack_runtime_settings', lambda cfg: None), \
                patch.object(alltroops, 'read_battle_snapshot',
                             side_effect=[{'troop_giant': 4, 'troop_archer': 18},
                                          {'troop_giant': 2}]), \
                patch.object(alltroops, '_save_debug', lambda *a, **k: None), \
                patch.object(alltroops, 'bar_is_full', return_value=False), \
                patch.object(alltroops, 'deploy_siege_if_present', deploy_siege), \
                patch.object(alltroops, 'deploy_troop', deploy_troop), \
                patch.object(alltroops, 'deploy_heroes',
                             lambda tabs, pt, heroes: hero_calls.append((pt, heroes))), \
                patch.object(alltroops, 'retap_heroes', lambda *a: None), \
                patch.object(alltroops, 'wait_before_retap', lambda s: None), \
                patch.object(alltroops, 'wait', lambda s: None), \
                patch.object(alltroops, 'sweep_leftover_troops',
                             lambda v: events.append('sweep')), \
                patch.object(alltroops, 'jitter', side_effect=lambda x, y: (x, y)), \
                patch.object(deploy_zone, 'deploy_ring', return_value=ring), \
                patch.object(deploy_zone, 'last_mask', return_value=None), \
                patch.object(deploy_zone, 'last_classes', return_value=None), \
                patch.object(deploy_zone, 'last_stats',
                             return_value={'raw': 96, 'validated': 96, 'rejected': 0,
                                           'origin': (430, 366), 'mask_center': None}), \
                patch.object(deploy_zone, 'onnx_ready', return_value=(False, 'off')):
            random.seed(7)
            result = alltroops.run_attack(None, _Vision())

        self.assertEqual(result, 'alltroops')
        self.assertEqual(siege_calls, [alltroops._nearest(ring, (430, 366))])
        self.assertEqual(len(hero_calls), 2)                 # queen, then duke
        for point, _heroes in hero_calls:
            self.assertIsInstance(point, tuple)
            self.assertEqual(len(point), 2)
            self.assertTrue(all(isinstance(v, int) for v in point))
            self.assertTrue(deploy_zone.is_safe_point(point, SHAPE))
        self.assertEqual(hero_calls[1][1], [{'name': 'hero_duke'}])
        wave1 = [pts for pos, pts in troop_calls if pos == (100, 800)]
        wave2 = [pts for pos, pts in troop_calls if pos == (180, 800)]
        self.assertEqual([len(p) for p in wave1], [4, 2])    # wave 1 giants, then 2 leftovers
        self.assertEqual([len(p) for p in wave2], [18])
        self.assertTrue(set(wave1[0]) <= set(wave2[0]))      # shared grid anchors
        for _pos, pts in troop_calls:
            for pt in pts:
                self.assertTrue(deploy_zone.is_safe_point(pt, SHAPE))
        self.assertEqual(events[-1], 'sweep')                # shared sweep stays the last resort


if __name__ == '__main__':
    unittest.main()
