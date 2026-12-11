"""Offline contract checks. Use tools/win32_capture_fixture.py for the Windows matrix."""
from contextlib import nullcontext
import ctypes
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

import numpy as np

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

    def test_pointer_width_and_signatures(self):
        width = ctypes.sizeof(ctypes.c_void_p)
        for handle in (wc._HWND, wc._HDC, wc._HBITMAP, wc._HGDIOBJ, wc._HANDLE, wc.wintypes.LPARAM):
            self.assertEqual(ctypes.sizeof(handle), width)
        self.assertIs(wc._user32.GetDC.restype, wc._HDC)
        self.assertEqual(wc._gdi32.SelectObject.argtypes, [wc._HDC, wc._HGDIOBJ])
        self.assertEqual(wc._kernel32.GetCurrentProcess.argtypes, [])
        self.assertEqual(ctypes.sizeof(wc._BitmapInfoHeader), 40)

    def test_discovery_enumerates_once_dedupes_and_prefers_deep_render(self):
        root, sibling, wrapper, child, deep, hidden = range(10, 16)
        parents = {sibling: root, wrapper: root, child: wrapper, deep: child, hidden: wrapper}
        api = Mock()
        api.GetAncestor.side_effect = lambda hwnd, _kind: parents.get(hwnd)
        api.IsWindowVisible.side_effect = lambda hwnd: hwnd != hidden
        with patch.object(wc, '_user32', api), patch.object(wc, '_native_dpi', return_value=nullcontext(2)), \
             patch.object(wc, '_enum_children', return_value=[sibling, wrapper, deep, deep, hidden, child]) as enum, \
             patch.object(wc, 'is_native_size', side_effect=lambda hwnd: hwnd != wrapper) as size, \
             patch.object(wc, 'window_text', return_value=''), \
             patch.object(wc, '_window_string', side_effect=lambda hwnd, _getter:
                          'RenderWindowWindow' if hwnd in (deep, hidden) else ''):
            self.assertEqual(wc.find_native_hwnd(root), deep)
        enum.assert_called_once_with(root)
        self.assertEqual([call.args[0] for call in size.call_args_list], [root, sibling, wrapper, deep, child])

    def test_discovery_ties_prefer_shallow_then_lowest_hwnd(self):
        api = Mock()
        api.GetAncestor.side_effect = lambda hwnd, _kind: {15: 12, 12: 10, 11: 10}[hwnd]
        with patch.object(wc, '_user32', api), patch.object(wc, '_native_dpi', return_value=nullcontext(2)), \
             patch.object(wc, '_enum_children', return_value=[15, 12, 11]), \
             patch.object(wc, 'is_native_size', side_effect=lambda hwnd: hwnd != 10), \
             patch.object(wc, '_render_rank', return_value=2):
            self.assertEqual(wc.find_native_hwnd(10), 11)

    def test_dpi_null_override_is_not_cached_as_success(self):
        api = Mock()
        api.SetThreadDpiAwarenessContext.return_value = None
        with patch.object(wc, '_user32', api), patch.object(wc, 'thread_dpi_awareness', return_value=1):
            for _ in range(2):
                with wc._native_dpi() as aware:
                    self.assertEqual(aware, 1)
        self.assertEqual(api.SetThreadDpiAwarenessContext.call_count, 2)

    def test_dpi_is_verified_and_context_restored_on_exception(self):
        api = Mock()
        api.SetThreadDpiAwarenessContext.side_effect = [101, 102]
        with patch.object(wc, '_user32', api), patch.object(wc, 'thread_dpi_awareness', side_effect=[1, 2]):
            with self.assertRaisesRegex(ValueError, 'fixture'):
                with wc._native_dpi() as aware:
                    self.assertEqual(aware, 2)
                    raise ValueError('fixture')
        self.assertEqual(api.SetThreadDpiAwarenessContext.call_args.args, (101,))

    def test_native_resolution_and_dpi_are_independent(self):
        state = dict(valid=True, visible=True, minimized=False, dpi=144, client_size=[860, 732],
                     thread_dpi_awareness=2)
        frame = np.full((732, 860, 3), 64, dtype=np.uint8)
        with patch.object(wc, '_capture', return_value=frame) as take:
            self.assertIs(wc._capture_result(321, wc.BITBLT, state)[0], frame)
            self.assertEqual(wc._capture_result(321, wc.BITBLT, dict(state, client_size=[688, 586])),
                             (None, 'wrong_size'))
            self.assertEqual(wc._capture_result(321, wc.BITBLT, dict(state, thread_dpi_awareness=1)),
                             (None, 'dpi_unverified'))
            self.assertEqual(wc._capture_result(321, wc.BITBLT, dict(state, dpi=None)), (None, 'dpi_unverified'))
        take.assert_called_once()

    def test_black_frame_is_not_success(self):
        state = dict(valid=True, visible=True, minimized=False, dpi=96, client_size=[860, 732],
                     thread_dpi_awareness=2)
        with patch.object(wc, '_capture', return_value=np.zeros((732, 860, 3), dtype=np.uint8)):
            self.assertEqual(wc._capture_result(321, wc.BITBLT, state), (None, 'black_frame'))

    def test_bitmap_is_top_down_bgr_and_partial_reads_fail(self):
        def read(dc, bitmap, start, rows, buf, bmi, usage):
            hdr = ctypes.cast(bmi, ctypes.POINTER(wc._BitmapInfo)).contents.header
            self.assertEqual((hdr.biWidth, hdr.biHeight, hdr.biBitCount), (1, -2, 32))
            ctypes.memmove(buf, bytes([9, 40, 200, 255, 12, 72, 10, 0]), 8)
            return rows

        with patch.object(wc._gdi32, 'GetDIBits', side_effect=read):
            result = wc._bitmap_to_array(123, 456, 1, 2)
        self.assertEqual(result.tolist(), [[[9, 40, 200]], [[12, 72, 10]]])
        with patch.object(wc._gdi32, 'GetDIBits', return_value=1):
            self.assertIsNone(wc._bitmap_to_array(123, 456, 1, 2))

    def test_select_deselect_and_cleanup_order(self):
        for select, restore, error in ((900, 800, False), (0, 0, False),
                                       (wc._HGDI_ERROR, 0, False), (900, 0, False), (900, 800, True)):
            with self.subTest(select=select, restore=restore, error=error):
                calls = MagicMock()
                calls.user.GetDC.return_value = 0x100000001
                calls.gdi.CreateCompatibleDC.return_value = 0x100000002
                calls.gdi.CreateCompatibleBitmap.return_value = 0x100000003
                calls.gdi.SelectObject.side_effect = [select, restore]
                calls.gdi.DeleteDC.return_value = calls.gdi.DeleteObject.return_value = 1
                calls.user.ReleaseDC.return_value = 1
                calls.draw.return_value = 1
                calls.read.return_value = 'frame'
                if error:
                    calls.draw.side_effect = ValueError('fixture')
                with patch.object(wc, '_user32', calls.user), patch.object(wc, '_gdi32', calls.gdi), \
                     patch.object(wc, '_bitmap_to_array', calls.read):
                    if error:
                        with self.assertRaisesRegex(ValueError, 'fixture'):
                            wc._capture(0x100000004, calls.draw)
                    else:
                        wc._capture(0x100000004, calls.draw)
                order = [call[0] for call in calls.mock_calls]
                self.assertEqual(order[-3:], ['gdi.DeleteDC', 'gdi.DeleteObject', 'user.ReleaseDC'])
                calls.user.ReleaseDC.assert_called_once_with(0x100000004, 0x100000001)
                if select == 900 and restore and not error:
                    self.assertEqual(order[3:7], ['gdi.SelectObject', 'draw', 'gdi.SelectObject', 'read'])
                    calls.read.assert_called_once_with(0x100000001, 0x100000003, 860, 732)
                else:
                    calls.read.assert_not_called()


if __name__ == '__main__':
    unittest.main()
