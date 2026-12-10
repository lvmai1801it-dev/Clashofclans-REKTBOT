"""Shared PNG writer and native-coordinate annotations for debug diagnostics."""

import os
from pathlib import Path
import time
from uuid import uuid4

import cv2
import numpy as np

from core import defaults
from utils.runtime_paths import resolve_writable_path

MAX_IMAGES_PER_FEATURE = 200
WALLS, UPGRADES, BUILDER_BASE, FARMING, ATTACK, VISION = (
    'walls', 'upgrades', 'builder_base', 'farming', 'attack', 'vision'
)
_state = {'counts': {}, 'root': None}

YELLOW, GREEN, RED, BLUE, PURPLE, ORANGE = (
    (0, 255, 255), (0, 255, 0), (0, 0, 255), (255, 100, 0), (200, 0, 200), (0, 165, 255)
)
BOX_COLORS = {'roi': YELLOW, 'search': YELLOW, 'match': GREEN, 'tap_region': RED, 'ocr': BLUE}
TEXT_COLORS = {'confidence': YELLOW, 'state': ORANGE, 'error': RED, 'warning': ORANGE}


def legacy_enabled():
    return bool(defaults.DEBUG_IMAGES or os.getenv('CRB_DEBUG_IMAGES', '').lower().strip()
                in ('1', 'true', 'yes', 'on'))


def enabled():
    from core import debug_log

    return debug_log.images_configured() or legacy_enabled()


def safe_name(value):
    return ''.join(c if c.isalnum() or c in '-_' else '_' for c in str(value))[:60] or 'unnamed'


def _label(out, label, point, color):
    h, w = out.shape[:2]
    x, y = point
    cv2.putText(out, str(label)[:110], (max(0, min(w - 1, x)), max(13, min(h - 1, y))),
                cv2.FONT_HERSHEY_SIMPLEX, 0.46, color, 1, cv2.LINE_AA)


def _box(out, kind, box, label):
    x1, y1, x2, y2 = map(int, box)  # xyxy, exclusive right/bottom (same as numpy crop)
    color = BOX_COLORS[kind]
    if x2 > x1 and y2 > y1:
        cv2.rectangle(out, (x1, y1), (x2 - 1, y2 - 1), color, 1)
        _label(out, label, (x1, y1 - 4), color)


def _mark(out, kind, data, label, row):
    if kind in BOX_COLORS:
        _box(out, kind, data, label)
    elif kind == 'tap':
        point = tuple(map(int, data))
        cv2.circle(out, point, 9, RED, 1)
        cv2.drawMarker(out, point, RED, cv2.MARKER_CROSS, 13, 1)
        _label(out, f'{label} {point}', (point[0] + 10, point[1]), RED)
    elif kind == 'swipe':
        start, end = (tuple(map(int, p)) for p in data)
        cv2.arrowedLine(out, start, end, PURPLE, 2)
        _label(out, f'{label} {start} -> {end}', (start[0], start[1] - 5), PURPLE)
    elif kind == 'polygon':
        cv2.polylines(out, [np.asarray(data, dtype=np.int32)], True, GREEN, 1)
    elif kind == 'mask':
        mask = np.asarray(data, dtype=bool)
        out[mask] = out[mask] // 2 + np.asarray(RED, dtype=np.uint8) // 2
    elif kind in TEXT_COLORS:
        _label(out, label, (8, row), TEXT_COLORS[kind])


def _annotated(image, marks):
    out = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR) if image.ndim == 2 else image.copy()
    row = 17
    for kind, data, label in marks:
        _mark(out, kind, data, label, row)
        row += 15 if kind in TEXT_COLORS else 0
    return out


def _encode(image):
    ok, png = cv2.imencode('.png', image)
    if not ok:
        raise OSError('OpenCV could not encode debug PNG')
    return png


def _write_pngs(images, byte_limit):
    written = []
    try:
        payloads = [(path, _encode(image)) for path, image in images]
        size = sum(data.nbytes for _, data in payloads)
        if size > byte_limit:
            return (), 0
        for path, data in payloads:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as file:
                written.append(path)
                file.write(memoryview(data))
        return tuple(written), size
    except (OSError, ValueError, TypeError, cv2.error):
        for path in written:
            try:
                path.unlink()
            except OSError:
                pass
        return (), 0


def _session_dump(image, destination, marks, render, byte_limit):
    try:
        raw = destination.with_name(destination.name + '_raw.png')
        files = [(raw, image)]
        if marks or render:
            overlay = destination.with_name(destination.name + '_overlay.png')
            files.append((overlay, render(image.copy()) if render else _annotated(image, marks)))
        return _write_pngs(files, byte_limit)
    except Exception:  # a custom diagnostic renderer must not interrupt the battle
        return (), 0


def dump(feature, image, tag, region=None, caption=None, *, destination=None,
         marks=(), render=None, byte_limit=float('inf')):
    """Legacy single PNG, or (paths, bytes) for a session frame and optional overlay."""
    if destination is not None:
        return _session_dump(image, Path(destination), marks, render, byte_limit)
    from core import debug_log

    legacy_marks = [('roi', region, '')] if region is not None else []
    if caption:
        legacy_marks.append(('confidence', None, caption))
    if debug_log.session_directory() is not None:
        group = 'village' if feature in (WALLS, UPGRADES) else feature
        paths = debug_log.debuglog_img(group, feature, image, tag, marks=legacy_marks, caption=caption)
        return str(paths[-1]) if paths else None
    if not enabled() or image is None or not getattr(image, 'size', 0):
        return None
    feature = safe_name(feature)
    count = _state['counts'].get(feature, 0)
    if count >= MAX_IMAGES_PER_FEATURE:
        return None
    if _state['root'] is None:
        _state['root'] = resolve_writable_path(f"logs/debug/{time.strftime('%Y-%m-%d_%H-%M-%S')}_{uuid4().hex[:8]}")
    out = _annotated(image, legacy_marks) if legacy_marks else image
    path = _state['root'] / feature / f'{count:03d}_{safe_name(tag)}.png'
    paths, _ = _write_pngs([(path, out)], byte_limit)
    if paths:
        _state['counts'][feature] = count + 1
        return str(path)
    return None


def reset():
    """Reset the legacy writer's budget."""
    _state.update(counts={}, root=None)
