"""Optional, per-worker diagnostic events and images. No emulator or UI dependencies."""

from datetime import datetime
from functools import wraps
import json
from pathlib import Path
import re
import shutil
import threading
import time
import traceback
from uuid import uuid4

from core import debug_dump, defaults

MAX_BYTES = 64 * 1024 * 1024
MAX_EVENTS = 10_000
_FLAGS = ('DEBUG_ENABLED', 'DEBUG_LOG', 'DEBUG_IMAGES', 'DEBUG_TRACE', 'DEBUG_FEATURES', 'DEBUG_MAX_IMAGES')
_FIELDS = {'action', 'actual', 'caption', 'duration_ms', 'error_type', 'expected', 'reason', 'score',
           'source', 'status', 'threshold', 'traceback'}
_SECRET = re.compile(r'(?i)(?:token|password|credential|authorization|account[ _-]?id)\b\s*[:=].*')
_lock = threading.RLock()
_cfg = {}
_session = {}


def configure(cfg):
    with _lock:
        _cfg.update({key: cfg.get(key, getattr(defaults, key)) for key in _FLAGS})


def begin_session(log_path):
    path = Path(log_path)
    with _lock:
        _session.update(root=path.with_name(f'{path.stem}_{uuid4().hex}'), frames=0, images=0,
                        bytes=0, events=0, last={})


def end_session():
    with _lock:
        _session.clear()


def session_directory():
    with _lock:
        return _session.get('root')


def prune_sessions(logs, cutoff):
    for path in logs.glob('log-????-??-??_??-??_*'):
        match = re.fullmatch(r'log-(\d{4}-\d\d-\d\d)_\d\d-\d\d_[0-9a-f]{32}', path.name)
        if not match or path.is_symlink() or not path.is_dir() or path.resolve().parent != logs.resolve():
            continue
        try:
            if datetime.strptime(match[1], '%Y-%m-%d').date() < cutoff:
                shutil.rmtree(path)
        except (ValueError, OSError):
            pass


def _flag(key):
    return _cfg.get(key, getattr(defaults, key))


def _selected(feature, function):
    filters = str(_flag('DEBUG_FEATURES') or '').replace(',', ' ').split()
    return not filters or any(item in ('*', feature, f'{feature}/{function}') for item in filters)


def _active(key, feature, function):
    if not _session:
        return False
    legacy = key == 'DEBUG_IMAGES' and images_configured()
    return bool((legacy or (_flag('DEBUG_ENABLED') and _flag(key))) and _selected(feature, function))


def images_enabled(feature, function):
    return _active('DEBUG_IMAGES', feature, function)


def images_configured():
    return bool(_flag('DEBUG_IMAGES') or debug_dump.legacy_enabled())


def template_image(frame, key, box, offset, size, location, score, threshold):
    if frame.shape[:2] != (732, 860) or not images_enabled('templates', 'match_template'):
        return
    x, y = (a + b for a, b in zip(offset, location))
    w, h = size
    marks = [('search', box or (0, 0, 860, 732), key),
             ('confidence', None, f'{score:.3f} / {threshold:.3f}')]
    if score >= threshold:
        marks.append(('match', (x, y, x + w, y + h), key))
    debuglog_img('templates', 'match_template', frame, key, marks=marks)


def _text(value):
    return _SECRET.sub('[redacted]', str(value).replace('\n', ' '))[:350]


def _fields(fields):
    return {key: _text(value) if isinstance(value, str) else value for key, value in fields.items()
            if key in _FIELDS and (value is None or isinstance(value, (str, int, float, bool)))}


def _event(feature, function, event, fields, *, paths=(), frame_id=None):
    if _session['events'] >= MAX_EVENTS and not paths:
        return
    key = (feature, function, event)
    now = time.monotonic()
    if not paths and now - _session['last'].get(key, -10) < 1:
        return
    root = _session['root']
    row = dict(timestamp=datetime.now().isoformat(timespec='milliseconds'), feature=_text(feature),
               function=_text(function), event=_text(event), **_fields(fields))
    if paths:
        row.update(frame_id=frame_id, images=[p.relative_to(root).as_posix() for p in paths])
    try:
        root.mkdir(parents=True, exist_ok=True)
        with (root / 'debug.log').open('a', encoding='utf-8') as output:
            output.write(json.dumps(row, ensure_ascii=False) + '\n')
    except OSError:
        return
    _session['events'] += 1
    if not paths:
        _session['last'][key] = now


def debuglog(feature, function, event, **fields):
    if _active('DEBUG_LOG', feature, function):
        with _lock:
            if _session:
                _event(feature, function, event, fields)


def debuglog_img(feature, function, frame, tag, *, marks=(), render=None, caption=None):
    """Save unmodified native frame and optional marked copy, sharing one frame ID."""
    if not images_enabled(feature, function) or not getattr(frame, 'size', 0):
        return ()
    with _lock:
        if not _session:
            return ()
        try:
            limit = int(_flag('DEBUG_MAX_IMAGES'))
        except (TypeError, ValueError):
            limit = defaults.DEBUG_MAX_IMAGES
        if _session['images'] + 1 + bool(marks or render) > limit or _session['bytes'] >= MAX_BYTES:
            return ()
        frame_id = f"{_session['frames'] + 1:03d}"
        path = _session['root'] / debug_dump.safe_name(feature) / debug_dump.safe_name(function)
        path /= f'{frame_id}_{debug_dump.safe_name(tag)}'
        labels = [(kind, data, _text(label)) for kind, data, label in marks]
        paths, size = debug_dump.dump(feature, frame, tag, destination=path, marks=labels, render=render,
                                      byte_limit=MAX_BYTES - _session['bytes'])
        if paths:
            _session['frames'] += 1
            _session['images'] += len(paths)
            _session['bytes'] += size
            _event(feature, function, tag, {'caption': caption}, paths=paths, frame_id=frame_id)
        return paths


def debug_trace(feature):
    def decorate(fn):
        name = fn.__qualname__

        @wraps(fn)
        def traced(*args, **kwargs):
            if not _active('DEBUG_TRACE', feature, name):
                return fn(*args, **kwargs)
            start = time.monotonic()
            with _lock:
                if _session:
                    _event(feature, name, 'entry', {})
            try:
                result = fn(*args, **kwargs)
            except Exception as exc:
                stack = ' > '.join(f'{Path(f.filename).name}:{f.lineno}:{f.name}'
                                   for f in traceback.extract_tb(exc.__traceback__))
                with _lock:
                    if _session:
                        _event(feature, name, 'error', {'error_type': type(exc).__name__, 'traceback': stack})
                raise
            with _lock:
                if _session:
                    _event(feature, name, 'exit', {'duration_ms': (time.monotonic() - start) * 1000,
                                                    'status': 'returned'})
            return result

        return traced
    return decorate
