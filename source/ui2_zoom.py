# ACBot Basic v1.6.7 - ui2_zoom: uiautomator2-based gestures (multi-touch pinch zoom-out, swipe, drag).
# Reconstructed from Pyarmor-decrypted bytecode (ui2_zoom, Python 3.10).
#
# Local variable names were obfuscated (_var_var_N) and have been renamed; function, argument,
# attribute and global names are original.  Nested function `B` keeps its (minified) name.
import time
import sys
import os
import contextlib
import importlib.util
from pathlib import Path
import adb

# RECON: these three were stored with STORE_GLOBAL at module level (module-scope `global` decl).
_EXTERNAL_UI2_DIR = None
_PIP_UI2_DIR = None      # pip-installed uiautomator2 (site-packages) kept as an asset fallback
u2 = None
RPCUnknownError = Exception  # placeholder until uiautomator2.exceptions.RPCUnknownError is imported
UI2_DEBUG = False


def _ui2_log(message):
    if UI2_DEBUG:
        print(f'[UI2] {message}')


def _setup_external_ui2_if_frozen():
    """Locate an external 'Tools/uiautomator2_data' folder (bundled uiautomator2 package + assets)."""
    global _EXTERNAL_UI2_DIR
    candidates = []
    launch_dir = os.environ.get('APP_LAUNCH_DIR')
    if launch_dir:
        candidates.append(Path(launch_dir) / 'Tools' / 'uiautomator2_data')
    candidates.append(Path(sys.argv[0]).resolve().parent / 'Tools' / 'uiautomator2_data')
    candidates.append(Path.cwd() / 'Tools' / 'uiautomator2_data')
    if getattr(sys, 'frozen', False):
        candidates.append(Path(sys.executable).parent / 'Tools' / 'uiautomator2_data')
    _ui2_log('External data lookup candidates:')
    for idx, cand in enumerate(candidates, start=1):
        _ui2_log(f'  {idx}. {cand}')
    for cand in candidates:
        if cand.exists() and cand.is_dir():
            _EXTERNAL_UI2_DIR = cand
            os.environ['UIAUTOMATOR2_DATA'] = str(cand)
            _ui2_log(f'Using external data folder: {cand}')
            break
    if _EXTERNAL_UI2_DIR is None:
        _ui2_log('No external uiautomator2_data folder found; using package resources')
    return _EXTERNAL_UI2_DIR


def _patch_uiautomator2_resource_lookup():
    """Redirect uiautomator2's with_package_resource() to files in the external folder when present."""
    if _EXTERNAL_UI2_DIR is None:
        return
    try:
        import uiautomator2.utils as ui2_utils
        import uiautomator2.core as ui2_core
    except Exception as e:
        _ui2_log(f'Could not patch resource lookup: {e}')
        return
    original = ui2_utils.with_package_resource

    @contextlib.contextmanager
    def B(filename):
        name = filename
        external = _EXTERNAL_UI2_DIR / name
        if external.exists():
            yield external
            return
        pip_file = _PIP_UI2_DIR / name if _PIP_UI2_DIR else None
        if pip_file is not None and pip_file.exists():
            # The external folder ships without binaries (git-ignored): fall back to the pip copy.
            _ui2_log(f'Using pip package asset for {name}')
            yield pip_file
            return
        with original(name) as res:
            yield res

    ui2_utils.with_package_resource = B
    ui2_core.with_package_resource = B
    _ui2_log('Patched resource lookup for external assets')


def _import_external_uiautomator2():
    """Load the uiautomator2 package from <_EXTERNAL_UI2_DIR>/__init__.py, replacing any cached copy."""
    global u2, RPCUnknownError, _PIP_UI2_DIR
    if _EXTERNAL_UI2_DIR is None:
        return False
    init_py = _EXTERNAL_UI2_DIR / '__init__.py'
    if not init_py.exists():
        _ui2_log(f'External package missing: {init_py}')
        return False
    try:
        pip_mod = sys.modules.get('uiautomator2')
        if pip_mod is not None and getattr(pip_mod, '__file__', None):
            _PIP_UI2_DIR = Path(pip_mod.__file__).resolve().parent
        if _PIP_UI2_DIR is None:
            import importlib.util as _ilu
            spec = _ilu.find_spec('uiautomator2')
            if spec is not None and spec.submodule_search_locations:
                cand = Path(list(spec.submodule_search_locations)[0])
                if cand != _EXTERNAL_UI2_DIR and (cand / 'assets').is_dir():
                    _PIP_UI2_DIR = cand
        for mod_name in list(sys.modules.keys()):
            if mod_name == 'uiautomator2' or mod_name.startswith('uiautomator2.'):
                del sys.modules[mod_name]
        spec = importlib.util.spec_from_file_location(
            'uiautomator2', str(init_py),
            submodule_search_locations=[str(_EXTERNAL_UI2_DIR)])
        if spec is None or spec.loader is None:
            _ui2_log('Failed to build module spec for external uiautomator2')
            return False
        module = importlib.util.module_from_spec(spec)
        sys.modules['uiautomator2'] = module
        spec.loader.exec_module(module)
        u2 = module
        from uiautomator2.exceptions import RPCUnknownError as _rpc_err
        RPCUnknownError = _rpc_err
        _ui2_log(f'Loaded external package from: {_EXTERNAL_UI2_DIR}')
        return True
    except Exception as e:
        _ui2_log(f'External package import failed: {e}')
        return False


def _ensure_uiautomator2_ready():
    global u2, RPCUnknownError
    if u2 is not None:
        return True
    _setup_external_ui2_if_frozen()
    if _import_external_uiautomator2():
        _patch_uiautomator2_resource_lookup()
        return True
    try:
        import uiautomator2 as ui2_mod
        from uiautomator2.exceptions import RPCUnknownError as _rpc_err
    except Exception as e:
        _ui2_log(f'Import failed: {e}')
        return False
    u2 = ui2_mod
    RPCUnknownError = _rpc_err
    _patch_uiautomator2_resource_lookup()
    return True


def _get_device():
    if not _ensure_uiautomator2_ready():
        return None
    try:
        addr = adb.get_bluestacks_addr()
        return u2.connect(addr)
    except Exception as e:
        print('[ZOOM] Device connection failed:', e)
        return None


def _retry_gesture(gesture_func, retries=5, backoff=0.35, device=None):
    """Run gesture_func up to `retries` times with exponential backoff (x1.4).

    On RPCUnknownError mentioning INJECT_EVENTS / SecurityException / performMultiPointerGesture,
    sends a harmless 'input tap 5 5' via the device shell before retrying.
    """
    dev = device
    delay = backoff
    for _attempt in range(retries):
        try:
            gesture_func()
            return True
        except RPCUnknownError as e:
            msg = str(e)
            if ('INJECT_EVENTS' in msg or 'SecurityException' in msg
                    or 'performMultiPointerGesture' in msg) and dev is not None:
                try:
                    dev.shell('input tap 5 5')
                except Exception:
                    pass
            time.sleep(delay)
            delay *= 1.4
        except Exception:
            time.sleep(delay)
            delay *= 1.4
    return False


def swipe_ui2(x1, y1, x2, y2, duration=0.3):
    dur = duration
    d = _get_device()
    if d is None:
        print('[SWIPE] Device connection failed')
        return False
    print(f'[SWIPE] Swiping ({x1},{y1}) -> ({x2},{y2}) duration={dur}s')
    try:
        ok = _retry_gesture(lambda: d.swipe(x1, y1, x2, y2, duration=dur), device=d)
        if ok:
            print('[SWIPE] OK Swipe successful')
            return True
        print('[SWIPE] FAIL Swipe failed after retries')
        return False
    except Exception as e:
        print(f'[SWIPE] FAIL Swipe failed: {e}')
        return False


def drag_ui2(x1, y1, x2, y2, duration=0.8):
    d = _get_device()
    if d is None:
        print('[DRAG] Device connection failed')
        return False
    try:
        ok = _retry_gesture(lambda: d.drag(x1, y1, x2, y2, duration=duration), device=d)
        if ok:
            return True
        return False
    except Exception as e:
        print(f'[DRAG] FAIL Drag failed: {e}')
        return False


def _stage(d, timeout=5.0):
    """The game's GL view. Right after a launch the uiautomator hierarchy sometimes does not list it
    ('stage not found', 10/11 Nov); the app's root content view covers the same screen area."""
    stage = d(resourceId='com.supercell.clashofclans:id/stage')
    if stage.wait(exists=True, timeout=timeout):
        return stage
    root = d(resourceId='android:id/content')
    if root.wait(exists=True, timeout=1.0):
        print('[ZOOM_MULTI] stage not found, using the app root view')
        return root
    return None


TOUCH_DEVICE = None          # (path, max_x, max_y), or () when none was found

EV_SYN, EV_ABS, EV_KEY = 0, 3, 1
BTN_TOOL_FINGER = 325
ABS_MT_SLOT, ABS_MT_TRACKING_ID = 47, 57
ABS_MT_POSITION_X, ABS_MT_POSITION_Y = 53, 54
ABS_MT_TOUCH_MAJOR, ABS_MT_PRESSURE = 48, 58


def _find_touch_device(d):
    """(path, max_x, max_y) of the kernel touchscreen, or () if it cannot be found.

    MEmu 860x732 ignores uiautomator2's injected two-finger MotionEvents in Clash (the same
    pinch does nothing while shell taps/one-finger swipes still work), but writing the Linux
    multi-touch protocol straight to the evdev device zooms every time. The axis maxima are
    kept because some emulators report 0..32767 instead of screen pixels."""
    global TOUCH_DEVICE
    if TOUCH_DEVICE is not None:
        return TOUCH_DEVICE
    TOUCH_DEVICE = ()
    try:
        listing = d.shell(['getevent', '-pl']).output
    except Exception as exc:
        print(f'[ZOOM_MULTI] could not list input devices: {exc}')
        return TOUCH_DEVICE
    path = None
    name = ''
    max_x = max_y = 0
    for line in listing.splitlines():
        s = line.strip()
        if s.startswith('add device'):
            path = s.rsplit(':', 1)[-1].strip()
            name, max_x, max_y = '', 0, 0
        elif path and s.startswith('name:'):
            name = s.split(':', 1)[1].strip().strip('"').lower()
        elif path and 'ABS_MT_POSITION_X' in s:
            try:
                max_x = int(s.rsplit('max', 1)[1].split(',', 1)[0])
            except (IndexError, ValueError):
                max_x = 0
        elif path and 'ABS_MT_POSITION_Y' in s:
            try:
                max_y = int(s.rsplit('max', 1)[1].split(',', 1)[0])
            except (IndexError, ValueError):
                max_y = 0
            if max_x > 0 and max_y > 0 and 'mouse' not in name and 'tablet' not in name:
                TOUCH_DEVICE = (path, max_x, max_y)
                _ui2_log(f'touch device {path} ({name}) range {max_x}x{max_y}')
                return TOUCH_DEVICE
    return TOUCH_DEVICE


def _sendevent_pinch(d, path, max_x, max_y, width, height, cx, cy,
                     start_half, end_half, steps=16, step_sleep=0.02):
    """Symmetric two-finger pinch written to the evdev touchscreen (protocol B).

    All sendevent calls are batched into a single shell command; one adb round-trip per
    event would make the gesture far too slow for the game to read as a pinch."""
    def sx(x):
        return max(0, min(max_x, int(round(x * max_x / float(max(1, width))))))

    def sy(y):
        return max(0, min(max_y, int(round(y * max_y / float(max(1, height))))))

    def ev(*args):
        return f'sendevent {path} ' + ' '.join(str(v) for v in args)

    cmds = [ev(EV_KEY, BTN_TOOL_FINGER, 1)]
    for slot, track, at_x in ((0, 201, cx - start_half), (1, 202, cx + start_half)):
        cmds += [ev(EV_ABS, ABS_MT_SLOT, slot),
                 ev(EV_ABS, ABS_MT_TRACKING_ID, track),
                 ev(EV_ABS, ABS_MT_POSITION_X, sx(at_x)),
                 ev(EV_ABS, ABS_MT_POSITION_Y, sy(cy)),
                 ev(EV_ABS, ABS_MT_TOUCH_MAJOR, 5),
                 ev(EV_ABS, ABS_MT_PRESSURE, 8)]
    cmds += [ev(EV_SYN, 0, 0), f'sleep {step_sleep}']
    for i in range(1, steps + 1):
        half = start_half + (end_half - start_half) * i / float(steps)
        cmds += [ev(EV_ABS, ABS_MT_SLOT, 0),
                 ev(EV_ABS, ABS_MT_POSITION_X, sx(cx - half)),
                 ev(EV_ABS, ABS_MT_SLOT, 1),
                 ev(EV_ABS, ABS_MT_POSITION_X, sx(cx + half)),
                 ev(EV_SYN, 0, 0), f'sleep {step_sleep}']
    cmds += [ev(EV_ABS, ABS_MT_SLOT, 0), ev(EV_ABS, ABS_MT_TRACKING_ID, -1),
             ev(EV_ABS, ABS_MT_SLOT, 1), ev(EV_ABS, ABS_MT_TRACKING_ID, -1),
             ev(EV_KEY, BTN_TOOL_FINGER, 0), ev(EV_SYN, 0, 0)]
    try:
        res = d.shell('; '.join(cmds))
    except Exception as exc:
        print(f'[ZOOM_MULTI] sendevent pinch failed: {exc}')
        return False
    if res.exit_code != 0 or 'denied' in (res.output or '').lower():
        _ui2_log(f'sendevent pinch refused: {res.output[:200]}')
        return False
    return True


def zoom_out_multi(offset_px=400, steps=20, debug=False):
    """Two-finger pinch (zoom out) on the Clash of Clans GL surface.

    Both fingers move symmetrically towards the stage centre, so the gesture midpoint never
    moves and the village does not pan while zooming out. The gesture is normally injected
    through the kernel evdev touchscreen (see _sendevent_pinch); the uiautomator2 gesture is
    only a fallback because MEmu's Clash ignores it in some sessions."""
    n_steps = steps
    d = _get_device()
    if d is None:
        print('[ZOOM_MULTI] Device connection failed')
        return False
    try:
        # FIX: the original checked `stage.exists` once; right after a battle -> home transition the
        # view hierarchy is still rebuilding, so wait briefly for the GL stage view instead of giving up.
        t0 = time.time()
        stage = _stage(d)
        if stage is None:
            print('[ZOOM_MULTI] stage not found after 5s')
            return False
        waited = time.time() - t0
        if waited > 0.5:
            print(f'[ZOOM_MULTI] stage appeared after {waited:.1f}s')
        info = stage.info or {}
        bounds = info.get('bounds') or {}
        left = int(bounds.get('left', 0))
        right = int(bounds.get('right', 1600))
        top = int(bounds.get('top', 0))
        bottom = int(bounds.get('bottom', 900))
        cx = (left + right) // 2
        cy = (top + bottom) // 2
        width = max(1, right - left)
        height = max(1, bottom - top)
        # Keep a wide margin from the left/right edges: on the compact screen the outer
        # 100 px sit under HUD panels (Shop, Sign Up, builders) and a finger that starts
        # on a button makes Clash cancel the whole pinch.
        margin = max(24, int(width * 0.14))
        half = max(8, width // 2 - margin)
        spread = min(int(offset_px), half)
        # Do not collapse both fingers onto the same pixel: a zero-length end was ignored.
        gap = max(12, int(width * 0.02))
        if debug:
            print(f'[ZOOM_MULTI] center=({cx},{cy}) pinch ({cx-spread},{cy})/({cx+spread},{cy}) -> '
                  f'({cx-gap},{cy})/({cx+gap},{cy}) spread={spread} steps={n_steps}')
        device = _find_touch_device(d)
        if device:
            if _sendevent_pinch(d, device[0], device[1], device[2], width, height,
                                cx, cy, spread, gap, steps=max(10, min(int(n_steps), 16))):
                time.sleep(0.35)
                return True
            print('[ZOOM_MULTI] falling back to the uiautomator gesture')
        # UiObject.gesture(start1, start2, end1, end2, steps)
        ok = _retry_gesture(
            lambda: stage.gesture((cx - spread, cy), (cx + spread, cy),
                                  (cx - gap, cy), (cx + gap, cy), steps=int(n_steps)),
            device=d)
        if ok:
            time.sleep(0.35)
            return True
    except Exception as e:
        print(f'[ZOOM_MULTI] FAIL: {e}')
    return False


def zoom_out(debug=False):
    try:
        import zoomnorm
        zoomnorm.reset_world_scale()     # a plain zoom-out is not a normalised home view
    except Exception:
        pass
    return zoom_out_multi(debug=debug)


# Pinch response of the game (11 Nov, MEmu): non-linear with a dead zone (10 px did nothing,
# 90 px gave x1.8, 110 px x2.3), so zoomnorm calibrates one spread length per scenery.


def _pinch(spread_from, spread_to, debug=False):
    d = _get_device()
    if d is None:
        print('[ZOOM_MULTI] Device connection failed')
        return False
    try:
        stage = _stage(d)
        if stage is None:
            print('[ZOOM_MULTI] stage not found after 5s')
            return False
        b = (stage.info or {}).get('bounds') or {}
        cx = (int(b.get('left', 0)) + int(b.get('right', 1600))) // 2
        cy = (int(b.get('top', 0)) + int(b.get('bottom', 900))) // 2
        a, z = int(spread_from), int(spread_to)
        if debug:
            print(f'[ZOOM_MULTI] pinch {a}px -> {z}px')
        ok = _retry_gesture(
            lambda: stage.gesture((cx - a, cy), (cx + a, cy), (cx - z, cy), (cx + z, cy), steps=20),
            device=d)
        if ok:
            time.sleep(0.5)
            return True
    except Exception as e:
        print(f'[ZOOM_MULTI] pinch FAIL: {e}')
    return False


def zoom_out_verified(vision, debug=False):
    """Zoom out and report whether the IMAGE proves the camera reached the reference view.

    Returns (sent, confirmed):
      sent      - the pinch gesture was delivered to the emulator
      confirmed - a picture taken afterwards measures the reference scale

    The reference for 860x732 is zoomnorm.TARGET_COMPACT (0.92), the scale the 860 templates
    were cut at (measured 6 Dec: 0.920 with zero spread). A picture that shows no Town Hall, or
    a scale outside tolerance, is NOT a confirmation - the caller must keep map-coordinate work
    waiting rather than run it on an unknown scale.
    """
    sent = zoom_out(debug=debug)
    if not sent:
        return False, False
    try:
        import zoomnorm
        scale, score, _pos = zoomnorm.measure_scale(vision)
    except Exception as exc:
        print(f'[ZOOM] verify failed: {exc.__class__.__name__}: {exc}')
        return True, False
    if scale is None:
        print('[ZOOM] no Town Hall in view, zoom NOT confirmed')
        return True, False
    target = zoomnorm.TARGET_COMPACT if getattr(vision, 'compact_display', False) else zoomnorm.TARGET
    ok = abs(scale - target) <= zoomnorm.TOLERANCE
    print(f'[ZOOM] scale {scale:.3f} score {score:.3f} target {target:.2f} -> '
          f'{"confirmed" if ok else "NOT confirmed"}')
    return True, ok


def zoom_out_home(vision, debug=False):
    """Zoom out, then zoom back in to the reference scale when the home scenery zooms out further
    than the classic one (zoomnorm.py). Use at the home village only."""
    ok = zoom_out_multi(debug=debug)
    if getattr(vision, 'compact_display', False):
        # The 860 templates were cut from the fully zoomed-out 860 view, so 1.0 already is the
        # reference scale. zoomnorm's Town Hall templates are tiny 18x20 crops and report a
        # bogus 0.46x, which made the bot pinch back IN after the zoom-out.
        import zoomnorm
        zoomnorm.reset_world_scale()
        return ok
    try:
        import zoomnorm
        if zoomnorm.enabled() and vision is not None:
            zoomnorm.normalize(vision, zoom_out_full=lambda: zoom_out_multi(debug=debug),
                               spread=lambda px: _pinch(60, 60 + px, debug), label='home: ')
    except Exception as e:
        print(f'[ZOOM] scale check failed: {e.__class__.__name__}: {e}')
    return ok
