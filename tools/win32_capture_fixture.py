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


def counter_rgb(n):
    """Distinct, never-black colour per frame counter (W5 freshness/soak encoding)."""
    return ((n * 37) % 196 + 30, (n * 91 + 40) % 196 + 30, (n * 53 + 120) % 196 + 30)


class CounterWindow(ColorWindow):
    def __init__(self, parent=None, flags=Qt.WindowType.Widget):
        super().__init__(counter_rgb(0), parent, flags)
        self.counter = 0

    def set_counter(self, n):
        self.counter = n
        self.color = QColor(*counter_rgb(n))
        self.repaint()
        QApplication.sync()
        if _dwm_flush() < 0:
            raise OSError('DwmFlush failed while advancing the fixture counter')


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
            and bool(np.all(frame == rgb[::-1])))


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
    warmup = {backend: _pixels_match(wc.capture(hwnd, backend)[0], _A)
              for backend in wc.BACKENDS}
    before = wc.gui_resource_counts()
    results = {}
    for backend in wc.BACKENDS:
        runs = [wc.capture(hwnd, backend) for _ in range(samples)]
        durations = sorted(info['duration_ms'] for _, info in runs)
        results[backend] = {'samples_ms': durations, 'median_ms': median(durations),
                            'p95_ms': durations[(95 * samples + 99) // 100 - 1],
                            'correct': sum(_pixels_match(frame, _A) for frame, _ in runs),
                            'warmup_correct': warmup[backend]}
    return results, before, wc.gui_resource_counts()


def _percentile(sorted_values, pct):
    if not sorted_values:
        return None
    rank = -(-pct * len(sorted_values) // 100)          # nearest-rank, 1-based
    return sorted_values[max(rank - 1, 0)]


def _resources(proc):
    times = proc.cpu_times()
    return {**wc.gui_resource_counts(), 'rss_mb': round(proc.memory_info().rss / 1e6, 1),
            'cpu_s': round(times.user + times.system, 3)}


def _soak(backend, captures, seconds=None):
    """W5 soak on a counter fixture: repaint per capture, verify all pixels, never keep frames.

    Resource snapshots at 0/10/20/.../100% so a slow leak shows as a trend, not just endpoints."""
    import psutil
    import time as _time
    proc = psutil.Process()
    window = CounterWindow(flags=Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
    window.setWindowTitle('CRB owned soak fixture')
    window.show()
    hwnd = _place(window)
    durations = []
    api_failures = black_frames = incorrect = 0
    milestones = []
    counter = 0
    started_at = _time.monotonic()
    deadline = started_at + seconds if seconds else None
    try:
        milestones.append({'at_captures': 0, **_resources(proc)})
        next_mark = max(1, captures // 10) if captures else 50
        while True:
            if seconds and _time.monotonic() >= deadline:
                break
            if captures and counter >= captures:
                break
            window.set_counter(counter)
            frame, info = wc.capture(hwnd, backend)
            durations.append(info['duration_ms'])
            if frame is None:
                if info['reason'] == 'black_frame':
                    black_frames += 1
                else:
                    api_failures += 1
            elif not _pixels_match(frame, counter_rgb(counter)):
                incorrect += 1
            counter += 1
            if counter % next_mark == 0 or (seconds and counter % 1000 == 0):
                milestones.append({'at_captures': counter,
                                   'elapsed_s': round(_time.monotonic() - started_at, 1),
                                   **_resources(proc)})
        milestones.append({'at_captures': counter, 'elapsed_s': round(_time.monotonic() - started_at, 1),
                           **_resources(proc)})
    finally:
        window.close()
        QApplication.sync()
    # Allow measured Qt/USER queue and RSS warm-up fluctuation, not GDI handle growth.
    checks = {
        'gdi_flat': all(m['gdi'] == milestones[0]['gdi'] for m in milestones),
        'user_span_at_most_8': max(m['user'] for m in milestones) - min(m['user'] for m in milestones) <= 8,
        'rss_growth_at_most_5_mb': max(m['rss_mb'] for m in milestones) - milestones[0]['rss_mb'] <= 5,
        'rss_post_warmup_growth_at_most_2_mb': max(m['rss_mb'] for m in milestones[1:]) - milestones[1]['rss_mb'] <= 2,
    }
    complete = counter > 0 and (not captures or counter == captures)
    ok = complete and not (api_failures or black_frames or incorrect) and all(checks.values())
    ordered = sorted(durations)
    return {'status': 'PASS' if ok else 'FAIL', 'resource_checks': checks,
            'backend': backend, 'captures': counter, 'api_failures': api_failures,
            'black_frames': black_frames, 'incorrect_pixels': incorrect,
            'median_ms': median(ordered) if ordered else None,
            'p95_ms': _percentile(ordered, 95), 'p99_ms': _percentile(ordered, 99),
            'min_ms': ordered[0] if ordered else None, 'max_ms': ordered[-1] if ordered else None,
            'duration_s': round(_time.monotonic() - started_at, 1), 'milestones': milestones}


def _freshness(windows):
    """W5: counter sequence on two fixtures + resize/destroy/minimized/hidden parent checks."""
    rows = {}

    def fresh_window():
        w = CounterWindow(flags=Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        w.setWindowTitle('CRB owned freshness fixture')
        w.show()
        windows.append(w)
        return w, _place(w, 40 + 40 * len(windows), 40 + 20 * len(windows))

    a, ah = fresh_window()
    b, bh = fresh_window()
    sequence = []
    for n in range(30):
        for slot, (w, hwnd, tag) in enumerate(((a, ah, 'A'), (b, bh, 'B'))):
            encoded = 2 * n + slot  # disjoint colour sequences expose HWND swaps
            w.set_counter(encoded)
            frame, info = wc.capture(hwnd, wc.PRINTWINDOW_FULL)
            sequence.append({'counter': n, 'window': tag, 'expected_rgb': counter_rgb(encoded),
                             'match': _pixels_match(frame, counter_rgb(encoded)),
                             'reason': info['reason']})
    matched = sum(s['match'] for s in sequence)
    rows['counter_sequence'] = {'status': 'PASS' if matched == len(sequence) else 'FAIL',
                                'checked': len(sequence), 'matched': matched,
                                'stale_or_wrong': [s for s in sequence if not s['match']][:3]}

    a.resize(400, 300)
    QApplication.sync()
    _dwm_flush()
    frame, info = wc.capture(ah, wc.PRINTWINDOW_FULL)
    rows['resized_400x300'] = {'status': 'PASS' if frame is None and info['reason'] == 'wrong_size'
                               else 'FAIL', 'reason': info['reason']}
    a.resize(860, 732)
    _place(a, 40, 40)
    a.set_counter(777)
    frame, info = wc.capture(ah, wc.PRINTWINDOW_FULL)
    rows['resize_back'] = {'status': 'PASS' if _pixels_match(frame, counter_rgb(777)) else 'FAIL'}

    parent = QWidget()
    parent.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
    parent.setWindowTitle('CRB owned parent fixture')
    child = CounterWindow(parent)
    parent.setFixedSize(900, 780)
    parent.show()
    windows.append(parent)
    phwnd = _place(parent, 120, 120, (900, 780))
    child.show()
    chwnd = _place(child, 20, 24)
    child.set_counter(42)
    frame, info = wc.capture(chwnd, wc.PRINTWINDOW_FULL)
    rows['parent_visible'] = {'status': 'PASS' if _pixels_match(frame, counter_rgb(42)) else 'FAIL',
                              'reason': info['reason']}

    parent.showMinimized()
    QApplication.sync()
    frame, info = wc.capture(chwnd, wc.PRINTWINDOW_FULL)
    state, parent_state = wc.window_state(chwnd), wc.window_state(phwnd)
    rejected = frame is None and info['reason'] in ('minimized', 'hidden_window', 'black_frame')
    rows['minimized_parent'] = {
        'status': 'PASS' if parent_state['minimized'] and state['valid'] and rejected else 'FAIL',
        'reason': info['reason'], 'state': state, 'parent_state': parent_state,
    }
    parent.showNormal()
    _place(parent, 120, 120, (900, 780))
    child.set_counter(43)
    parent.hide()
    QApplication.sync()
    frame, info = wc.capture(chwnd, wc.PRINTWINDOW_FULL)
    state, parent_state = wc.window_state(chwnd), wc.window_state(phwnd)
    rejected = frame is None and info['reason'] == 'hidden_window'
    hidden = parent_state['valid'] and not parent_state['visible'] and state['valid']
    rows['hidden_parent'] = {'status': 'PASS' if hidden and rejected else 'FAIL',
                             'reason': info['reason'], 'state': state, 'parent_state': parent_state}
    parent.show()
    _place(parent, 120, 120, (900, 780))
    child.set_counter(44)
    frame, info = wc.capture(chwnd, wc.PRINTWINDOW_FULL)
    rows['parent_restored'] = {'status': 'PASS' if _pixels_match(frame, counter_rgb(44)) else 'FAIL',
                               'reason': info['reason']}
    parent.destroy()
    QApplication.sync()
    frame, info = wc.capture(chwnd, wc.PRINTWINDOW_FULL)
    rows['parent_destroyed'] = {'status': 'PASS' if frame is None and info['reason'] == 'invalid_hwnd'
                                else 'FAIL', 'reason': info['reason']}
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--samples', type=int, choices=range(1, 51), default=20, metavar='1..50')
    parser.add_argument('--report', type=Path)
    parser.add_argument('--soak-captures', type=int, default=0,
                        help='per-backend capture count for the W5 soak (0 = skip)')
    parser.add_argument('--soak-seconds', type=int, default=0,
                        help='continuous PrintWindow-Full soak duration in seconds (0 = skip)')
    parser.add_argument('--soak-backend', choices=wc.BACKENDS, default=None,
                        help='limit --soak-captures to one backend')
    parser.add_argument('--freshness', action='store_true', help='run the W5 freshness checks')
    args = parser.parse_args()
    if min(args.soak_captures, args.soak_seconds) < 0:
        parser.error('soak counts and durations must not be negative')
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
                      fixture_dpi=dpi,
                      scaling={key: ('PASS' if visible_ok else 'FAIL') if key == scale else 'NOT_RUN'
                               for key in ('100%', '125%', '150%')},
                      resources_before=before, resources_after=after)
        report['discovery'] = _discovery(windows)
        ok = all(result['status'] == 'PASS' for row in rows for result in row['backends'].values())
        ok = ok and before == after and all(r['warmup_correct'] and r['correct'] == args.samples
                                           for r in timings.values())
        ok = ok and scale is not None and rows[3]['ws_ex_toolwindow']
        ok = ok and report['discovery']['status'] == 'PASS'
        if args.freshness:
            fresh = report['freshness'] = _freshness(windows)
            ok = ok and all(check['status'] == 'PASS' for check in fresh.values())
        if args.soak_captures:
            targets = (args.soak_backend,) if args.soak_backend else wc.BACKENDS
            report['soak_captures'] = {backend: _soak(backend, args.soak_captures)
                                       for backend in targets}
            ok = ok and all(r['status'] == 'PASS' for r in report['soak_captures'].values())
        if args.soak_seconds:
            report['soak_seconds'] = _soak(wc.PRINTWINDOW_FULL, 0, seconds=args.soak_seconds)
            ok = ok and report['soak_seconds']['status'] == 'PASS'
        report['qt_awareness_after'] = wc.thread_dpi_awareness()
        ok = ok and report['qt_awareness_after'] == awareness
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
