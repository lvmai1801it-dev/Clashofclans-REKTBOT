import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'source'))
from attack import alltroops


class RageCastTest(unittest.TestCase):
    def test_rage_casts_the_stack_in_rows_across_occupied_sides(self):
        v = Mock()
        v.grab.return_value = np.zeros((732, 860, 3), np.uint8)
        v.grab.return_value[664:688, 356:384] = (240, 0, 225)
        v.is_in_battle.return_value = True
        v.match_template.return_value = None
        initial = {'spell_rage': (300, 676)}
        v.detect_tabs.return_value = {'spell_rage': (370, 676)}  # live tile, not the old tile
        sides = [('NW', [(300, 260), (320, 240)]), ('SE', [(580, 480), (600, 460)])]
        drops = [(300, 260), (320, 240), (300, 260), (580, 480)]
        with patch.object(alltroops, 'deploy_troop') as cast:
            v.read_troop_count.return_value = 0
            self.assertFalse(alltroops._rage_after_troops(v, initial, sides, drops, (430, 370)))
            cast.assert_not_called()
            v.read_troop_count.return_value = 4
            v.match_template.return_value = (431, 152)
            self.assertFalse(alltroops._rage_after_troops(v, initial, sides, drops, (430, 370)))
            cast.assert_not_called()
            v.match_template.return_value = None
            self.assertTrue(alltroops._rage_after_troops(v, initial, sides, drops, (430, 370)))
            cast.assert_called_once_with((370, 676), [(348, 294), (354, 288), (532, 439), (539, 433)], exact=True)
            cast.reset_mock()
            v.read_troop_count.return_value = None
            self.assertTrue(alltroops._rage_after_troops(v, initial, sides, drops[:3], (430, 370), 4))
            points = cast.call_args.args[1]
            self.assertEqual(len(points), 4)
            self.assertEqual(len(set(points)), 4)
            self.assertEqual(points, sorted(points))
            self.assertTrue(all(x < 430 and y < 370 for x, y in points))
