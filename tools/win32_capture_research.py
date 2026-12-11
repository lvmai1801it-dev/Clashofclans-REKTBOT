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

# GetGuiResources takes a HANDLE (pointer-sized). Without these declarations ctypes truncates
# the pseudo-handle and the call quietly returns 0, which looks like "no leak" but proves nothing.
user32.GetGuiResources.argtypes = [wintypes.HANDLE, wintypes.DWORD]
user32.GetGuiResources.restype = ctypes.c_uint
kernel32.GetCurrentProcess.restype = wintypes.HANDLE
user32.GetDpiForWindow.argtypes = [wintypes.HWND]
user32.GetDpiForWindow.restype = ctypes.c_uint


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
    """GDI objects of this process (0 is a legal equilibrium value, not proof of no leak)."""
    return user32.GetGuiResources(kernel32.GetCurrentProcess(), GR_GDIOBJECTS)


def gui_resource_counts():
    """{gdi, user} object counts for this process; pair with a positive-control probe (see soak)."""
    handle = kernel32.GetCurrentProcess()
    return {'gdi': user32.GetGuiResources(handle, GR_GDIOBJECTS),
            'user': user32.GetGuiResources(handle, GR_USEROBJECTS)}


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


def _client_origin_screen(hwnd):
    pt = wintypes.POINT(0, 0)
    if not user32.ClientToScreen(hwnd, ctypes.byref(pt)):
        return None
    return [pt.x, pt.y]


def find_native_game_child(top_hwnd):
    """The 860x732 Android surface inside an emulator top window, or None.

    The top window client (899x763 on MEmu) carries emulator chrome: a 31 px tab bar on top and a
    39 px toolbar on the right. The game itself is the visible descendant whose client is exactly
    GAME_W x GAME_H (MEmu: RenderWindowWindow / subWin). Prefer that surface over the wrapper:
    capturing the wrapper needs a crop whose offset is only stable while the window is unscaled.
    Returns (hwnd, info) or (None, {}) — never guesses a rect it did not see.
    """
    hits = []

    def visit(hwnd, depth):
        if depth > 6:
            return
        for child in _enum_children(hwnd):
            size = _client_rect(child)
            if size == (GAME_W, GAME_H) and user32.IsWindowVisible(child):
                hits.append((depth, child))
            visit(child, depth + 1)

    visit(top_hwnd, 0)
    if not hits:
        return None, {}
    hits.sort(key=lambda kv: (0 if 'Render' in _window_text(kv[1]) else 1, kv[0]))
    hwnd = hits[0][1]
    return hwnd, {'native_hwnd_title': _window_text(hwnd), 'native_hwnd_class': _class_name(hwnd),
                  'native_client_size': list(_client_rect(hwnd) or (0, 0)),
                  'native_client_origin_screen': _client_origin_screen(hwnd),
                  'candidates': [[h, _window_text(h)] for _d, h in hits]}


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
        native_hwnd, native_info = find_native_game_child(hwnd)
        found.append({
            'hwnd': int(render_hwnd), 'top_hwnd': int(hwnd), 'pid': pid.value,
            'title': _window_text(hwnd),
            'class': _class_name(render_hwnd), 'parent_class': _class_name(hwnd),
            'client_size': list(render_size or (0, 0)),
            'client_origin_screen': _client_origin_screen(render_hwnd),
            'dpi': int(user32.GetDpiForWindow(hwnd)),
            'visible': bool(user32.IsWindowVisible(hwnd)), 'minimized': bool(user32.IsIconic(hwnd)),
            'foreground': bool(user32.GetForegroundWindow() == hwnd),
            'native_hwnd': int(native_hwnd) if native_hwnd else None, **native_info,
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


def _capture(hwnd, w, h, draw):
    """GetDC -> memory DC -> bitmap -> draw(mem) -> array, with every handle released on every path.

    A NULL DC/bitmap, a failed draw call or an exception in the conversion must not leak GDI
    objects: each resource is deleted in its own finally, the stock object is restored before the
    bitmap is deleted, and a 0-size request is refused before touching GDI at all."""
    if not hwnd or w <= 0 or h <= 0:
        return None
    hdc = user32.GetDC(hwnd)
    if not hdc:
        return None
    mem = bmp = old = None
    try:
        mem = gdi32.CreateCompatibleDC(hdc)
        if not mem:
            return None
        bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
        if not bmp:
            return None
        old = gdi32.SelectObject(mem, bmp)
        try:
            ok = bool(draw(mem, hdc))
            return _bitmap_to_array(mem, bmp, w, h) if ok else None
        finally:
            if old:
                gdi32.SelectObject(mem, old)
    except Exception:
        return None
    finally:
        if bmp:
            gdi32.DeleteObject(bmp)
        if mem:
            gdi32.DeleteDC(mem)
        user32.ReleaseDC(hwnd, hdc)


def capture_bitblt(hwnd, w, h):
    """GetDC + BitBlt (screen mirror; correct only while the window is on screen)."""
    return _capture(hwnd, w, h, lambda mem, hdc: gdi32.BitBlt(mem, 0, 0, w, h, hdc, 0, 0, SRCCOPY))


def capture_printwindow(hwnd, w, h, flags):
    """PrintWindow into a memory bitmap (works for background windows)."""
    return _capture(hwnd, w, h, lambda mem, _hdc: user32.PrintWindow(hwnd, mem, flags))


def capture_mybot(hwnd, w, h):
    """MyBot _CaptureGameScreen order: PrintWindow first, then BitBlt over the same DC."""
    def draw(mem, hdc):
        user32.PrintWindow(hwnd, mem, 0)
        return gdi32.BitBlt(mem, 0, 0, w, h, hdc, 0, 0, SRCCOPY)
    return _capture(hwnd, w, h, draw)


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


def frame_correctness(arr, reference):
    """API success is not image correctness: a PrintWindow call can succeed and still be black.

    correct = captured, not black, same shape as the ADB reference and close to it. With no
    reference the verdict is None (unknown), never an assumed pass."""
    metrics = frame_metrics(arr)
    out = {'api_ok': arr is not None, 'black_frame': bool(metrics.get('black_frame')),
           'correct': None, 'diff_ratio': None, 'mean_abs_diff': None}
    if arr is None or reference is None or arr.shape != reference.shape:
        if arr is not None and reference is not None:
            out['shape'] = [list(arr.shape), list(reference.shape)]
        return out
    ratio = diff_ratio(arr, reference)
    out['diff_ratio'] = round(ratio, 6) if ratio is not None else None
    out['mean_abs_diff'] = round(float(np.abs(arr.astype(np.int16)
                                              - reference.astype(np.int16)).mean()), 3)
    out['correct'] = bool(not out['black_frame'] and ratio is not None and ratio < 0.02)
    return out


def stats_of(samples_ms, failures, method):
    ordered = sorted(samples_ms)
    n = len(ordered)
    # nearest-rank p95: the smallest value at or above 95% of the samples (not an index fudge).
    rank = -(-95 * n // 100)                     # ceil(0.95 * n), 1-based
    return {
        'method': method, 'n': n, 'failures': failures,
        'median_ms': round(statistics.median(ordered), 2) if ordered else None,
        'p95_ms': round(ordered[max(rank - 1, 0)], 2) if ordered else None,
        'p95_rank': rank if ordered else None,
        'min_ms': round(ordered[0], 2) if ordered else None,
        'max_ms': round(ordered[-1], 2) if ordered else None,
    }


def save_frame(arr, method, index, sub):
    folder = CAPTURE_DIR / sub
    folder.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(folder / f'{method}_{index:03d}.png'), arr)


# ---------------------------------------------------------------- run modes

def capture_target(win):
    """(hwnd, w, h, target_info): the native 860x732 surface when discovery found one, else the
    wrapper client (recorded as such — a wrapper capture is NOT a native frame)."""
    if win.get('native_hwnd') and win.get('native_client_size') == [GAME_W, GAME_H]:
        return win['native_hwnd'], GAME_W, GAME_H, {
            'kind': 'native_child', 'hwnd': win['native_hwnd'],
            'title': win.get('native_hwnd_title'), 'class': win.get('native_hwnd_class'),
            'client_size': win['native_client_size'],
            'client_origin_screen': win.get('native_client_origin_screen'),
            'parent_hwnd': win['hwnd'], 'parent_client_size': win['client_size'],
            'parent_client_origin_screen': win.get('client_origin_screen')}
    return win['hwnd'], win['client_size'][0], win['client_size'][1], {
        'kind': 'wrapper_client', 'hwnd': win['hwnd'], 'title': win.get('title'),
        'class': win.get('class'), 'client_size': win['client_size'],
        'client_origin_screen': win.get('client_origin_screen')}


def _stopped(stop_file):
    return bool(stop_file) and Path(stop_file).exists()


def _cpu_seconds(proc):
    times = proc.cpu_times()
    return times.user + times.system


def _positive_control():
    """Hold 5 DC+bitmap pairs and prove the counter moves, then release and prove it returns.
    Without this, a flat 0 could mean the measurement itself is broken."""
    handle = kernel32.GetCurrentProcess()
    user32.GetGuiResources.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    user32.GetGuiResources.restype = ctypes.c_uint
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    before = user32.GetGuiResources(handle, GR_GDIOBJECTS)
    screen = user32.GetDC(0)
    held = []
    try:
        for _ in range(5):
            mem = gdi32.CreateCompatibleDC(screen)
            bmp = gdi32.CreateCompatibleBitmap(screen, 8, 8)
            if mem and bmp:
                held.append((mem, bmp))
        held_count = user32.GetGuiResources(handle, GR_GDIOBJECTS)
    finally:
        for mem, bmp in held:
            gdi32.DeleteObject(bmp)
            gdi32.DeleteDC(mem)
        if screen:
            user32.ReleaseDC(0, screen)
    after = user32.GetGuiResources(handle, GR_GDIOBJECTS)
    return {'held': len(held), 'before': before, 'while_held': held_count,
            'delta_while_held': held_count - before,
            'after_release': after, 'delta_after_release': after - before,
            'sensitive': held_count - before >= len(held) > 0}


def run_benchmark(win, samples, warmup, do_adb, do_soak, debug_images=False, stop_file=None):
    hwnd, w, h, target = capture_target(win)
    proc = __import__('psutil').Process()
    results = []
    proc.cpu_percent(None)                      # reset baseline
    gdi_before, rss_before = gdi_handle_count(), proc.memory_info().rss
    gui_before = gui_resource_counts()
    stopped = False

    # One reference frame per backend, saved + correctness metrics.
    adb_ref, adb_err = (adb_reference() if do_adb else (None, 'skipped'))
    if adb_ref is not None:
        save_frame(adb_ref, 'adb_reference', 0, 'adb_png')
    if adb_ref is not None and (adb_ref.shape[1], adb_ref.shape[0]) != (w, h):
        print(f'  WARNING: capture target is {w}x{h} but the ADB reference is '
              f'{adb_ref.shape[1]}x{adb_ref.shape[0]}; correctness is judged on shape only')

    for name, fn in [('win32_bitblt', BACKENDS['win32_bitblt'])] + list(BACKENDS.items())[1:]:
        if _stopped(stop_file):
            stopped = True
            break
        # Bracket correctness: ADB frame immediately before and after this backend's first frame.
        # In an animated battle a session-old reference drifts for motion reasons alone, so the
        # honest comparison is Win32 vs the NEAREST bracketing ADB frame, calibrated by the
        # ADB-vs-ADB diff over the same interval.
        bracket = None
        adb_before = adb_reference()[0] if do_adb else None
        arr = fn(hwnd, w, h)
        if adb_before is not None and arr is not None and arr.shape == adb_before.shape:
            adb_after, _err = adb_reference()
            if adb_after is not None and adb_after.shape == arr.shape:
                before_r = diff_ratio(arr, adb_before)
                after_r = diff_ratio(arr, adb_after)
                adb_r = diff_ratio(adb_before, adb_after)
                nearest = min(before_r, after_r)
                bracket = {'adb_before_after_diff': round(adb_r, 6),
                           'win32_vs_before': round(before_r, 6),
                           'win32_vs_after': round(after_r, 6),
                           'win32_vs_nearest': round(nearest, 6),
                           'consistent_with_adb_motion': bool(nearest <= max(0.02, adb_r)),
                           'note': 'correct when win32-vs-nearest <= max(0.02, adb-vs-adb)'}
                adb_ref = adb_after          # keep the reference fresh for the next backend
        entry = {'metrics': frame_metrics(arr), 'window': {'title': win['title'], 'class': win['class']},
                 'target': target, 'debug_images': bool(debug_images), 'bracket': bracket,
                 'correctness_first_frame': frame_correctness(arr, adb_ref)}
        if arr is not None and entry['metrics']['ok']:
            save_frame(arr, name, 0, 'win32_printwindow' if 'pw' in name else 'win32_bitblt')
            if adb_ref is not None and arr.shape == adb_ref.shape:
                entry['adb_diff_ratio'] = round(diff_ratio(arr, adb_ref) or 0, 6)
                save_frame(np.minimum(np.abs(arr.astype(np.int16) - adb_ref.astype(np.int16)),
                                      255).astype(np.uint8), f'{name}_diff', 0, 'comparison')
            elif adb_ref is not None:
                x, y, cropped = align_to_game(arr, adb_ref)
                if x is not None:
                    entry['game_offset'] = [x, y]
                    entry['adb_diff_ratio'] = round(diff_ratio(cropped, adb_ref) or 0, 6)
                    save_frame(cropped, f'{name}_cropped', 0, 'comparison')
                else:
                    entry['adb_diff_ratio'] = None
                    entry['shape_mismatch'] = [list(arr.shape), list(adb_ref.shape)]
        samples_ms, failures = [], 0
        black_frames = correct_frames = incorrect_frames = judged = 0
        diff_values, debug_write_ms = [], []
        for i in range(warmup):
            if fn(hwnd, w, h) is None:
                failures += 1
        t0 = time.perf_counter()
        cpu0, rss0 = _cpu_seconds(proc), proc.memory_info().rss
        capture_cpu_s = 0.0
        for i in range(samples):
            if _stopped(stop_file):
                stopped = True
                break
            c0 = _cpu_seconds(proc)
            start = time.perf_counter()
            try:
                arr = fn(hwnd, w, h)
                if arr is None:
                    failures += 1
            except OSError:
                arr = None
                failures += 1
            samples_ms.append((time.perf_counter() - start) * 1000)
            capture_cpu_s += _cpu_seconds(proc) - c0
            # Correctness is evaluated OUTSIDE the timed region so the bench stays honest.
            if arr is not None:
                judged += 1
                black_frames += int(frame_metrics(arr).get('black_frame', False))
                verdict = frame_correctness(arr, adb_ref)
                if verdict['diff_ratio'] is not None:
                    diff_values.append(verdict['diff_ratio'])
                if verdict['correct'] is True:
                    correct_frames += 1
                elif verdict['correct'] is False:
                    incorrect_frames += 1
            if debug_images and arr is not None:
                d0 = time.perf_counter()
                save_frame(arr, name, i, 'debug_on')
                debug_write_ms.append((time.perf_counter() - d0) * 1000)
            elif arr is not None and i in (1, samples // 2, samples - 1):
                save_frame(arr, name, i, 'win32_printwindow' if 'pw' in name else 'win32_bitblt')
        wall = time.perf_counter() - t0
        entry['bench'] = stats_of(samples_ms, failures, name)
        entry['bench']['wall_s'] = round(wall, 2)
        cpu_s = capture_cpu_s
        entry['bench']['cpu_s'] = round(cpu_s, 3)
        entry['bench']['cpu_pct_of_wall'] = round(100.0 * cpu_s / max(wall, 0.001), 1)
        entry['bench']['cpu_includes_correctness_judging'] = False
        entry['bench']['rss_before_mb'] = round(rss0 / 1e6, 1)
        entry['bench']['rss_after_mb'] = round(proc.memory_info().rss / 1e6, 1)
        entry['bench']['rss_delta_mb'] = round((proc.memory_info().rss - rss0) / 1e6, 1)
        entry['bench'].update({
            'api_failures': failures, 'judged_frames': judged,
            'black_frames': black_frames, 'correct_frames': correct_frames,
            'incorrect_frames': incorrect_frames,
            'correct_rate': round(correct_frames / judged, 4) if judged and adb_ref is not None else None,
            'diff_ratio_median': round(statistics.median(diff_values), 6) if diff_values else None,
            'diff_ratio_max': round(max(diff_values), 6) if diff_values else None,
            'debug_write_ms_median': (round(statistics.median(debug_write_ms), 2)
                                      if debug_write_ms else None),
        })
        results.append(entry)
        print(f'  {name}: {entry["bench"]["median_ms"]} ms median, {failures} api failures, '
              f'{black_frames} black, {correct_frames}/{judged} correct')

    if do_adb and adb_ref is not None and not _stopped(stop_file):
        samples_ms, failures = [], 0
        for i in range(warmup):
            adb_reference()
        t0 = time.perf_counter()
        cpu0, rss0 = _cpu_seconds(proc), proc.memory_info().rss
        capture_cpu_s = 0.0
        for i in range(samples):
            if _stopped(stop_file):
                stopped = True
                break
            c0 = _cpu_seconds(proc)
            start = time.perf_counter()
            arr, err = adb_reference()
            if arr is None:
                failures += 1
            samples_ms.append((time.perf_counter() - start) * 1000)
            capture_cpu_s += _cpu_seconds(proc) - c0
            if arr is not None and i in (1, samples // 2, samples - 1):
                save_frame(arr, 'adb_png', i, 'adb_png')
        wall = time.perf_counter() - t0
        cpu_s = capture_cpu_s
        entry = {'metrics': frame_metrics(adb_ref), 'bench': stats_of(samples_ms, failures, 'adb_png'),
                 'note': adb_err}
        entry['bench'].update({'wall_s': round(wall, 2), 'cpu_s': round(cpu_s, 3),
                               'cpu_pct_of_wall': round(100.0 * cpu_s / max(wall, 0.001), 1),
                               'rss_before_mb': round(rss0 / 1e6, 1),
                               'rss_after_mb': round(proc.memory_info().rss / 1e6, 1),
                               'rss_delta_mb': round((proc.memory_info().rss - rss0) / 1e6, 1),
                               'api_failures': failures,
                               'correct_rate': (round((len(samples_ms) - failures) / len(samples_ms), 4)
                                                if samples_ms else None)})
        results.append(entry)
        print(f'  adb_png: {entry["bench"]["median_ms"]} ms median, {failures} failures')

    # Soak: repeated captures; the positive control proves the counter can see a leak at all.
    soak = None
    if do_soak and not _stopped(stop_file):
        fn = BACKENDS['win32_pw_full']
        gui_s, rss_s = gui_resource_counts(), proc.memory_info().rss
        control = _positive_control()
        # Fresh reference for the soak window: the session-start ADB frame is minutes old by now
        # and a changed launcher clock alone would mark every capture "incorrect".
        soak_ref, _soak_err = adb_reference() if do_adb else (adb_ref, None)
        ok = correct = black = 0
        for _ in range(150):
            if _stopped(stop_file):
                stopped = True
                break
            arr = fn(hwnd, w, h)
            if arr is not None:
                ok += 1
                if frame_metrics(arr).get('black_frame'):
                    black += 1
                if frame_correctness(arr, soak_ref)['correct']:
                    correct += 1
            time.sleep(0.02)
        gui_a = gui_resource_counts()
        soak = {'captures': 150, 'ok': ok, 'correct': correct, 'black': black,
                'reference': 'fresh ADB frame at soak start' if do_adb else 'session ADB frame',
                'positive_control': control,
                'gui_before': gui_s, 'gui_after': gui_a,
                'gdi_delta': gui_a['gdi'] - gui_s['gdi'],
                'user_objects_delta': gui_a['user'] - gui_s['user'],
                'rss_mb': {'before': round(rss_s / 1e6, 1),
                           'after': round(proc.memory_info().rss / 1e6, 1),
                           'delta_mb': round((proc.memory_info().rss - rss_s) / 1e6, 1)}}
        print(f'  soak: {ok}/150 ok ({correct} correct), GDI delta {soak["gdi_delta"]}, '
              f'USER delta {soak["user_objects_delta"]}, RSS delta {soak["rss_mb"]["delta_mb"]} MB, '
              f'control sensitive={control["sensitive"]}')

    gui_after = gui_resource_counts()
    return {'benchmarks': results, 'soak': soak, 'stopped_early': stopped,
            'debug_images': bool(debug_images),
            'target': target,
            'gui_total': {'before': gui_before, 'after': gui_after,
                          'gdi_delta': gui_after['gdi'] - gui_before['gdi'],
                          'user_delta': gui_after['user'] - gui_before['user']},
            'gdi_total': {'before': gdi_before, 'after': gui_after['gdi']},
            'rss_mb': {'before': round(rss_before / 1e6, 1),
                       'after': round(proc.memory_info().rss / 1e6, 1)}}


def freshness(win, n=4, gap=1.0):
    """Consecutive-frame diff while the game is idle-but-animated: identical frames hint at a
    stale/backing-store frame; also catches black frames."""
    hwnd, w, h, _target = capture_target(win)
    frames = []
    for i in range(n):
        frames.append(BACKENDS['win32_pw_full'](hwnd, w, h))
        time.sleep(gap)
    out = []
    for i in range(1, len(frames)):
        ratio = diff_ratio(frames[i - 1], frames[i])
        out.append({'frames': [i - 1, i], 'diff_ratio': round(ratio, 6) if ratio is not None else None})
    return {'pairs': out, 'target': capture_target(win)[3],
            'note': 'diff_ratio 0.0 on every pair means a stale (never-redrawn) frame'}


def _window_state(hwnd, top_hwnd):
    return {'visible': bool(user32.IsWindowVisible(hwnd)),
            'minimized': bool(user32.IsIconic(top_hwnd or hwnd)),
            'foreground': bool(user32.GetForegroundWindow() == (top_hwnd or hwnd)),
            'client_size': list(_client_rect(hwnd) or (0, 0)),
            'dpi': int(user32.GetDpiForWindow(hwnd))}


def measure_state(win, label, index):
    """One matrix row: BitBlt + PrintWindow Full (+0-flag probe) vs a fresh ADB reference.

    A non-black frame is NOT a pass: the row is correct only when the capture matches the ADB
    framebuffer (same window, right region, fresh pixels)."""
    hwnd, w, h, _target = capture_target(win)
    top_hwnd = win.get('top_hwnd', win['hwnd'])
    targets = [('win32_bitblt', BACKENDS['win32_bitblt']),
               ('win32_pw_full', BACKENDS['win32_pw_full']),
               ('win32_pw_0', BACKENDS['win32_pw_0'])]
    ref, _err = adb_reference()
    row = {'state': label, 'status': 'MEASURED', 'target': capture_target(win)[3],
           'window': _window_state(hwnd, top_hwnd),
           'adb_reference': None if ref is None else [int(ref.shape[1]), int(ref.shape[0])],
           'backends': {}}
    for name, fn in targets:
        started = time.perf_counter()
        arr = fn(hwnd, w, h)
        elapsed = (time.perf_counter() - started) * 1000
        verdict = frame_correctness(arr, ref)
        row['backends'][name] = {'api_ok': arr is not None, 'correct': verdict['correct'],
                                 'black_frame': verdict['black_frame'],
                                 'diff_ratio': verdict['diff_ratio'],
                                 'mean_abs_diff': verdict['mean_abs_diff'],
                                 'elapsed_ms': round(elapsed, 2)}
        if name == 'win32_pw_full' and arr is not None and verdict['correct']:
            save_frame(arr, 'pw_full', index, 'comparison')
    return row


def state_matrix(win, states=None):
    """Interactive: the user puts the window in each state, presses Enter, the tool measures.
    No state is changed by this tool; states the user skips are recorded NOT_RUN."""
    states = states or ['1 visible normal', '2 covered by another window', '3 at the bottom of z-order',
                        '4 hidden from taskbar', '5 minimized', '6 fully hidden', '7 restored',
                        '8 second emulator instance']
    rows = []
    print('\nWindow-state matrix: put the emulator in the named state, then press Enter here.')
    print('(Enter s to SKIP a state; Ctrl+C ends the loop.)\n')
    for state in states:
        try:
            answer = input(f'State {state}: [Enter=measure, s=skip] ').strip().lower()
        except (KeyboardInterrupt, EOFError):
            break
        if answer == 's':
            rows.append({'state': state, 'status': 'NOT_RUN', 'reason': 'skipped by user'})
            continue
        info = measure_state(win, state, len(rows))
        rows.append(info)
        summary = ', '.join(f"{n}={'PASS' if b['correct'] else ('FAIL' if b['correct'] is False else '?')}"
                            for n, b in info['backends'].items())
        print(f'  -> {summary}')
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--samples', type=int, default=50)
    parser.add_argument('--warmup', type=int, default=5)
    parser.add_argument('--skip-adb', action='store_true')
    parser.add_argument('--skip-soak', action='store_true')
    parser.add_argument('--matrix', action='store_true', help='run the interactive window-state matrix')
    parser.add_argument('--debug-images', action='store_true',
                        help='also save every captured frame (debug-on pass, timed separately)')
    parser.add_argument('--stop-file', default=None,
                        help='stop the benchmark early when this file appears (Stop behavior check)')
    parser.add_argument('--out', default=None, help='write the JSON here instead of the default report')
    args = parser.parse_args(argv)

    make_dpi_aware()
    from emulator import startup
    candidates = [win for key in startup.EMULATOR_CONFIGS if key != 'other'
                  for win in find_render_windows(startup.EMULATOR_CONFIGS[key]['process_names'])]
    if not candidates:
        out = {'verdict': 'NOT_RUN', 'reason': 'no emulator window found', 'generated': time.strftime('%Y-%m-%d %H:%M:%S')}
        (Path(args.out) if args.out else REPORT_OUT).write_text(
            json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
        print('NOT_RUN: no emulator window found; report -> reports/win32_capture_results.json')
        return 0
    # Prefer a window that owns an exact 860x732 render surface; otherwise the largest visible one.
    def score(c):
        w, h = c['client_size']
        has_native = 0 if c.get('native_hwnd') else 1
        return (has_native, abs(w * h - GAME_W * GAME_H), -w * h)

    candidates.sort(key=score)
    win = candidates[0]
    _hw, tw, th, target = capture_target(win)
    print(f"Window: '{win['title']}' class={win['class']} size={win['client_size']} "
          f"visible={win['visible']} minimized={win['minimized']} foreground={win['foreground']} "
          f"dpi={win.get('dpi')}")
    print(f"Capture target: {target['kind']} {tw}x{th} title={target.get('title')!r} "
          f"class={target.get('class')!r}")
    if len(candidates) > 1:
        print(f'({len(candidates)} emulator windows found; benchmarking the first, see report for all)')

    report = {'generated': time.strftime('%Y-%m-%d %H:%M:%S'),
              'debug_images': bool(args.debug_images),
              'windows': [{k: v for k, v in c.items() if k not in ('hwnd', 'native_hwnd', 'top_hwnd')}
                          for c in candidates],
              'selected': {k: v for k, v in win.items() if k not in ('hwnd', 'native_hwnd', 'top_hwnd')}}
    report['benchmark'] = run_benchmark(win, args.samples, args.warmup,
                                        not args.skip_adb, not args.skip_soak,
                                        debug_images=args.debug_images, stop_file=args.stop_file)
    report['freshness'] = freshness(win)
    report['state_matrix'] = state_matrix(win) if args.matrix else [
        {'status': 'NOT_RUN', 'reason': 'run with --matrix; the tool never changes window state itself'}]
    out_path = (Path(args.out) if args.out else REPORT_OUT).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
    try:
        shown = out_path.relative_to(ROOT)
    except ValueError:
        shown = out_path
    print(f'report -> {shown}, frames -> {CAPTURE_DIR.relative_to(ROOT)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
