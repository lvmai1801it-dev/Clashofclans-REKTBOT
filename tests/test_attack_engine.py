"""Offline tests for the attack deployment engine (deploy_zone + AllTroops grouping).

No emulator, model or real battle: frames and masks are synthetic and every ONNX / red-line /
edge source is mocked. These lock the behaviour added by ATTACK ENGINE V1.0.
"""
import math
import random
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))

from attack import alltroops, attacklogic, deploy_zone   # noqa: E402

SHAPE = (732, 860)


def _frame():
    return np.zeros((SHAPE[0], SHAPE[1], 3), np.uint8)


def _ring(count=30):
    return [(60 + i * 15, 300) for i in range(count)]


def _angle(point, center):
    """Position along a side: the angle around the base centre (what `_sides` sorts by)."""
    return math.atan2(point[1] - center[1], point[0] - center[0])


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

    def test_onnx_only_returns_no_points_without_running_fallbacks(self):
        mask = np.zeros(SHAPE, bool)
        with patch.object(deploy_zone, 'forbidden_mask', side_effect=[None, mask]), \
                patch.object(deploy_zone, '_onnx_ring', return_value=_ring(3)), \
                patch.object(deploy_zone, '_redline_ring') as redline, \
                patch.object(deploy_zone, '_edge_ring') as edge:
            for _ in range(2):
                log = []
                self.assertEqual(deploy_zone.deploy_ring(_frame(), center=(430, 366),
                                                        source_log=log, allow_fallback=False), [])
                self.assertEqual(log, ['no validated drop points'])
        self.assertEqual(deploy_zone.last_stats()['validated'], 0)
        redline.assert_not_called()
        edge.assert_not_called()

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
SIDE_STEP = 30                                                  # px between two SIDE_24 points


def _clustered_side():
    """A side whose ONNX points crowd one end: 10 points 1 px apart, then 10 points 50 px apart."""
    return [(100 + i, 500) for i in range(10)] + [(160 + i * 50, 500) for i in range(10)]


def _holed_side():
    """A side missing its middle (a building hides it): two 200 px stretches, 200 px hole."""
    return [(100 + i * 40, 500) for i in range(6)] + [(500 + i * 40, 500) for i in range(6)]


def _gaps(points):
    """Distance in pixels between consecutive deployments along the side, in deploy order."""
    return [math.dist(a, b) for a, b in zip(points, points[1:])]


class AllTroopsDistributionTest(unittest.TestCase):
    """ATTACK ENGINE V1.4: taps are spread by REAL arc length along the side.

    V1.2/V1.3 sampled by point index, so a stretch with many dense ONNX points soaked up the taps
    while a sparse stretch got none (index distance != distance on the map). These lock the
    arc-length version, measured in pixels, plus the count-correctness rules of V1.4."""

    def test_one_troop_lands_at_the_middle_of_the_actual_length(self):
        for side in (SIDE_24, SIDES['NW'], _clustered_side(), _holed_side()):
            with self.subTest(side=side[:2]):
                lengths = alltroops._arc_lengths(side)
                middle = lengths[-1] / 2
                picked = alltroops._spread(side, 1)[0]
                self.assertEqual(abs(lengths[side.index(picked)] - middle),
                                 min(abs(L - middle) for L in lengths))
                for lane in ([1.0], [7.0], [1234.0]):      # a moved lane cursor never moves it
                    self.assertEqual(alltroops._spread(side, 1, lane), [picked])

    def test_small_stacks_never_start_or_end_on_the_two_corners(self):
        for side in (SIDE_24, _clustered_side()):
            for count in (2, 3, 6, 10):
                with self.subTest(side=side[:1], count=count):
                    pts = alltroops._spread(side, count)
                    self.assertEqual(len(pts), count)
                    self.assertNotIn(side[0], pts)
                    self.assertNotIn(side[-1], pts)

    def test_pixel_gaps_stay_even_on_a_regular_side(self):
        for count in (6, 10):
            with self.subTest(count=count):
                pts = alltroops._spread(SIDE_24, count)
                gaps = _gaps(pts)
                ideal = alltroops._arc_lengths(SIDE_24)[-1] / count
                self.assertLessEqual(max(gaps) - min(gaps), SIDE_STEP)   # one point spacing
                self.assertLessEqual(abs(sum(gaps) / len(gaps) - ideal), SIDE_STEP)
                self.assertGreater(pts[0][0], SIDE_24[0][0])             # neither corner is used
                self.assertLess(pts[-1][0], SIDE_24[-1][0])

    def test_a_dense_stretch_does_not_soak_up_the_taps(self):
        # 10 points 1 px apart, then 6 points 50 px apart: 1.4% of the length is index 0..9.
        side = _clustered_side()
        pts = alltroops._spread(side, 6)
        self.assertEqual(len(set(pts)), 6)
        self.assertLessEqual(sum(p in side[:10] for p in pts), 1)     # dense end gets ~its share
        dense_gaps = _gaps(pts)
        self.assertGreater(min(dense_gaps), 30)                       # taps spread over the length
        self.assertGreater(pts[-1][0], side[9][0] + 100)              # the sparse end is used

    def test_a_hole_in_the_middle_does_not_pull_taps_to_the_ends(self):
        side = _holed_side()                                          # a building hides the middle
        pts = alltroops._spread(side, 6)
        self.assertEqual(len(set(pts)), 6)
        ideal = alltroops._arc_lengths(side)[-1] / 6
        self.assertLessEqual(max(_gaps(pts)), ideal + 200)              # only the hole is jumped
        self.assertTrue(any(p[0] < 150 for p in pts) and any(p[0] > 450 for p in pts))

    def test_more_troops_than_points_uses_every_point_evenly(self):
        for count in (24, 60, 300):
            with self.subTest(count=count):
                pts = alltroops._spread(SIDE_24, count)
                self.assertEqual(len(pts), count)                     # nothing lost
                per_point = {p: pts.count(p) for p in set(pts)}
                self.assertEqual(set(per_point), set(SIDE_24))        # every point used
                self.assertLessEqual(max(per_point.values()) - min(per_point.values()), 1)

    def test_spread_only_returns_points_from_the_given_side(self):
        for count in (1, 2, 6, 10, 24, 60, 300):
            with self.subTest(count=count):
                pts = alltroops._spread(SIDE_24, count)
                self.assertEqual(len(pts), count)
                self.assertTrue(set(pts) <= set(SIDE_24))
        self.assertEqual(alltroops._spread([], 10), [])
        self.assertEqual(alltroops._spread(SIDE_24, 0), [])

    def test_a_side_with_few_points_still_deploys_on_them(self):
        few = SIDES['NW'][:2]
        self.assertEqual(set(alltroops._spread(few, 5)), set(few))

    def test_lane_cursor_makes_consecutive_cards_fill_the_gaps(self):
        lane = [0.0]
        cards = [alltroops._spread(SIDE_24, 6, lane) for _ in range(2)]
        self.assertEqual([len(card) for card in cards], [6, 6])
        self.assertEqual(len(set(cards[0])), 6)
        self.assertEqual(len(set(cards[1])), 6)
        self.assertNotEqual(set(cards[0]), set(cards[1]))              # not the same anchors again
        self.assertGreater(len(set(cards[0]) | set(cards[1])), 6)
        for card in cards:                                            # still evenly spread
            self.assertLessEqual(max(_gaps(card)) - min(_gaps(card)), SIDE_STEP * 3)

    def test_reverse_deploys_the_other_way_round_the_same_points(self):
        forward = alltroops._spread(SIDE_24, 6)
        backward = alltroops._spread(SIDE_24, 6, None, True)
        self.assertEqual(set(forward), set(backward))
        self.assertEqual(backward, list(reversed(forward)))

    def test_unreadable_count_is_unknown_not_empty(self):
        # The real snapshot reader turns a None OCR result into 0; the game hides empty cards, so 0
        # can only mean "unreadable" and the card must still be played.
        tabs = {'troop_giant': (100, 800), 'troop_archer': (180, 800)}
        vision = _CountVision({(100, 800): None, (180, 800): 7})
        counts = attacklogic.read_battle_snapshot(vision, tabs, prefixes=('troop_',))
        self.assertEqual(counts, {'troop_giant': 0, 'troop_archer': 7})
        cards = {name: n for name, _pos, n in alltroops._cards(tabs, counts, lambda _n: True)}
        self.assertEqual(cards, {'troop_giant': alltroops.DEFAULT_TAPS_PER_CARD, 'troop_archer': 7})

    def test_a_large_read_count_is_not_trimmed(self):
        # 300 read troops must all be dropped; MAX_TAPS_PER_CARD only makes the read loud.
        big = {'troop_archer': 300}
        cards = {name: n for name, _pos, n in
                 alltroops._cards({'troop_archer': (180, 800)}, big, lambda _n: True)}
        self.assertEqual(cards, {'troop_archer': 300})
        seen = []

        def spread(n):
            seen.append(n)
            return [(100, 300)] * n

        with patch.object(alltroops, 'read_battle_snapshot', return_value=big), \
                patch.object(alltroops, 'deploy_troop') as troop:
            alltroops._deploy_hidden_troops(_Vision(), {'troop_archer': (180, 800)}, spread)
        self.assertEqual(seen, [300])
        self.assertEqual(len(troop.call_args.args[1]), 300)

    def test_select_sides_dedupes_points_along_the_side(self):
        sides = alltroops._select_sides([*RING, *SIDES['SE'], SIDES['SE'][0]],
                                        CENTER, _frame().shape, None, 4)
        self.assertEqual(sorted(name for name, _pts in sides), sorted(SIDES))
        for _name, points in sides:
            self.assertEqual(len(points), len(set(points)))
            self.assertTrue(set(points) <= set(RING))

    def test_no_side_with_one_point_is_ever_selected(self):
        self.assertEqual(alltroops._select_sides([SIDES['NW'][0]], CENTER, _frame().shape, None, 4),
                         [])

    def test_select_sides_filters_axes_unsafe_and_singletons(self):
        mask = np.zeros(SHAPE, bool)
        invalid = SIDES['NE'][0]
        mask[invalid[1], invalid[0]] = True
        points = [invalid, (430, 200), (200, 366), (859, 731), SIDES['SE'][0], *SIDES['NW'], SIDES['NW'][0]]
        self.assertEqual(alltroops._select_sides(points, CENTER, _frame().shape, mask, 4),
                         [('NW', SIDES['NW'])])

    def test_zone_overlay_marks_only_selected_side_green(self):
        points = SIDES['NW']
        image = alltroops._draw_zone_debug(_frame(), None, RING, CENTER, 'ONNX', 'NW', points)
        for x, y in RING:
            self.assertEqual(tuple(image[y, x]), (0, 255, 0) if (x, y) in points else (110, 110, 110))
        self.assertEqual(tuple(image[CENTER[1], CENTER[0]]), (255, 0, 255))

    def test_waves_overlay_draws_the_points_that_were_really_tapped(self):
        used = {SIDE_24[2]: 3, SIDE_24[12]: 1}
        image = alltroops._draw_waves_debug(_frame(), SIDE_24, [('SE', SIDE_24)], CENTER,
                                            [('wave1 (3)', 'wave1', [SIDE_24[2]])],
                                            used=used, headers=['directions 1/1'])
        for point in used:                                    # blue ring just outside the dot
            self.assertEqual(tuple(image[point[1], point[0] - 9]), (255, 0, 0))
        for point in (SIDE_24[0], SIDE_24[-1]):               # valid but never tapped: green
            self.assertEqual(tuple(image[point[1], point[0]]), (0, 255, 0))


class MultiSideTest(unittest.TestCase):
    """ATTACK ENGINE V1.3: ATTACK_DIRECTIONS picks 1..4 sides; counts split evenly over them."""

    def test_select_sides_returns_the_requested_number_of_distinct_sides(self):
        for k in (1, 2, 3, 4):
            with self.subTest(k=k):
                sides = alltroops._select_sides(RING, CENTER, _frame().shape, None, k)
                names = [name for name, _points in sides]
                self.assertEqual(len(names), k)
                self.assertEqual(len(set(names)), k)                       # never twice
                self.assertTrue(set(names) <= set(SIDES))
                for name, points in sides:
                    self.assertEqual(points, sorted(points, key=lambda p: _angle(p, CENTER)))

    def test_all_directions_uses_every_valid_side(self):
        names = [name for name, _p in alltroops._select_sides(RING, CENTER, _frame().shape, None, 4)]
        self.assertEqual(sorted(names), sorted(SIDES))

    def test_fewer_valid_sides_than_requested_uses_the_valid_ones(self):
        only_two = SIDES['NW'] + SIDES['SE']
        sides = alltroops._select_sides(only_two, CENTER, _frame().shape, None, 4)
        self.assertEqual(sorted(name for name, _p in sides), ['NW', 'SE'])

    def test_no_valid_side_selects_nothing(self):
        self.assertEqual(alltroops._select_sides([], CENTER, _frame().shape, None, 2), [])

    def test_split_is_balanced_and_keeps_every_troop(self):
        for count, sides, expected in ((60, 1, [60]), (60, 2, [30, 30]), (60, 3, [20, 20, 20]),
                                       (60, 4, [15, 15, 15, 15]), (10, 3, [4, 3, 3]),
                                       (2, 3, [1, 1, 0]), (0, 3, [0, 0, 0]), (1, 2, [1, 0]),
                                       (48, 4, [12, 12, 12, 12]), (300, 4, [75, 75, 75, 75])):
            with self.subTest(count=count, sides=sides):
                got = alltroops._split(count, [None] * sides)
                self.assertEqual(got, expected)
                self.assertEqual(sum(got), count)                          # nothing lost, none invented
                self.assertLessEqual(max(got) - min(got), 1)               # at most one apart

    def test_split_rotates_which_side_gets_the_leftover_troop(self):
        handed = [alltroops._split(10, [0, 0, 0], offset) for offset in range(3)]
        self.assertEqual(handed, [[4, 3, 3], [3, 4, 3], [3, 3, 4]])
        totals = [sum(counts) for counts in handed]
        self.assertEqual(totals, [10, 10, 10])

    def test_directions_clamps_and_defaults_from_old_configs(self):
        self.assertEqual(alltroops._directions(None), 1)
        self.assertEqual(alltroops._directions({}), 1)                    # config without the key
        self.assertEqual(alltroops._directions({'ATTACK_DIRECTIONS': 4}), 4)
        self.assertEqual(alltroops._directions({'ATTACK_DIRECTIONS': 9}), 4)
        self.assertEqual(alltroops._directions({'ATTACK_DIRECTIONS': 0}), 1)
        self.assertEqual(alltroops._directions({'ATTACK_DIRECTIONS': 'x'}), 1)


class _CountVision:
    """Vision stub for the REAL read_battle_snapshot: read_troop_count returns per-tab values."""

    def __init__(self, counts):
        self.counts = counts
        self.tab_matches = {}

    def read_troop_count(self, pos, screen=None):
        return self.counts.get(pos)

    def grab(self):
        return _frame()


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
    def _run(self, chosen=('NW',), points=RING, valid_source=True, directions=1, snapshot=None):
        """Run one battle with `random.sample` pinned to `chosen`; returns the patched callables."""
        vision = _Vision()
        hidden = {'troop_archer': (180, 800), 'event_yeti': (500, 800), 'spell_rage': (590, 800)}
        counts = snapshot if snapshot is not None else {'troop_giant': 4, 'troop_archer': 18,
                                                       'event_yeti': 4, 'spell_rage': 2}
        mask = np.zeros(SHAPE, bool)
        def ring(_frame, center, source_log, *, allow_fallback):
            self.assertFalse(allow_fallback)
            source_log.append('deploy_zone.onnx (12 points)' if valid_source else 'outer deploy edges')
            return points
        with patch.object(alltroops, 'set_attack_runtime_settings'), \
             patch.object(alltroops, 'read_battle_snapshot', return_value=counts), \
             patch.object(alltroops.debug_log, 'debuglog_img') as save, \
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
             patch.object(alltroops.random, 'sample',
                          side_effect=lambda eligible, k: [p for p in eligible if p[0] in chosen][:k]) as sample:
            self.assertEqual(alltroops.run_attack(None, vision, {'ATTACK_DIRECTIONS': directions}),
                             'alltroops')
        generate.assert_called_once()
        return sample, siege, troops, heroes, save

    def test_each_battle_selects_sides_once_and_all_waves_keep_them(self):
        for name, points in SIDES.items():
            with self.subTest(side=name):
                sample, siege, troops, heroes, _ = self._run((name,))
                sample.assert_called_once()
                self.assertEqual({n for n, _ in sample.call_args.args[0]}, set(SIDES))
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

    def test_two_directions_split_every_card_between_the_two_sides(self):
        sample, _siege, troops, heroes, _save = self._run(('NW', 'SE'), directions=2)
        self.assertEqual(sample.call_args.args[1], 2)
        allowed = set(SIDES['NW']) | set(SIDES['SE'])
        for call in troops.call_args_list:
            self.assertTrue(set(call.args[1]) <= allowed)          # never a third side
        for call in heroes.call_args_list:
            self.assertIn(call.args[1], allowed)
        giant = [call.args[1] for call in troops.call_args_list if call.args[0] == (100, 800)][0]
        self.assertEqual(len(giant), 4)                            # the card's count, no more, no less
        self.assertEqual(sum(p in SIDES['NW'] for p in giant), 2)  # 4 troops over 2 sides = 2 / 2
        self.assertEqual(sum(p in SIDES['SE'] for p in giant), 2)

    def test_every_direction_and_count_keeps_every_troop_on_the_chosen_sides(self):
        for k in (1, 2, 3, 4):
            sides = sorted(SIDES.items())[:k]
            for count in (1, 2, 6, 10, 24, 60, 300):
                with self.subTest(directions=k, count=count):
                    lanes = {name: [0.0] for name, _p in sides}
                    per_side = {name: 0 for name, _p in sides}
                    taps = []
                    for (name, points), c in zip(sides, alltroops._split(count, sides, 0)):
                        per_side[name] += c
                        got = alltroops._spread(points, c, lanes[name])
                        self.assertEqual(len(got), c)
                        self.assertTrue(set(got) <= set(points))
                        taps += got
                    self.assertEqual(len(taps), count)                 # nothing lost, none invented
                    self.assertEqual(sum(per_side.values()), count)
                    self.assertLessEqual(max(per_side.values()) - min(per_side.values()), 1)

    def test_requested_directions_capped_by_the_valid_sides(self):
        sample = self._run(('NW',), points=SIDES['NW'] + SIDES['SE'], directions=4)[0]
        self.assertEqual(sample.call_args.args[1], 2)                     # only two eligible sides
        self.assertEqual({name for name, _p in sample.call_args.args[0]}, {'NW', 'SE'})

    def test_unknown_troop_count_still_deploys_on_every_selected_side(self):
        # OCR read nothing (0 / missing): the card is played with the fallback, never treated as empty.
        _sample, _siege, troops, _heroes, _save = self._run(
            ('NW', 'SW'), directions=2, snapshot={'troop_giant': 0, 'troop_archer': 6})
        giant = [call.args[1] for call in troops.call_args_list if call.args[0] == (100, 800)][0]
        self.assertEqual(len(giant), alltroops.DEFAULT_TAPS_PER_CARD)
        self.assertEqual(sum(p in SIDES['NW'] for p in giant), 2)
        self.assertEqual(sum(p in SIDES['SW'] for p in giant), 2)

    def test_debug_overlay_is_written_with_the_battle_headers(self):
        _sample, _siege, _troops, _heroes, save = self._run(('NW', 'NE'), directions=2)
        self.assertEqual([call.args[3] for call in save.call_args_list], ['zone', 'classes', 'waves'])

    def test_no_valid_side_and_fallback_source_never_deploy(self):
        for points, valid_source in (([], True), ([SIDES['NW'][0]], True), (RING, False)):
            sample, siege, troops, heroes, _save = self._run(('NW',), points, valid_source)
            for mock in (siege, troops, heroes):
                mock.assert_not_called()
            if valid_source:
                self.assertEqual(sample.call_args.args[0], [])    # nothing eligible: no side chosen
            else:
                sample.assert_not_called()                        # fallback ring: never deployed

    def test_exact_batch_preserves_validated_points_and_default_still_jitters(self):
        from emulator import adb
        with patch.object(adb, '_get_cached_adb_path', return_value='adb'), \
             patch.object(adb, '_get_cached_target', return_value='stub'), \
             patch.object(adb, '_run_subprocess') as run, \
             patch.object(adb.random, 'randint', return_value=2) as jitter:
            adb.tap_batch_small([(200, 270)], exact=True)
            self.assertEqual(run.call_args.args[0][-1], 'input tap 200 270')
            jitter.assert_not_called()
            adb.tap_batch_small([(200, 270)])
            self.assertEqual(run.call_args.args[0][-1], 'input tap 202 272')

    def test_home_core_runs_the_alltroops_engine_once_and_never_sweeps(self):
        # farming._finish_deployment went away with the old loop: AllTroops cleans up its own
        # deployment, and the native core must not add another sweep/hidden-card pass.
        import home_core
        with patch('attack.attacklogic.sweep_leftover_troops') as sweep, \
                patch('attack.attacklogic.deploy_hidden_cards') as hidden, \
                patch.object(home_core, 'zoom_out'), \
                patch.object(_Vision, 'is_in_battle', return_value=True, create=True), \
                patch.object(home_core.alltroops, 'run_attack') as engine:
            self.assertEqual(home_core._attack(None, _Vision(), {'SELECTED_ATTACK_STRATEGY': 'alltroops'}), 'ok')
            engine.assert_called_once()
            sweep.assert_not_called()
            hidden.assert_not_called()


if __name__ == '__main__':
    unittest.main()
