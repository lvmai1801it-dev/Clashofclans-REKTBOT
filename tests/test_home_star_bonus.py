import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'source'))
from actions import claim_home_star_bonus


class HomeStarBonusTest(unittest.TestCase):
    def test_claim_requires_both_bonus_title_and_button(self):
        frame = np.zeros((732, 860, 3), dtype=np.uint8)
        adb, vision = Mock(), Mock()
        with patch('actions.time.sleep'):
            vision.match_template.side_effect = [None]
            self.assertFalse(claim_home_star_bonus(adb, vision, frame))
            vision.match_template.side_effect = [(420, 189), None]
            self.assertFalse(claim_home_star_bonus(adb, vision, frame))
            adb.tap_raw.assert_not_called()
            vision.match_template.side_effect = [(420, 189), (418, 540)]
            self.assertTrue(claim_home_star_bonus(adb, vision, frame))
            adb.tap_raw.assert_called_once_with(418, 540)
