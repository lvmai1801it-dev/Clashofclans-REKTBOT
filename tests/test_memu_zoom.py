import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'source'))

from emulator import startup


class MemuZoomTests(unittest.TestCase):
    def test_only_matching_adb_instance_receives_zoom(self):
        def run(args, **kwargs):
            replies = {
                ('listvms', '--running'): '0,Other,0,1,100\n2,MEmu,0,1,101\n',
                ('-i', '0', 'execcmd', 'cat /proc/sys/kernel/random/boot_id'): 'other\n',
                ('-i', '2', 'execcmd', 'cat /proc/sys/kernel/random/boot_id'): 'target\n',
                ('zoomout', '-i', '2'): 'SUCCESS: zoom out finished.\n',
            }
            return subprocess.CompletedProcess(args, 0, replies[tuple(args[1:])])

        adb = Mock()
        with patch.object(startup, '_resolve_emulator_executable', return_value='MEmu.exe'), \
                patch.object(Path, 'is_file', return_value=True), \
                patch.object(startup, '_run_subprocess', side_effect=run) as call:
            adb.adb.return_value = 'target\n'
            self.assertTrue(startup.zoom_out_memu(adb))
            self.assertEqual(call.call_args.args[0][1:], ['zoomout', '-i', '2'])
            call.reset_mock()
            adb.adb.return_value = 'no-such-vm\n'
            self.assertFalse(startup.zoom_out_memu(adb))
            self.assertTrue(all(args.args[0][1] != 'zoomout' for args in call.call_args_list))
