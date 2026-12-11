"""Offline test for choosing troop rewards only from a verified Pick a Reward overlay."""
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
import home_core
from vision.vision import Vision


class CompactBattleRewardTests(unittest.TestCase):
    def test_tracks_troop_slot_instead_of_tapping_a_fixed_reward(self):
        vision = Vision.__new__(Vision)
        vision.templates = {}
        vision.cc_request_templates = {}
        for key in ('pick_battle_reward', 'battle_reward_full', 'battle_reward_currency',
                    'battle_reward_troop_frost_yeti', 'battle_reward_troop_ice_minion',
                    'battle_reward_troop_frostmites'):
            path = ROOT / 'runtime/templates_860x732' / (key + '.png')
            img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
            self.assertIsNotNone(img)
            h, w = img.shape
            vision.templates[key] = {'img': img, 'w': w, 'h': h}
        frame = np.zeros((732, 860, 3), np.uint8)

        def paste(key, x, y):
            img = vision.templates[key]['img']
            h, w = img.shape
            frame[y:y+h, x:x+w] = img[..., None]

        for x, key in ((114, 'battle_reward_troop_frost_yeti'),
                       (355, 'battle_reward_troop_ice_minion'),
                       (571, 'battle_reward_troop_frostmites')):
            frame[:] = 0
            paste('pick_battle_reward', 327, 134)
            paste('battle_reward_full', 560 if x < 300 else 121, 272)
            paste(key, x, 433)
            vision.grab = lambda: frame
            adb = Mock()
            with patch.object(home_core.time, 'sleep'), \
                    patch.object(home_core.alltroops, 'deploy_reward_troop') as deploy:
                self.assertTrue(home_core._claim_battle_reward(adb, vision))
            deploy.assert_called_once_with(vision, key.removeprefix('battle_reward_troop_'))
            template = vision.templates[key]
            adb.tap_raw.assert_called_once_with(x + template['w']//2, 433 + template['h']//2 - 78)
            frame[433:464, x:x + template['w']] = 0
            self.assertIsNone(home_core._compact_reward_choice(vision, frame))
            frame[134:169, 327:536] = 0
            self.assertIsNone(home_core._compact_reward_choice(vision, frame))

        frame[:] = 0
        paste('pick_battle_reward', 327, 134)
        paste('battle_reward_currency', 361, 460)
        # A competing troop card does not outrank event material that can be collected.
        paste('battle_reward_troop_ice_minion', 594, 433)
        self.assertEqual(home_core._compact_reward_choice(vision, frame), ('material', (428, 416)))
        paste('battle_reward_full', 350, 272)
        self.assertEqual(home_core._compact_reward_choice(vision, frame), ('ice_minion', (665, 370)))

    def test_reward_deployment_uses_only_positive_count_and_onnx_points(self):
        engine = home_core.alltroops
        frame = np.zeros((732, 860, 3), np.uint8)
        nw = [(400, 320), (410, 330)]
        sw = [(260, 460), (270, 475)]
        ne = [(560, 230), (575, 250)]
        self.assertEqual(engine._event_flanks([('NW', nw)], {'NE': ne, 'SW': sw + [(280, 480)]}),
                         ('SW', 'NE'))
        self.assertEqual(engine._event_flanks([('NW', nw), ('SW', sw)], {'NE': ne}), ('NE',))
        vision = Mock()
        vision.grab.return_value = frame
        vision.event_flanks = ('SW', 'NE')
        vision.event_ring = {'NW': nw, 'SW': sw, 'NE': ne}
        vision.event_center = (430, 366)
        mask = np.zeros(frame.shape[:2], dtype=bool)
        vision.get_townhall_pos.return_value = (430, 366)
        vision.is_in_battle.return_value = True
        key = 'event_ice_minion'
        vision.tab_templates = {key: object()}
        vision.match_template.return_value = None
        vision.detect_tabs.return_value = {key: (58, 677)}
        with patch.object(engine.deploy_zone, 'forbidden_mask', return_value=mask) as find, \
                patch.object(engine, 'wait'), patch.object(engine, 'capture_reward_evidence'), \
                patch.object(engine, 'deploy_troop') as deploy:
            vision.read_troop_count.return_value = 211
            self.assertFalse(engine.deploy_reward_troop(vision, 'ice_minion'))
            find.assert_not_called()
            deploy.assert_not_called()
            vision.read_troop_count.side_effect = [7, 5]
            self.assertTrue(engine.deploy_reward_troop(vision, 'ice_minion'))
            self.assertIs(find.call_args.args[0], frame)
            tab, points = deploy.call_args.args
            self.assertEqual(tab, (58, 677))
            self.assertEqual(len(points), 5)
            self.assertTrue(set(points) <= set(sw))
            self.assertTrue(deploy.call_args.kwargs['exact'])
            for x, y in sw:
                mask[y, x] = True
            vision.read_troop_count.side_effect = None
            vision.read_troop_count.return_value = 3
            self.assertTrue(engine.deploy_reward_troop(vision, 'ice_minion'))
            self.assertTrue(set(deploy.call_args.args[1]) <= set(ne))
            for x, y in ne:
                mask[y, x] = True
            deploy.reset_mock()
            self.assertFalse(engine.deploy_reward_troop(vision, 'ice_minion'))
            deploy.assert_not_called()
