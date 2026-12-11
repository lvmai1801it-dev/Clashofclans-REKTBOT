"""Contract tests for emulator.win32_capture (standalone module, tier 2).

These cover only the paths that need no real window: invalid handles are refused before any GDI
work, an unsupported backend is named, and the resource counter is shaped sanely. The live
window/DPI/minimized behaviour is covered by the W3 validation script (see
reports/WIN32_CAPTURE_W3.md), not by unit tests that would need a desktop session.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))

from emulator import win32_capture as wc   # noqa: E402


class Win32CaptureContractTest(unittest.TestCase):
    def test_invalid_hwnd_never_captures(self):
        for bad in (0, None, 999999999):
            with self.subTest(hwnd=bad):
                frame, info = wc.capture(bad)
                self.assertIsNone(frame)
                self.assertEqual(info['reason'], 'invalid_hwnd')

    def test_unsupported_backend_is_named(self):
        # flags 0/1 are verified black on this surface and deliberately not offered.
        for backend in ('printwindow_0', 'printwindow_client', 'screenshot'):
            with self.subTest(backend=backend):
                frame, info = wc.capture(0, backend)
                self.assertIsNone(frame)
                self.assertEqual(info['reason'], 'unsupported_backend')

    def test_verified_backends_are_the_only_ones_offered(self):
        self.assertEqual(set(wc.BACKENDS),
                         {wc.BITBLT, wc.PRINTWINDOW_FULL, wc.MYBOT})

    def test_find_native_hwnd_of_nothing_is_none(self):
        self.assertIsNone(wc.find_native_hwnd(0))
        self.assertIsNone(wc.find_native_hwnd(None))

    def test_gui_resource_counts_shape(self):
        counts = wc.gui_resource_counts()
        self.assertEqual(set(counts), {'gdi', 'user'})
        self.assertGreaterEqual(counts['gdi'], 0)
        self.assertGreaterEqual(counts['user'], 0)


if __name__ == '__main__':
    unittest.main()
