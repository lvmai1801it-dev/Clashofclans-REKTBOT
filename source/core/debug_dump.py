"""Shared debug image dump, controlled by one flag and one folder per feature.

Turn it on with the DEBUG_IMAGES setting (Settings > General) or the environment variable
CRB_DEBUG_IMAGES=1. Images land in <writable>/logs/debug/<feature>/ so a feature's frames
never mix with another's, and each run gets its own timestamped sub-folder.

    from core.debug_dump import dump
    dump('walls', screen, 'selected wall', region=fp.WALL_ACTION_REGION)

Everything is a no-op while the flag is off, so callers do not need their own guard.
"""
import os
import time

import cv2

try:
    from utils.runtime_paths import resolve_writable_path
except Exception:                                        # pragma: no cover - import guard
    from pathlib import Path

    def resolve_writable_path(relative_path):
        return Path(relative_path)

# How many images one feature may write per run. A debug feature left on during a long session
# would otherwise fill the disk; 200 frames is far more than any single investigation needs.
MAX_IMAGES_PER_FEATURE = 200

# Short feature names, kept as constants so typos do not create stray folders.
WALLS = 'walls'
UPGRADES = 'upgrades'
BUILDER_BASE = 'builder_base'
FARMING = 'farming'
ATTACK = 'attack'
VISION = 'vision'

_state = {'counts': {}, 'root': None}


def enabled():
    """True when the DEBUG_IMAGES setting or CRB_DEBUG_IMAGES=1 is on."""
    if os.environ.get('CRB_DEBUG_IMAGES', '').strip() in ('1', 'true', 'yes', 'on'):
        return True
    try:
        from core import defaults
        return bool(getattr(defaults, 'DEBUG_IMAGES', False))
    except Exception:
        return False


def _feature_dir(feature):
    if _state['root'] is None:
        stamp = time.strftime('%Y-%m-%d_%H-%M-%S')
        _state['root'] = resolve_writable_path(os.path.join('logs', 'debug', stamp))
    folder = _state['root'] / feature
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def dump(feature, image, tag, region=None, caption=None):
    """Write one PNG for `feature`. Returns the path, or None when disabled or out of budget.

    region  - optional (x1, y1, x2, y2) drawn on a copy, so the caller's frame is untouched
    caption - optional one-line note printed on the image
    """
    if not enabled() or image is None or getattr(image, 'size', 0) == 0:
        return None
    count = _state['counts'].get(feature, 0)
    if count >= MAX_IMAGES_PER_FEATURE:
        if count == MAX_IMAGES_PER_FEATURE:
            _state['counts'][feature] = count + 1
            print(f'[DEBUG] {feature}: reached {MAX_IMAGES_PER_FEATURE} images, stopping')
        return None

    out = image.copy()
    if region is not None:
        x1, y1, x2, y2 = [int(v) for v in region]
        cv2.rectangle(out, (x1, y1), (x2, y2), (0, 255, 255), 2)
    if caption:
        cv2.putText(out, caption[:110], (12, 30), cv2.FONT_HERSHEY_SIMPLEX,
                    0.7, (0, 255, 255), 2, cv2.LINE_AA)

    safe_tag = ''.join(c if c.isalnum() or c in '-_' else '_' for c in str(tag))[:60]
    path = _feature_dir(feature) / f'{time.strftime("%H%M%S")}_{count:03d}_{safe_tag}.png'
    try:
        cv2.imwrite(str(path), out)
    except Exception as exc:                              # pragma: no cover - disk issues
        print(f'[DEBUG] {feature}: could not write {path}: {exc}')
        return None
    _state['counts'][feature] = count + 1
    return str(path)


def reset():
    """Start a new run folder and image budget (used by tests)."""
    _state['counts'] = {}
    _state['root'] = None
