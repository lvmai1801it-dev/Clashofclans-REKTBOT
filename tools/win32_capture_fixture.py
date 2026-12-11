"""Exercise standalone Win32 capture on owned Qt windows. No emulator discovery or ADB."""

import argparse
import ctypes
from ctypes import wintypes
import json
from pathlib import Path
from statistics import median
import sys

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QApplication, QWidget

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'source'))
from emulator import win32_capture as wc  # noqa: E402

_SIZE = (860, 732)
_A = (200, 40, 90)
_B = (30, 180, 70)
_COVER = (19, 71, 212)
_user32 = ctypes.WinDLL('user32', use_last_error=True)
_user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, wintypes.UINT]
_user32.SetWindowPos.restype = wintypes.BOOL
_user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
_user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
_user32.SetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPCWSTR]
_user32.SetWindowTextW.restype = wintypes.BOOL
_dwm_flush = ctypes.WinDLL('dwmapi').DwmFlush
_dwm_flush.argtypes, _dwm_flush.restype = [], ctypes.c_long


class ColorWindow(QWidget):
    def __init__(self, rgb, parent=None, flags=Qt.WindowType.Widget):
        super().__init__(parent, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)
        self.color = QColor(*rgb)

    def paintEvent(self, _event):
        with QPainter(self) as painter:
            painter.fillRect(self.rect(), self.color)


def _place(widget, x=30, y=30, size=_SIZE, z=None):
    hwnd = int(widget.winId())
    flags = 0x0010 | (0x0004 if z is None else 0)  # SWP_NOACTIVATE, optional SWP_NOZORDER
    if not _user32.SetWindowPos(hwnd, z, x, y, *size, flags):
        raise ctypes.WinError(ctypes.get_last_error())
    widget.repaint()
    QApplication.sync()
    result = _dwm_flush()  # let the new paint reach the compositor before testing pixels
    if result < 0:
        raise OSError(f'DwmFlush failed: HRESULT=0x{result & 0xffffffff:08x}')
    return hwnd


def _top(rgb, *, tool=False):
    flags = Qt.WindowType.FramelessWindowHint | (Qt.WindowType.Tool if tool else Qt.WindowType.Window)
    widget = ColorWindow(rgb, flags=flags)
    widget.setWindowTitle('CRB owned fixture')
    widget.show()
    return widget


def _pixels_match(frame, rgb):
    return (frame is not None and frame.shape == (732, 860, 3) and frame.dtype == np.uint8
            and bool(np.all(frame[16:-16:32, 16:-16:32] == rgb[::-1])))


def _matrix_row(name, hwnd, rgb, expected=''):
    state = wc.window_state(hwnd)
    backends = {}
    for backend in wc.BACKENDS:
        frame, info = wc.capture(hwnd, backend)
        ok = (frame is None and info['reason'] == expected) if expected else _pixels_match(frame, rgb)
        backends[backend] = {'status': 'PASS' if ok else 'FAIL', 'reason': info['reason'],
                             'duration_ms': info['duration_ms']}
    return {'name': name, 'state': state, 'backends': backends}


def _matrix(windows):
    main = _top(_A)
    windows.append(main)
    hwnd = _place(main)
    rows = [_matrix_row('visible', hwnd, _A)]

    cover = _top(_COVER)
    windows.append(cover)
    _place(cover, z=-1)  # HWND_TOPMOST, only our occluder
    rows.append(_matrix_row('occluded', hwnd, _A))
    _place(main, z=1)  # HWND_BOTTOM, fixture only
    rows.append(_matrix_row('bottom', hwnd, _A))
    cover.hide()
    QApplication.sync()

    tool = _top(_B, tool=True)
    windows.append(tool)
    other = _place(tool, 74, 96)
    row = _matrix_row('tool_window_hidden_from_taskbar', other, _B)
    row['ws_ex_toolwindow'] = bool(_user32.GetWindowLongPtrW(other, -20) & 0x80)
    rows.append(row)
    rows.extend((_matrix_row('multiple_first', hwnd, _A), _matrix_row('multiple_second', other, _B)))
    tool.hide()

    main.hide()
    QApplication.sync()
    rows.append(_matrix_row('fully_hidden', hwnd, _A, 'hidden_window'))
    main.showMinimized()
    QApplication.sync()
    rows.append(_matrix_row('minimized', hwnd, _A, 'minimized'))
    main.showNormal()
    _place(main)
    rows.append(_matrix_row('restored', hwnd, _A))

    black = _top((0, 0, 0))
    windows.append(black)
    rows.append(_matrix_row('black', _place(black, 54, 70), (0, 0, 0), 'black_frame'))
    black.hide()
    wrong = _top(_A)
    windows.append(wrong)
    wrong_hwnd = _place(wrong, 80, 115, (400, 300))
    rows.append(_matrix_row('wrong_size', wrong_hwnd, _A, 'wrong_size'))
    wrong.destroy()
    QApplication.sync()
    rows.append(_matrix_row('destroyed', wrong_hwnd, _A, 'invalid_hwnd'))
    return rows, hwnd


def _discovery(windows):
    root = _top(_A)
    windows.append(root)
    root_hwnd = _place(root)
    sibling = ColorWindow(_A, root)
    wrapper = ColorWindow(_A, root)
    inner = ColorWindow(_A, wrapper)
    render = ColorWindow(_B, inner)
    for widget in (sibling, wrapper, inner, render):
        widget.show()
        _place(widget, 0, 0)
    target = int(render.winId())
    if not _user32.SetWindowTextW(target, 'RenderWindowWindow'):
        raise ctypes.WinError(ctypes.get_last_error())
    found = wc.find_native_hwnd(root_hwnd)
    return {'status': 'PASS' if found == target else 'FAIL',
            'root': root_hwnd, 'expected': target, 'actual': found}


def _benchmark(hwnd, samples):
    # Warm up each backend before counting resources and recording timings.
    for backend in wc.BACKENDS:
        wc.capture(hwnd, backend)
    before = wc.gui_resource_counts()
    results = {}
    for backend in wc.BACKENDS:
        runs = [wc.capture(hwnd, backend) for _ in range(samples)]
        durations = sorted(info['duration_ms'] for _, info in runs)
        results[backend] = {'samples_ms': durations, 'median_ms': median(durations),
                            'p95_ms': durations[(95 * samples + 99) // 100 - 1],
                            'correct': sum(_pixels_match(frame, _A) for frame, _ in runs)}
    return results, before, wc.gui_resource_counts()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--samples', type=int, choices=range(1, 51), default=20, metavar='1..50')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    app = QApplication([])
    if app.platformName() != 'windows':
        raise SystemExit('Use the Windows Qt platform on an interactive desktop.')
    windows = []
    awareness = wc.thread_dpi_awareness()
    try:
        rows, hwnd = _matrix(windows)
        timings, before, after = _benchmark(hwnd, args.samples)
        state = wc.window_state(hwnd)
        dpi = state['dpi']
        scale = {96: '100%', 120: '125%', 144: '150%'}.get(dpi)
        visible_ok = all(x['status'] == 'PASS' for x in rows[0]['backends'].values())
        report = dict(matrix=rows, timings=timings, qt_awareness_before=awareness,
                      qt_awareness_after=wc.thread_dpi_awareness(), fixture_dpi=dpi,
                      scaling={key: ('PASS' if visible_ok else 'FAIL') if key == scale else 'NOT_RUN'
                               for key in ('100%', '125%', '150%')},
                      resources_before=before, resources_after=after)
        report['discovery'] = _discovery(windows)
        ok = all(result['status'] == 'PASS' for row in rows for result in row['backends'].values())
        ok = ok and before == after and all(r['correct'] == args.samples for r in timings.values())
        ok = ok and report['qt_awareness_after'] == awareness and rows[3]['ws_ex_toolwindow']
        ok = ok and report['discovery']['status'] == 'PASS'
        report['status'] = 'PASS' if ok else 'FAIL'
        text = json.dumps(report, indent=2)
        if args.report:
            args.report.write_text(text + '\n', encoding='utf-8')
        print(text)
        return 0 if ok else 1
    finally:
        for window in reversed(windows):
            window.close()


if __name__ == '__main__':
    sys.exit(main())
