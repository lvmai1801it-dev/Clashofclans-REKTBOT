# emulator.win32_capture - native 860x732 frame capture from an emulator render window (Win32).
#
# Standalone diagnostic/offline capture: it returns the exact BGR frame of a verified native
# render surface, or None with a reason. It never resizes, never changes window state and never
# talks to the game. Production screenshot() in emulator.adb is unchanged; nothing calls this
# module yet - it exists so a later integration reuses one verified implementation.
#
# Verified backends (reports/WIN32_CAPTURE_RESEARCH_V1.md + W3 validation):
#   printwindow_full  PrintWindow(PW_CLIENTONLY|PW_RENDERFULLCONTENT) - correct visible/occluded,
#                     fails cleanly (None) when minimized.
#   bitblt            BitBlt from the window DC - correct visible/occluded, black when minimized.
#   mybot             PrintWindow(0) then BitBlt over the same DC (MyBot order).
# PrintWindow flags 0/1 alone return black frames on this surface and are NOT offered.
#
# Timeout honesty: every Win32 call here is synchronous. There is no internal deadline; a caller
# that needs one must run capture() on its own thread and stop waiting on it.
import ctypes
import time
from ctypes import wintypes

import numpy as np

from core import debug_log
from core.fixed_points import GAME_HEIGHT, GAME_WIDTH

BITBLT = 'bitblt'
PRINTWINDOW_FULL = 'printwindow_full'
MYBOT = 'mybot'
BACKENDS = (PRINTWINDOW_FULL, BITBLT, MYBOT)

PW_CLIENTONLY = 1
PW_RENDERFULLCONTENT = 2
SRCCOPY = 0x00CC0020
GR_GDIOBJECTS, GR_USEROBJECTS = 0, 1

_user32 = ctypes.windll.user32
_gdi32 = ctypes.windll.gdi32
_kernel32 = ctypes.windll.kernel32
_user32.GetGuiResources.argtypes = [wintypes.HANDLE, wintypes.DWORD]
_user32.GetGuiResources.restype = ctypes.c_uint
_kernel32.GetCurrentProcess.restype = wintypes.HANDLE
_user32.GetDpiForWindow.argtypes = [wintypes.HWND]
_user32.GetDpiForWindow.restype = ctypes.c_uint
_dpi_ready = False


class _BitmapInfoHeader(ctypes.Structure):
    _fields_ = [('biSize', wintypes.DWORD), ('biWidth', wintypes.LONG), ('biHeight', wintypes.LONG),
                ('biPlanes', wintypes.WORD), ('biBitCount', wintypes.WORD),
                ('biCompression', wintypes.DWORD), ('biSizeImage', wintypes.DWORD),
                ('biXPelsPerMeter', wintypes.LONG), ('biYPelsPerMeter', wintypes.LONG),
                ('biClrUsed', wintypes.DWORD), ('biClrImportant', wintypes.DWORD)]


def _ensure_dpi_aware():
    global _dpi_ready
    if _dpi_ready:
        return
    try:
        _user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # PER_MONITOR_AWARE_V2
    except Exception:
        try:
            _user32.SetProcessDPIAware()
        except Exception:
            pass
    _dpi_ready = True


def gui_resource_counts():
    """{gdi, user} object counts for this process (0 GDI is a legal equilibrium, not proof alone)."""
    handle = _kernel32.GetCurrentProcess()
    return {'gdi': _user32.GetGuiResources(handle, GR_GDIOBJECTS),
            'user': _user32.GetGuiResources(handle, GR_USEROBJECTS)}


# ---------------------------------------------------------------- window discovery

def _window_string(hwnd, getter):
    buf = ctypes.create_unicode_buffer(256)
    getter(hwnd, buf, 256)
    return buf.value


def window_text(hwnd):
    return _window_string(hwnd, _user32.GetWindowTextW)


def client_size(hwnd):
    """(w, h) of the client area in physical pixels (the process must be DPI-aware), or None."""
    rect = wintypes.RECT()
    if not _user32.GetClientRect(hwnd, ctypes.byref(rect)):
        return None
    return rect.right, rect.bottom


def client_origin_screen(hwnd):
    pt = wintypes.POINT(0, 0)
    if not _user32.ClientToScreen(hwnd, ctypes.byref(pt)):
        return None
    return [pt.x, pt.y]


def window_state(hwnd):
    """Read-only snapshot: visible / minimized / dpi / client size+origin. Never changes state."""
    _ensure_dpi_aware()
    return {'visible': bool(_user32.IsWindowVisible(hwnd)),
            'minimized': bool(_user32.IsIconic(hwnd)),
            'dpi': int(_user32.GetDpiForWindow(hwnd)) if hwnd else None,
            'client_size': list(client_size(hwnd) or (0, 0)),
            'client_origin_screen': client_origin_screen(hwnd)}


def is_native_size(hwnd):
    """True when this window's client is exactly the native 860x732 game surface."""
    return bool(hwnd) and client_size(hwnd) == (GAME_WIDTH, GAME_HEIGHT)


def _enum_children(hwnd):
    out = []
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(child, _l):
        out.append(child)
        return True

    _user32.EnumChildWindows(hwnd, proc(cb), 0)
    return out


def find_native_hwnd(top_hwnd):
    """Visible descendant of `top_hwnd` whose client is exactly 860x732, or None.

    Emulator chrome (title/tab bars, side toolbars) lives in the wrapper client; the Android
    surface is this exact-size descendant (MEmu: RenderWindowWindow). Prefer a window whose
    title mentions Render, then the shallowest, then the lowest HWND for determinism."""
    _ensure_dpi_aware()
    if not top_hwnd:
        return None
    if is_native_size(top_hwnd) and _user32.IsWindowVisible(top_hwnd):
        return top_hwnd                      # the window itself is the render surface
    hits = []

    def visit(hwnd, depth):
        if depth > 6:
            return
        for child in _enum_children(hwnd):
            if client_size(child) == (GAME_WIDTH, GAME_HEIGHT) \
                    and _user32.IsWindowVisible(child):
                hits.append((depth, child))
            visit(child, depth + 1)

    visit(top_hwnd, 0)
    if not hits:
        return None
    hits.sort(key=lambda kv: (0 if 'Render' in window_text(kv[1]) else 1, kv[0], kv[1]))
    return hits[0][1]


# ---------------------------------------------------------------- capture

def _bitmap_to_array(dc, bitmap, w, h):
    bmi = _BitmapInfoHeader(ctypes.sizeof(_BitmapInfoHeader), w, -h, 1, 32, 0, w * 4 * h, 0, 0, 0, 0)
    buf = ctypes.create_string_buffer(w * 4 * h)
    if _gdi32.GetDIBits(dc, bitmap, 0, h, buf, ctypes.byref(bmi), 0) != h:
        return None
    return np.frombuffer(buf, np.uint8).reshape(h, w, 4)[:, :, :3].copy()   # BGR, top-down


def _capture(hwnd, draw):
    """GetDC -> memory DC -> bitmap -> draw(mem, dc) -> array; every handle freed on every path."""
    hdc = _user32.GetDC(hwnd)
    if not hdc:
        return None
    mem = bmp = old = None
    try:
        mem = _gdi32.CreateCompatibleDC(hdc)
        if not mem:
            return None
        bmp = _gdi32.CreateCompatibleBitmap(hdc, GAME_WIDTH, GAME_HEIGHT)
        if not bmp:
            return None
        old = _gdi32.SelectObject(mem, bmp)
        try:
            ok = bool(draw(mem, hdc))
            return _bitmap_to_array(mem, bmp, GAME_WIDTH, GAME_HEIGHT) if ok else None
        finally:
            if old:
                _gdi32.SelectObject(mem, old)
    except Exception:
        return None
    finally:
        if bmp:
            _gdi32.DeleteObject(bmp)
        if mem:
            _gdi32.DeleteDC(mem)
        _user32.ReleaseDC(hwnd, hdc)


def _draw_for(backend, hwnd):
    if backend == BITBLT:
        return lambda mem, hdc: _gdi32.BitBlt(mem, 0, 0, GAME_WIDTH, GAME_HEIGHT, hdc, 0, 0, SRCCOPY)
    if backend == MYBOT:
        def draw(mem, hdc):
            _user32.PrintWindow(hwnd, mem, 0)
            return _gdi32.BitBlt(mem, 0, 0, GAME_WIDTH, GAME_HEIGHT, hdc, 0, 0, SRCCOPY)
        return draw
    return lambda mem, _hdc: _user32.PrintWindow(
        hwnd, mem, PW_CLIENTONLY | PW_RENDERFULLCONTENT)


def capture(hwnd, backend=PRINTWINDOW_FULL):
    """Capture one native frame from a verified render HWND. No resize, no window changes.

    Returns (frame, info): frame is a (732, 860, 3) uint8 BGR array on success, else None.
    info = {backend, duration_ms, reason, black, minimized, visible, dpi, width, height} with
    reason '' on success or one of unsupported_backend / invalid_hwnd / wrong_size /
    black_frame / api_failed. A black frame is reported, never disguised as success.
    Synchronous Win32 calls: no internal timeout (see module docstring)."""
    _ensure_dpi_aware()
    started = time.perf_counter()
    state = window_state(hwnd) if hwnd else {'minimized': False, 'visible': False, 'dpi': None}
    info = {'backend': backend, 'duration_ms': 0.0, 'reason': '', 'black': False,
            'minimized': state['minimized'], 'visible': state['visible'], 'dpi': state['dpi'],
            'width': GAME_WIDTH, 'height': GAME_HEIGHT}
    frame = None
    if backend not in BACKENDS:
        info['reason'] = 'unsupported_backend'
    elif not hwnd or not _user32.IsWindow(hwnd):
        info['reason'] = 'invalid_hwnd'
    elif not is_native_size(hwnd):
        info['reason'] = 'wrong_size'
    else:
        try:
            frame = _capture(hwnd, _draw_for(backend, hwnd))
        except Exception:
            frame = None
            info['reason'] = 'exception'
        if frame is None and not info['reason']:
            info['reason'] = 'api_failed'
        elif frame is not None and float(frame.mean()) < 3.0:
            info['reason'] = 'black_frame'
            info['black'] = True
            frame = None
    info['duration_ms'] = round((time.perf_counter() - started) * 1000, 2)
    if frame is not None:
        debug_log.debuglog('win32_capture', 'capture', 'ok', source=backend,
                           duration_ms=info['duration_ms'],
                           actual=f"visible={state['visible']} minimized={state['minimized']}")
        debug_log.debuglog_img('win32_capture', 'capture', frame, backend)
    else:
        debug_log.debuglog('win32_capture', 'capture', 'failed', source=backend,
                           duration_ms=info['duration_ms'], reason=info['reason'],
                           actual=f"visible={state['visible']} minimized={state['minimized']}")
    return frame, info


__all__ = [name for name in globals() if name.isupper() and not name.startswith('_')]
