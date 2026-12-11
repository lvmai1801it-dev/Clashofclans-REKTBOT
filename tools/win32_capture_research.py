#!/usr/bin/env python3
"""Win32 screen capture research (MyBot-inspired) — benchmark only, no production changes.

Reads the emulator's render window via ctypes (no new dependency) and compares:
  adb_png          baseline: adb exec-out screencap -p
  win32_bitblt     BitBlt from the window DC (foreground only)
  win32_pw_0       PrintWindow flags=0 (entire window)
  win32_pw_client  PrintWindow flags=1 (PW_CLIENTONLY)
  win32_pw_full    PrintWindow flags=3 (PW_CLIENTONLY | PW_RENDERFULLCONTENT, DWM)
  win32_mybot      MyBot order: PrintWindow then BitBlt (same DC)

Usage:
  .venv/Scripts/python.exe tools/win32_capture_research.py                 # full run
  ... --skip-adb --skip-soak --samples 30                                  # fast pass
  ... --matrix                                                             # window state matrix,
                                                                           # user sets each state
Everything is read-only: no taps, no settings, no window-state changes by the tool itself.
Frames + JSON go to runtime/logs/benchmark_capture/, summary to reports/.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import statistics
import sys
import time
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'source'))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

CAPTURE_DIR = ROOT / 'runtime' / 'logs' / 'benchmark_capture'
REPORT_OUT = ROOT / 'reports' / 'win32_capture_results.json'
GAME_W, GAME_H = 860, 732
SRCCOPY = 0x00CC0020
PW_CLIENTONLY = 1
PW_RENDERFULLCONTENT = 2
GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x80
GR_GDIOBJECTS, GR_USEROBJECTS = 0, 1

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
kernel32 = ctypes.windll.kernel32


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [('biSize', wintypes.DWORD), ('biWidth', wintypes.LONG), ('biHeight', wintypes.LONG),
                ('biPlanes', wintypes.WORD), ('biBitCount', wintypes.WORD),
                ('biCompression', wintypes.DWORD), ('biSizeImage', wintypes.DWORD),
                ('biXPelsPerMeter', wintypes.LONG), ('biYPelsPerMeter', wintypes.LONG),
                ('biClrUsed', wintypes.DWORD), ('biClrImportant', wintypes.DWORD)]


def make_dpi_aware():
    try:
        user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # PER_MONITOR_AWARE_V2
    except Exception:
        user32.SetProcessDPIAware()


def gdi_handle_count():
    return user32.GetGuiResources(kernel32.GetCurrentProcess(), GR_GDIOBJECTS)


# ---------------------------------------------------------------- window discovery

def _window_text(hwnd):
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, buf, 256)
    return buf.value


def _class_name(hwnd):
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def _client_rect(hwnd):
    rect = wintypes.RECT()
    if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
        return None
    return rect.right, rect.bottom


def _enum_windows():
    out = []
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _l):
        out.append(hwnd)
        return True

    user32.EnumWindows(proc(cb), 0)
    return out


def _enum_children(hwnd):
    out = []
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(child, _l):
        out.append(child)
        return True

    user32.EnumChildWindows(hwnd, proc(cb), 0)
    return out


def find_render_windows(process_names):
    """[(hwnd, info)] for every top-level window of the given emulator processes, render child
    first if one is found. Render child = the largest visible child window (Qt render surface)."""
    import psutil
    wanted = {name.lower() for name in process_names}
    pids = set()
    for proc in psutil.process_iter(['name']):
        if (proc.info.get('name') or '').lower() in wanted:
            pids.add(proc.pid)
    found = []
    for hwnd in _enum_windows():
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value not in pids:
            continue
        # skip tooltip/popup layers: not the game render surface (MEmu spawns many Qt popups)
        ex_style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        if ex_style & WS_EX_TOOLWINDOW:
            continue
        clients = []
        for child in _enum_children(hwnd):
            size = _client_rect(child)
            if size and user32.IsWindowVisible(child) and size[0] > 50 and size[1] > 50:
                clients.append((size[0] * size[1], child, size))
        render_hwnd, render_size = hwnd, _client_rect(hwnd)
        if clients:
            _area, render_hwnd, render_size = max(clients)
        found.append({
            'hwnd': int(render_hwnd), 'pid': pid.value, 'title': _window_text(hwnd),
            'class': _class_name(render_hwnd), 'parent_class': _class_name(hwnd),
            'client_size': list(render_size or (0, 0)),
            'visible': bool(user32.IsWindowVisible(hwnd)), 'minimized': bool(user32.IsIconic(hwnd)),
            'foreground': bool(user32.GetForegroundWindow() == hwnd),
        })
    return found


# ---------------------------------------------------------------- capture backends

def _bitmap_to_array(dc, bitmap, w, h):
    bmi = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), w, -h, 1, 32, 0, w * 4 * h, 0, 0, 0, 0)
    buf = ctypes.create_string_buffer(w * 4 * h)
    got = gdi32.GetDIBits(dc, bitmap, 0, h, buf, ctypes.byref(bmi), 0)
    if got != h:
        return None
    return np.frombuffer(buf, np.uint8).reshape(h, w, 4)[:, :, :3].copy()   # BGR, top-down


def capture_bitblt(hwnd, w, h):
    """GetDC + BitBlt (screen mirror; correct only while the window is on screen)."""
    hdc = user32.GetDC(hwnd)
    if not hdc:
        return None
    try:
        mem = gdi32.CreateCompatibleDC(hdc)
        bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
        old = gdi32.SelectObject(mem, bmp)
        ok = bool(gdi32.BitBlt(mem, 0, 0, w, h, hdc, 0, 0, SRCCOPY))
        arr = _bitmap_to_array(mem, bmp, w, h) if ok else None
        gdi32.SelectObject(mem, old)
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mem)
        return arr
    finally:
        user32.ReleaseDC(hwnd, hdc)


def capture_printwindow(hwnd, w, h, flags):
    """PrintWindow into a memory bitmap (works for background windows)."""
    hdc = user32.GetDC(hwnd)
    if not hdc:
        return None
    try:
        mem = gdi32.CreateCompatibleDC(hdc)
        bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
        old = gdi32.SelectObject(mem, bmp)
        ok = bool(user32.PrintWindow(hwnd, mem, flags))
        arr = _bitmap_to_array(mem, bmp, w, h) if ok else None
        gdi32.SelectObject(mem, old)
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mem)
        return arr
    finally:
        user32.ReleaseDC(hwnd, hdc)


def capture_mybot(hwnd, w, h):
    """MyBot _CaptureGameScreen order: PrintWindow first, then BitBlt over the same DC."""
    hdc = user32.GetDC(hwnd)
    if not hdc:
        return None
    try:
        mem = gdi32.CreateCompatibleDC(hdc)
        bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
        old = gdi32.SelectObject(mem, bmp)
        user32.PrintWindow(hwnd, mem, 0)
        ok = bool(gdi32.BitBlt(mem, 0, 0, w, h, hdc, 0, 0, SRCCOPY))
        arr = _bitmap_to_array(mem, bmp, w, h) if ok else None
        gdi32.SelectObject(mem, old)
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mem)
        return arr
    finally:
        user32.ReleaseDC(hwnd, hdc)


BACKENDS = {
    'win32_bitblt': lambda hwnd, w, h: capture_bitblt(hwnd, w, h),
    'win32_pw_0': lambda hwnd, w, h: capture_printwindow(hwnd, w, h, 0),
    'win32_pw_client': lambda hwnd, w, h: capture_printwindow(hwnd, w, h, PW_CLIENTONLY),
    'win32_pw_full': lambda hwnd, w, h: capture_printwindow(hwnd, w, h, PW_CLIENTONLY | PW_RENDERFULLCONTENT),
    'win32_mybot': capture_mybot,
}


# ---------------------------------------------------------------- adb reference

def load_adb_config():
    cfg_path = ROOT / 'bot.config'
    try:
        data = json.loads(cfg_path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        data = {}
    return str(data.get('EMULATOR_IP') or '127.0.0.1'), str(data.get('EMULATOR_PORT') or '5556')


def adb_reference():
    from emulator import adb
    host, port = load_adb_config()
    adb.set_host(host)
    adb.set_port(port)
    adb_path = adb._require_adb_path()
    data = adb._capture(adb_path)
    if not data:
        return None, 'adb returned nothing (is the emulator running?)'
    return cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR), None


# ---------------------------------------------------------------- analysis

def frame_metrics(arr):
    if arr is None:
        return {'ok': False, 'reason': 'capture failed'}
    black = float(arr.mean()) < 3.0
    return {'ok': not black, 'shape': list(arr.shape), 'mean': round(float(arr.mean()), 2),
            'black_frame': black}


def diff_ratio(a, b):
    if a is None or b is None or a.shape != b.shape:
        return None
    return float((np.abs(a.astype(np.int16) - b.astype(np.int16)) > 12).mean())


def align_to_game(frame, reference):
    """Locate the 860x732 game view inside a bigger window frame (emulator chrome) by template
    matching the ADB reference; returns (x, y, cropped) or (None, None, frame)."""
    if frame is None or reference is None or frame.shape == reference.shape:
        return None, None, frame
    if frame.shape[0] < reference.shape[0] or frame.shape[1] < reference.shape[1]:
        return None, None, frame
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    tpl = cv2.cvtColor(reference, cv2.COLOR_BGR2GRAY)
    _mn, score, _ml, loc = cv2.minMaxLoc(cv2.matchTemplate(gray, tpl, cv2.TM_CCOEFF_NORMED))
    if score < 0.8:
        return None, None, frame
    x, y = loc
    return x, y, frame[y:y + reference.shape[0], x:x + reference.shape[1]]


def stats_of(samples_ms, failures, method):
    ordered = sorted(samples_ms)
    return {
        'method': method, 'n': len(samples_ms), 'failures': failures,
        'median_ms': round(statistics.median(ordered), 2) if ordered else None,
        'p95_ms': ordered[min(len(ordered) - 1, round(0.95 * len(ordered)) - 1)] if ordered else None,
        'min_ms': round(ordered[0], 2) if ordered else None,
        'max_ms': round(ordered[-1], 2) if ordered else None,
    }


def save_frame(arr, method, index, sub):
    folder = CAPTURE_DIR / sub
    folder.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(folder / f'{method}_{index:03d}.png'), arr)


# ---------------------------------------------------------------- run modes

def run_benchmark(win, samples, warmup, do_adb, do_soak):
    hwnd, w, h = win['hwnd'], win['client_size'][0], win['client_size'][1]
    proc = __import__('psutil').Process()
    results = []
    proc.cpu_percent(None)                      # reset baseline
    gdi_before, rss_before = gdi_handle_count(), proc.memory_info().rss

    # One reference frame per backend, saved + correctness metrics.
    adb_ref, adb_err = (adb_reference() if do_adb else (None, 'skipped'))
    if adb_ref is not None:
        save_frame(adb_ref, 'adb_reference', 0, 'adb_png')

    for name, fn in [('win32_bitblt', BACKENDS['win32_bitblt'])] + list(BACKENDS.items())[1:]:
        arr = fn(hwnd, w, h)
        entry = {'metrics': frame_metrics(arr), 'window': {'title': win['title'], 'class': win['class']}}
        if arr is not None and entry['metrics']['ok']:
            save_frame(arr, name, 0, 'win32_printwindow' if 'pw' in name else 'win32_bitblt')
            if adb_ref is not None:
                if arr.shape == adb_ref.shape:
                    entry['adb_diff_ratio'] = round(diff_ratio(arr, adb_ref) or 0, 6)
                    save_frame(np.minimum(np.abs(arr.astype(np.int16) - adb_ref.astype(np.int16)),
                                          255).astype(np.uint8), f'{name}_diff', 0, 'comparison')
                else:
                    x, y, cropped = align_to_game(arr, adb_ref)
                    if x is not None:
                        entry['game_offset'] = [x, y]
                        entry['adb_diff_ratio'] = round(diff_ratio(cropped, adb_ref) or 0, 6)
                        save_frame(cropped, f'{name}_cropped', 0, 'comparison')
                    else:
                        entry['adb_diff_ratio'] = None
                        entry['shape_mismatch'] = [arr.shape, list(adb_ref.shape)]
        samples_ms, failures = [], 0
        for i in range(warmup):
            if fn(hwnd, w, h) is None:
                failures += 1
        t0 = time.perf_counter()
        for i in range(samples):
            start = time.perf_counter()
            try:
                arr = fn(hwnd, w, h)
                if arr is None:
                    failures += 1
            except OSError:
                failures += 1
            samples_ms.append((time.perf_counter() - start) * 1000)
            if arr is not None and i in (1, samples // 2, samples - 1):
                save_frame(arr, name, i, 'win32_printwindow' if 'pw' in name else 'win32_bitblt')
        wall = time.perf_counter() - t0
        entry['bench'] = stats_of(samples_ms, failures, name)
        entry['bench']['wall_s'] = round(wall, 2)
        entry['bench']['cpu_pct_run'] = round(proc.cpu_percent(None) / max(wall, 0.001), 1)
        proc.cpu_percent(None)
        results.append(entry)
        print(f'  {name}: {entry["bench"]["median_ms"]} ms median, {failures} failures')

    if do_adb and adb_ref is not None:
        samples_ms, failures = [], 0
        for i in range(warmup):
            adb_reference()
        for i in range(samples):
            start = time.perf_counter()
            arr, err = adb_reference()
            if arr is None:
                failures += 1
            samples_ms.append((time.perf_counter() - start) * 1000)
            if arr is not None and i in (1, samples // 2, samples - 1):
                save_frame(arr, 'adb_png', i, 'adb_png')
        entry = {'metrics': frame_metrics(adb_ref), 'bench': stats_of(samples_ms, failures, 'adb_png'),
                 'note': adb_err}
        results.append(entry)
        print(f'  adb_png: {entry["bench"]["median_ms"]} ms median, {failures} failures')

    # Soak: repeated captures, watch GDI handles + RSS for leaks.
    soak = None
    if do_soak:
        fn = BACKENDS['win32_pw_full']
        gdi_s, rss_s = gdi_handle_count(), proc.memory_info().rss
        ok = 0
        for _ in range(150):
            if fn(hwnd, w, h) is not None:
                ok += 1
            time.sleep(0.02)
        soak = {'captures': 150, 'ok': ok,
                'gdi_handles': {'before': gdi_s, 'after': gdi_handle_count(), 'delta': gdi_handle_count() - gdi_s},
                'rss_mb': {'before': round(rss_s / 1e6, 1),
                           'after': round(proc.memory_info().rss / 1e6, 1),
                           'delta_mb': round((proc.memory_info().rss - rss_s) / 1e6, 1)}}
        print(f'  soak: {ok}/150 ok, GDI delta {soak["gdi_handles"]["delta"]}, '
              f'RSS delta {soak["rss_mb"]["delta_mb"]} MB')

    return {'benchmarks': results, 'soak': soak,
            'gdi_total': {'before': gdi_before, 'after': gdi_handle_count()}}


def freshness(win, n=4, gap=1.0):
    """Consecutive-frame diff while the game is idle-but-animated: identical frames hint at a
    stale/backing-store frame; also catches black frames."""
    hwnd, w, h = win['hwnd'], win['client_size'][0], win['client_size'][1]
    frames = []
    for i in range(n):
        frames.append(BACKENDS['win32_pw_full'](hwnd, w, h))
        time.sleep(gap)
    out = []
    for i in range(1, len(frames)):
        ratio = diff_ratio(frames[i - 1], frames[i])
        out.append({'frames': [i - 1, i], 'diff_ratio': round(ratio, 6) if ratio is not None else None})
    return {'pairs': out, 'note': 'diff_ratio 0.0 on every pair means a stale (never-redrawn) frame'}


def state_matrix(win):
    """Interactive: the user puts the window in each state, presses Enter, the tool measures.
    No state is changed by this tool; states the user skips are recorded NOT_RUN."""
    hwnd, w, h = win['hwnd'], win['client_size'][0], win['client_size'][1]
    states = ['1 visible normal', '2 covered by another window', '3 at the bottom of z-order',
              '4 hidden from taskbar', '5 minimized', '6 fully hidden', '7 restored',
              '8 second emulator instance']
    rows = []
    print('\nWindow-state matrix: put the emulator in the named state, then press Enter here.')
    print('(Press Enter on an empty answer to SKIP a state; Ctrl+C ends the loop.)\n')
    for state in states:
        try:
            answer = input(f'State {state}: [Enter=measure, s=skip] ').strip().lower()
        except (KeyboardInterrupt, EOFError):
            break
        if answer == 's':
            rows.append({'state': state, 'status': 'NOT_RUN', 'reason': 'skipped by user'})
            continue
        arr = BACKENDS['win32_pw_full'](hwnd, w, h)
        info = {'state': state, 'status': 'MEASURED',
                'metrics': frame_metrics(arr),
                'window': {'visible': bool(user32.IsWindowVisible(hwnd)),
                           'minimized': bool(user32.IsIconic(hwnd)),
                           'foreground': bool(user32.GetForegroundWindow() == hwnd),
                           'client_size': list(_client_rect(hwnd) or (0, 0))}}
        if arr is not None and info['metrics']['ok']:
            save_frame(arr, 'pw_full', len(rows), 'comparison')
        rows.append(info)
        print(f"  -> {'ok' if info['metrics']['ok'] else info['metrics']['reason']}")
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--samples', type=int, default=50)
    parser.add_argument('--warmup', type=int, default=5)
    parser.add_argument('--skip-adb', action='store_true')
    parser.add_argument('--skip-soak', action='store_true')
    parser.add_argument('--matrix', action='store_true', help='run the interactive window-state matrix')
    args = parser.parse_args(argv)

    make_dpi_aware()
    from emulator import startup
    candidates = [win for key in startup.EMULATOR_CONFIGS if key != 'other'
                  for win in find_render_windows(startup.EMULATOR_CONFIGS[key]['process_names'])]
    if not candidates:
        out = {'verdict': 'NOT_RUN', 'reason': 'no emulator window found', 'generated': time.strftime('%Y-%m-%d %H:%M:%S')}
        REPORT_OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
        print('NOT_RUN: no emulator window found; report -> reports/win32_capture_results.json')
        return 0
    # The game render surface has an 860x732 client; among the rest pick the largest visible one.
    def score(c):
        w, h = c['client_size']
        return (abs(w * h - GAME_W * GAME_H), -w * h)

    candidates.sort(key=score)
    win = candidates[0]
    print(f"Window: '{win['title']}' class={win['class']} size={win['client_size']} "
          f"visible={win['visible']} minimized={win['minimized']} foreground={win['foreground']}")
    if len(candidates) > 1:
        print(f'({len(candidates)} emulator windows found; benchmarking the first, see report for all)')

    report = {'generated': time.strftime('%Y-%m-%d %H:%M:%S'),
              'windows': [{k: v for k, v in c.items() if k != 'hwnd'} for c in candidates],
              'selected': {k: v for k, v in win.items() if k != 'hwnd'}}
    report['benchmark'] = run_benchmark(win, args.samples, args.warmup,
                                        not args.skip_adb, not args.skip_soak)
    report['freshness'] = freshness(win)
    report['state_matrix'] = state_matrix(win) if args.matrix else [
        {'status': 'NOT_RUN', 'reason': 'run with --matrix; the tool never changes window state itself'}]
    REPORT_OUT.parent.mkdir(parents=True, exist_ok=True)
    REPORT_OUT.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'report -> reports/win32_capture_results.json, frames -> {CAPTURE_DIR.relative_to(ROOT)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
