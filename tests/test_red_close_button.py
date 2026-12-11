import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))

from actions import find_red_close_button
from vision.vision import Vision
import main


class RedCloseButtonTests(unittest.TestCase):
    def test_uses_moved_red_template_but_ignores_gray_match_and_red_block(self):
        path = ROOT / 'runtime/templates_860x732/upgrades/upgrade_window_close.png'
        template = cv2.imread(str(path), cv2.IMREAD_COLOR)
        self.assertIsNotNone(template)
        h, w = template.shape[:2]
        vision = Vision.__new__(Vision)
        vision.templates = {'upgrade_window_close': {'img': template, 'h': h, 'w': w}}
        frame = np.zeros((732, 860, 3), dtype=np.uint8)
        for x, y in ((130, 230), (860 - w, 732 - h)):
            frame[:] = 0
            frame[y:y + h, x:x + w] = template
            self.assertEqual(find_red_close_button(vision, frame), (x + w // 2, y + h // 2))
        frame[y:y + h, x:x + w] = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)[..., None]
        self.assertIsNone(find_red_close_button(vision, frame))
        frame[y:y + h, x:x + w] = (0, 0, 255)
        self.assertIsNone(find_red_close_button(vision, frame))
        self.assertIsNone(find_red_close_button(vision, None))

    def test_startup_taps_detected_x_then_confirms_home(self):
        vision = Mock()
        frame = np.zeros((732, 860, 3), dtype=np.uint8)
        vision.template_dir = 'test'
        vision.templates = {}
        vision.grab.return_value = frame
        vision.is_on_builder_base.return_value = False
        vision.is_home_village.side_effect = [False, True, True]
        vision.match_template.return_value = None
        vision.read_loot.return_value = (10, 20, None)
        with patch.object(main, 'adb') as adb, patch.object(main.time, 'sleep'), \
                patch.object(main.actions, 'find_red_close_button', return_value=(120, 400)) as find:
            self.assertEqual(main._check_compact_display(vision), (True, 'ready'))
            self.assertEqual(find.call_count, 1)
            self.assertIs(find.call_args.args[1], frame)
            adb.tap_raw.assert_called_once_with(120, 400)
            adb.back.assert_not_called()
