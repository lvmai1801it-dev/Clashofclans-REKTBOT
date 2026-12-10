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


CENTER = (430, 366)
SIDES = {
    'NW': [(200, 270), (235, 240), (285, 210)],
    'NE': [(550, 210), (600, 240), (645, 270)],
    'SE': [(550, 510), (600, 480), (645, 445)],
    'SW': [(200, 445), (235, 480), (285, 510)],
}
RING = sum(SIDES.values(), [])


SIDE_24 = [(60 + i * 30, 500) for i in range(24)]               # ordered along one side


class AllTroopsDistributionTest(unittest.TestCase):
    """ATTACK ENGINE V1.2: even distribution along the one selected side.

    The old `_anchors` always started and ended on the first and last point of the side, so every
    card dumped its troops on the same two corners. These lock the slot-centre distribution that
    replaced it (the previous test locked the corner behaviour itself)."""

    def test_one_troop_lands_on_the_middle_of_the_side(self):
        self.assertEqual(alltroops._spread(SIDE_24, 1), [SIDE_24[12]])
        self.assertEqual(alltroops._spread(SIDES['NW'], 1), [SIDES['NW'][1]])

    def test_small_stacks_never_start_or_end_on_the_two_corners(self):
        for count in (2, 3, 6, 10):
            with self.subTest(count=count):
                pts = alltroops._spread(SIDE_24, count)
                self.assertEqual(len(pts), count)
                self.assertNotIn(SIDE_24[0], pts)
                self.assertNotIn(SIDE_24[-1], pts)

    def test_points_are_spread_over_the_whole_side(self):
        for count, expected in ((6, 6), (10, 10), (24, 24)):
            with self.subTest(count=count):
                idx = sorted({SIDE_24.index(p) for p in alltroops._spread(SIDE_24, count)})
                self.assertEqual(len(idx), expected)
                gaps = [b - a for a, b in zip(idx, idx[1:])]
                if len(gaps) > 1:                    # even spacing: no gap more than one step off
                    self.assertLessEqual(max(gaps) - min(gaps), 1)
                self.assertLess(idx[0], len(SIDE_24) // 4)
                self.assertGreater(idx[-1], len(SIDE_24) * 3 // 4)

    def test_more_troops_than_points_uses_every_point_evenly(self):
        for count in (24, 60):
            with self.subTest(count=count):
                pts = alltroops._spread(SIDE_24, count)
                self.assertEqual(len(pts), count)                     # nothing lost
                per_point = {p: pts.count(p) for p in set(pts)}
                self.assertEqual(set(per_point), set(SIDE_24))        # every point used
                self.assertLessEqual(max(per_point.values()) - min(per_point.values()), 1)

    def test_spread_only_returns_points_from_the_given_side(self):
        for count in (1, 6, 24, 60):
            with self.subTest(count=count):
                self.assertTrue(set(alltroops._spread(SIDE_24, count)) <= set(SIDE_24))
        self.assertEqual(alltroops._spread([], 10), [])
        self.assertEqual(alltroops._spread(SIDE_24, 0), [])

    def test_uneven_spacing_and_a_hole_in_the_middle_still_spread(self):
        # Real ONNX rings are denser in some stretches and can miss a whole stretch (a building).
        side = [(60 + i, 300) for i in range(8)] + [(400 + i * 60, 300) for i in range(8)]
        pts = alltroops._spread(side, 6)
        self.assertEqual(len(set(pts)), 6)
        self.assertLessEqual(max(side.index(p) for p in pts) - min(side.index(p) for p in pts), 15)
        self.assertTrue(any(p in side[:8] for p in pts) and any(p in side[8:] for p in pts))

    def test_a_side_with_few_points_still_deploys_on_them(self):
        few = SIDES['NW'][:2]
        self.assertEqual(set(alltroops._spread(few, 5)), set(few))

    def test_lane_cursor_makes_the_next_card_fill_the_gaps(self):
        lane = [0.0]
        first = alltroops._spread(SIDE_24, 6, lane)
        second = alltroops._spread(SIDE_24, 6, lane)
        self.assertEqual(len(set(first)), 6)
        self.assertEqual(len(set(second)), 6)
        self.assertGreater(len(set(first) | set(second)), 6)           # not the same anchors again

    def test_reverse_deploys_the_other_way_round_the_same_points(self):
        forward = alltroops._spread(SIDE_24, 6)
        backward = alltroops._spread(SIDE_24, 6, None, True)
        self.assertEqual(set(forward), set(backward))
        self.assertEqual(backward, list(reversed(forward)))

    def test_select_side_dedupes_points_along_the_side(self):
        side, points = alltroops._select_side([*RING, *SIDES['SE'], SIDES['SE'][0]],
                                              CENTER, _frame().shape, None)
        self.assertEqual(len(points), len(set(points)))
        self.assertTrue(set(points) <= set(RING))

    def test_no_side_with_one_point_is_ever_selected(self):
        self.assertEqual(alltroops._select_side([SIDES['NW'][0]], CENTER, _frame().shape, None),
                         (None, []))

    def test_select_side_filters_axes_unsafe_and_singletons(self):
        mask = np.zeros(SHAPE, bool)
        invalid = SIDES['NE'][0]
        mask[invalid[1], invalid[0]] = True
        points = [invalid, (430, 200), (200, 366), (859, 731), SIDES['SE'][0], *SIDES['NW'], SIDES['NW'][0]]
        self.assertEqual(alltroops._select_side(points, CENTER, _frame().shape, mask), ('NW', SIDES['NW']))

    def test_zone_overlay_marks_only_selected_side_green(self):
        points = SIDES['NW']
        image = alltroops._draw_zone_debug(_frame(), None, RING, CENTER, 'ONNX', 'NW', points)
        for x, y in RING:
            self.assertEqual(tuple(image[y, x]), (0, 255, 0) if (x, y) in points else (110, 110, 110))
        self.assertEqual(tuple(image[CENTER[1], CENTER[0]]), (255, 0, 255))

    def test_waves_overlay_draws_the_points_that_were_really_tapped(self):
        used = {SIDE_24[2]: 3, SIDE_24[12]: 1}
        image = alltroops._draw_waves_debug(_frame(), SIDE_24, SIDE_24, CENTER,
                                            [('wave1 (4)', 'wave1', list(used))],
                                            used=used, side='NW')
        for point in used:
            self.assertEqual(tuple(image[point[1], point[0] - 9]), (255, 0, 0))   # blue ring
        for point in (SIDE_24[0], SIDE_24[-1]):                                  # never tapped
            self.assertEqual(tuple(image[point[1], point[0]]), (0, 255, 0))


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
    def _run(self, chosen, points=RING, valid_source=True):
        vision = _Vision()
        hidden = {'troop_archer': (180, 800), 'event_yeti': (500, 800), 'spell_rage': (590, 800)}
        snapshot = {'troop_giant': 4, 'troop_archer': 18, 'event_yeti': 4, 'spell_rage': 2}
        mask = np.zeros(SHAPE, bool)
        def ring(_frame, center, source_log):
            source_log.append('deploy_zone.onnx (12 points)' if valid_source else 'outer deploy edges')
            return points
        with patch.object(alltroops, 'set_attack_runtime_settings'), \
             patch.object(alltroops, 'read_battle_snapshot', return_value=snapshot), \
             patch.object(alltroops, '_save_debug'), \
             patch.object(alltroops, 'bar_is_full', return_value=True), \
             patch.object(vision, 'detect_tabs', side_effect=[vision.TABS, hidden, vision.TABS, vision.TABS]), \
             patch.object(alltroops, 'deploy_siege_if_present') as siege, \
             patch.object(alltroops, 'deploy_troop') as troops, \
             patch.object(alltroops, 'deploy_heroes') as heroes, \
             patch.object(alltroops, 'swipe'), patch.object(alltroops.time, 'sleep'), \
             patch.object(alltroops, 'retap_heroes'), patch.object(alltroops, 'wait_before_retap'), \
             patch.object(alltroops, 'wait'), \
             patch('attack.lootmax.find_unknown_cards', return_value=[(555, 800, 2, 'troop'), (560, 800, 1, 'spell')]), \
             patch.object(deploy_zone, 'deploy_ring', side_effect=ring) as generate, \
             patch.object(deploy_zone, 'last_mask', return_value=mask), \
             patch.object(deploy_zone, 'last_classes', return_value=None), \
             patch.object(deploy_zone, 'last_stats', return_value={'mask_center': CENTER}), \
             patch.object(alltroops.random, 'choice', side_effect=lambda eligible: next(pair for pair in eligible if pair[0] == chosen)) as choice:
            self.assertEqual(alltroops.run_attack(None, vision), 'alltroops')
        generate.assert_called_once()
        return choice, siege, troops, heroes

    def test_each_battle_selects_once_and_all_waves_keep_that_side(self):
        for side, points in SIDES.items():
            with self.subTest(side=side):
                choice, siege, troops, heroes = self._run(side)
                choice.assert_called_once()
                self.assertEqual({name for name, _ in choice.call_args.args[0]}, set(SIDES))
                siege.assert_called_once()
                self.assertIn(siege.call_args.args[1], points)
                self.assertTrue(siege.call_args.kwargs['exact'])
                self.assertEqual([call.args[2][0]['name'] for call in heroes.call_args_list],
                                 ['hero_queen', 'hero_duke'])
                self.assertTrue(all(call.args[1] in points for call in heroes.call_args_list))
                self.assertEqual([call.args[0] for call in troops.call_args_list].count((100, 800)), 2)
                self.assertTrue({(500, 800), (555, 800)} <= {call.args[0] for call in troops.call_args_list})
                for call in troops.call_args_list:
                    self.assertTrue(call.kwargs['exact'])
                    self.assertNotIn(call.args[0], ((590, 800), (560, 800)))
                    self.assertTrue(set(call.args[1]) <= set(points))

    def test_no_valid_side_and_fallback_source_never_deploy(self):
        for points, valid_source in (([], True), ([SIDES['NW'][0]], True), (RING, False)):
            for mock in self._run('NW', points, valid_source):
                mock.assert_not_called()

    def test_exact_batch_preserves_validated_points_and_default_still_jitters(self):
        import adb
        with patch.object(adb, '_get_cached_adb_path', return_value='adb'), \
             patch.object(adb, '_get_cached_target', return_value='stub'), \
             patch.object(adb, '_run_subprocess') as run, \
             patch.object(adb.random, 'randint', return_value=2) as jitter:
            adb.tap_batch_small([(200, 270)], exact=True)
            self.assertEqual(run.call_args.args[0][-1], 'input tap 200 270')
            jitter.assert_not_called()
            adb.tap_batch_small([(200, 270)])
            self.assertEqual(run.call_args.args[0][-1], 'input tap 202 272')

    def test_farming_does_not_sweep_alltroops_but_keeps_other_strategies(self):
        import farming
        with patch('attack.attacklogic.sweep_leftover_troops') as sweep, \
             patch('attack.attacklogic.deploy_hidden_cards') as hidden:
            vision = _Vision()
            farming._finish_deployment(vision, 'alltroops')
            sweep.assert_not_called()
            hidden.assert_not_called()
            farming._finish_deployment(vision, 'edragon')
            sweep.assert_called_once_with(vision)
            hidden.assert_called_once()


if __name__ == '__main__':
    unittest.main()
