"""Synchronous Win32 capture for diagnostics. Never changes window state or resizes a frame."""

from contextlib import contextmanager
import ctypes
from ctypes import wintypes
import time

import numpy as np

from core import debug_log
from core.fixed_points import GAME_HEIGHT, GAME_WIDTH

BITBLT = 'bitblt'
PRINTWINDOW_FULL = 'printwindow_full'
MYBOT = 'mybot'  # PrintWindow(0) followed by BitBlt; only the final BitBlt defines success.
BACKENDS = (PRINTWINDOW_FULL, BITBLT, MYBOT)

PW_CLIENTONLY = 1
PW_RENDERFULLCONTENT = 2
SRCCOPY = 0x00CC0020
GR_GDIOBJECTS, GR_USEROBJECTS = 0, 1
_NATIVE_SIZE = (GAME_WIDTH, GAME_HEIGHT)
_PER_MONITOR_AWARE = 2
_PER_MONITOR_V2 = ctypes.c_void_p(-4)
_HGDI_ERROR = ctypes.c_void_p(-1).value
_HWND, _HDC, _HBITMAP, _HANDLE = (
    wintypes.HWND, wintypes.HDC, wintypes.HBITMAP, wintypes.HANDLE)
_HGDIOBJ = wintypes.HGDIOBJ
_BOOL, _INT, _UINT, _DWORD = wintypes.BOOL, ctypes.c_int, wintypes.UINT, wintypes.DWORD
_ENUMPROC = ctypes.WINFUNCTYPE(_BOOL, _HWND, wintypes.LPARAM)
_LPRECT, _LPPOINT = ctypes.POINTER(wintypes.RECT), ctypes.POINTER(wintypes.POINT)

_user32 = ctypes.WinDLL('user32', use_last_error=True)
_gdi32 = ctypes.WinDLL('gdi32', use_last_error=True)
_kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)


class _BitmapInfoHeader(ctypes.Structure):
    _fields_ = [('biSize', wintypes.DWORD), ('biWidth', wintypes.LONG), ('biHeight', wintypes.LONG),
                ('biPlanes', wintypes.WORD), ('biBitCount', wintypes.WORD),
                ('biCompression', wintypes.DWORD), ('biSizeImage', wintypes.DWORD),
                ('biXPelsPerMeter', wintypes.LONG), ('biYPelsPerMeter', wintypes.LONG),
                ('biClrUsed', wintypes.DWORD), ('biClrImportant', wintypes.DWORD)]


class _BitmapInfo(ctypes.Structure):
    _fields_ = [('header', _BitmapInfoHeader), ('colors', wintypes.DWORD * 1)]


for _dll, _signatures in (
    (_user32, {
        'GetGuiResources': (_DWORD, _HANDLE, _DWORD),
        'GetDpiForWindow': (_UINT, _HWND),
        'GetThreadDpiAwarenessContext': (_HANDLE,),
        'GetAwarenessFromDpiAwarenessContext': (_INT, _HANDLE),
        'SetThreadDpiAwarenessContext': (_HANDLE, _HANDLE),
        'GetWindowTextW': (_INT, _HWND, wintypes.LPWSTR, _INT),
        'GetClassNameW': (_INT, _HWND, wintypes.LPWSTR, _INT),
        'GetClientRect': (_BOOL, _HWND, _LPRECT),
        'ClientToScreen': (_BOOL, _HWND, _LPPOINT),
        'IsWindow': (_BOOL, _HWND),
        'IsWindowVisible': (_BOOL, _HWND),
        'IsIconic': (_BOOL, _HWND),
        'EnumChildWindows': (_BOOL, _HWND, _ENUMPROC, wintypes.LPARAM),
        'GetAncestor': (_HWND, _HWND, _UINT),
        'GetDC': (_HDC, _HWND),
        'ReleaseDC': (_INT, _HWND, _HDC),
        'PrintWindow': (_BOOL, _HWND, _HDC, _UINT),
    }),
    (_gdi32, {
        'CreateCompatibleDC': (_HDC, _HDC),
        'CreateCompatibleBitmap': (_HBITMAP, _HDC, _INT, _INT),
        'SelectObject': (_HGDIOBJ, _HDC, _HGDIOBJ),
        'GetDIBits': (_INT, _HDC, _HBITMAP, _UINT, _UINT, ctypes.c_void_p, ctypes.POINTER(_BitmapInfo), _UINT),
        'BitBlt': (_BOOL, _HDC, _INT, _INT, _INT, _INT, _HDC, _INT, _INT, _DWORD),
        'DeleteDC': (_BOOL, _HDC),
        'DeleteObject': (_BOOL, _HGDIOBJ),
    }),
    (_kernel32, {'GetCurrentProcess': (_HANDLE,)}),
):
    for _name, (_result, *_args) in _signatures.items():
        _function = getattr(_dll, _name)
        _function.argtypes, _function.restype = _args, _result


def thread_dpi_awareness():
    """Effective Win32 awareness for this thread; 2 means per-monitor aware."""
    context = _user32.GetThreadDpiAwarenessContext()
    return _user32.GetAwarenessFromDpiAwarenessContext(context) if context else -1


@contextmanager
def _native_dpi():
    """Verify physical pixels without changing the process DPI policy configured by Qt."""
    before = thread_dpi_awareness()
    previous = None if before == _PER_MONITOR_AWARE else _user32.SetThreadDpiAwarenessContext(_PER_MONITOR_V2)
    try:
        effective = thread_dpi_awareness() if previous else before
        yield effective
    finally:
        if previous and not _user32.SetThreadDpiAwarenessContext(previous):
            raise ctypes.WinError(ctypes.get_last_error())


def _resource_count(handle, kind):
    ctypes.set_last_error(0)
    count = _user32.GetGuiResources(handle, kind)
    error = ctypes.get_last_error()
    if not count and error:
        raise ctypes.WinError(error)
    return count


def gui_resource_counts():
    """Return this process's GDI and USER counts; zero without a Win32 error is valid."""
    handle = _kernel32.GetCurrentProcess()
    return {'gdi': _resource_count(handle, GR_GDIOBJECTS),
            'user': _resource_count(handle, GR_USEROBJECTS)}


def _window_string(hwnd, getter):
    buf = ctypes.create_unicode_buffer(256)
    return buf.value if getter(hwnd, buf, len(buf)) else ''


def window_text(hwnd):
    return _window_string(hwnd, _user32.GetWindowTextW)


def _client_size(hwnd):
    rect = wintypes.RECT()
    if _user32.GetClientRect(hwnd, ctypes.byref(rect)):
        return rect.right - rect.left, rect.bottom - rect.top
    return None


def _physical_client_value(hwnd, read):
    if not hwnd:
        return None
    with _native_dpi() as aware:
        return read(hwnd) if aware == _PER_MONITOR_AWARE else None


def client_size(hwnd):
    """Physical client pixels, or None if the rect or DPI context cannot be verified."""
    return _physical_client_value(hwnd, _client_size)


def _client_origin(hwnd):
    pt = wintypes.POINT()
    return [pt.x, pt.y] if _user32.ClientToScreen(hwnd, ctypes.byref(pt)) else None


def client_origin_screen(hwnd):
    return _physical_client_value(hwnd, _client_origin)


def _window_state(hwnd, aware, valid):
    physical = valid and aware == _PER_MONITOR_AWARE
    return {'valid': valid, 'visible': valid and bool(_user32.IsWindowVisible(hwnd)),
            'minimized': valid and bool(_user32.IsIconic(hwnd)),
            'dpi': (_user32.GetDpiForWindow(hwnd) or None) if valid else None,
            'thread_dpi_awareness': aware,
            'client_size': list((_client_size(hwnd) if physical else None) or (0, 0)),
            'client_origin_screen': _client_origin(hwnd) if physical else None}


def window_state(hwnd):
    """Read-only HWND state; unverified client coordinates are not reported."""
    with _native_dpi() as aware:
        return _window_state(hwnd, aware, bool(hwnd and _user32.IsWindow(hwnd)))


def is_native_size(hwnd):
    return client_size(hwnd) == _NATIVE_SIZE


def _enum_children(hwnd):
    out = []

    @_ENUMPROC
    def collect(child, _param):
        out.append(child)
        return True

    # EnumChildWindows already enumerates descendants at every depth. Its BOOL is documented
    # as unused; the callback collects the handles the OS actually enumerated.
    _user32.EnumChildWindows(hwnd, collect, 0)
    return out


def _depth(hwnd, root):
    seen = set()
    while hwnd and hwnd != root and hwnd not in seen:
        seen.add(hwnd)
        hwnd = _user32.GetAncestor(hwnd, 1)  # GA_PARENT (excludes an owner)
    return len(seen) if hwnd == root else float('inf')


def _render_rank(hwnd):
    title = window_text(hwnd)
    cls = _window_string(hwnd, _user32.GetClassNameW)
    if 'renderwindowwindow' in (title.casefold(), cls.casefold()):
        return 0
    return 1 if 'render' in title.casefold() else 2


def find_native_hwnd(top_hwnd):
    """Choose a visible exact-size HWND: RenderWindowWindow, then Render title, depth, HWND."""
    if not top_hwnd or not _user32.IsWindow(top_hwnd):
        return None
    with _native_dpi() as aware:
        if aware != _PER_MONITOR_AWARE:
            return None
        windows = dict.fromkeys((top_hwnd, *_enum_children(top_hwnd)))
        hits = [hwnd for hwnd in windows if _user32.IsWindowVisible(hwnd) and is_native_size(hwnd)]
        return min(hits, key=lambda hwnd: (_render_rank(hwnd), _depth(hwnd, top_hwnd), hwnd), default=None)


def _bitmap_to_array(dc, bitmap, w, h):
    header = _BitmapInfoHeader(ctypes.sizeof(_BitmapInfoHeader), w, -h, 1, 32, 0, w * 4 * h, 0, 0, 0, 0)
    bmi = _BitmapInfo(header)
    buf = ctypes.create_string_buffer(w * 4 * h)
    if _gdi32.GetDIBits(dc, bitmap, 0, h, buf, ctypes.byref(bmi), 0) != h:
        return None
    return np.frombuffer(buf, np.uint8).reshape(h, w, 4)[:, :, :3].copy()


def _select_ok(handle):
    return handle not in (None, 0, -1, _HGDI_ERROR)


def _render_bitmap(draw, mem, hdc, bitmap):
    stock = _gdi32.SelectObject(mem, bitmap)
    if not _select_ok(stock):
        return None
    try:
        drawn = draw(mem, hdc)
    finally:
        restored = _gdi32.SelectObject(mem, stock)
    # GetDIBits requires the bitmap to be out of all DCs. Use the original, compatible DC.
    return _bitmap_to_array(hdc, bitmap, *_NATIVE_SIZE) if drawn and _select_ok(restored) else None


def _release_capture_handles(hwnd, hdc, mem, bitmap):
    # Deleting a bitmap still selected after a failed restore is unsafe until its DC is gone.
    try:
        dc_ok = not mem or _gdi32.DeleteDC(mem)
    finally:
        try:
            bitmap_ok = not bitmap or _gdi32.DeleteObject(bitmap)
        finally:
            release_ok = _user32.ReleaseDC(hwnd, hdc)
    return dc_ok and bitmap_ok and release_ok


def _capture(hwnd, draw):
    hdc = _user32.GetDC(hwnd)
    if not hdc:
        return None
    mem = bitmap = None
    frame = None
    try:
        mem = _gdi32.CreateCompatibleDC(hdc)
        if mem:
            bitmap = _gdi32.CreateCompatibleBitmap(hdc, *_NATIVE_SIZE)
            if bitmap:
                frame = _render_bitmap(draw, mem, hdc, bitmap)
    finally:
        released = _release_capture_handles(hwnd, hdc, mem, bitmap)
    return frame if released else None


def _draw_for(backend, hwnd):
    def bitblt(mem, hdc):
        return _gdi32.BitBlt(mem, 0, 0, *_NATIVE_SIZE, hdc, 0, 0, SRCCOPY)

    if backend == BITBLT:
        return bitblt
    if backend == MYBOT:
        def draw(mem, hdc):
            _user32.PrintWindow(hwnd, mem, 0)
            return bitblt(mem, hdc)
        return draw
    return lambda mem, _hdc: _user32.PrintWindow(hwnd, mem, PW_CLIENTONLY | PW_RENDERFULLCONTENT)


def _reject(backend, state):
    if backend not in BACKENDS:
        return 'unsupported_backend'
    if not state['valid']:
        return 'invalid_hwnd'
    if state['thread_dpi_awareness'] != _PER_MONITOR_AWARE or state['dpi'] is None:
        return 'dpi_unverified'
    if state['minimized']:
        return 'minimized'
    if not state['visible']:
        return 'hidden_window'
    return '' if tuple(state['client_size']) == _NATIVE_SIZE else 'wrong_size'


def _capture_result(hwnd, backend, state):
    reason = _reject(backend, state)
    if reason:
        return None, reason
    frame = _capture(hwnd, _draw_for(backend, hwnd))
    if frame is None:
        return None, 'api_failed'
    if float(frame.mean()) < 3.0:
        return None, 'black_frame'
    return frame, ''


def capture(hwnd, backend=PRINTWINDOW_FULL):
    """Return (native BGR frame or None, info) for a verified, visible client.

    Calls are synchronous. A wait timeout on another thread cannot cancel a Win32 call.
    No worker threads, deadlines or fallback window operations are created here.
    """
    started = time.perf_counter()
    state = {}
    try:
        with _native_dpi() as aware:
            state = _window_state(hwnd, aware, bool(hwnd and _user32.IsWindow(hwnd)))
            frame, reason = _capture_result(hwnd, backend, state)
    except Exception:
        frame, reason = None, 'exception'
    info = dict(visible=False, minimized=False, dpi=None)
    info.update(state, backend=backend, duration_ms=round((time.perf_counter() - started) * 1000, 2),
                reason=reason, black=reason == 'black_frame', width=GAME_WIDTH, height=GAME_HEIGHT)
    debug_log.debuglog('win32_capture', 'capture', 'failed' if reason else 'ok', source=backend,
                       duration_ms=info['duration_ms'], reason=reason,
                       actual=f"visible={info['visible']} minimized={info['minimized']}")
    if frame is not None:
        debug_log.debuglog_img('win32_capture', 'capture', frame, backend)
    return frame, info


__all__ = [name for name in globals() if name.isupper() and not name.startswith('_')]
