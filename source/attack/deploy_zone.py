# attack.deploy_zone - where troops may not be dropped, and a ring of safe drop points around it.
#
# Two sources, best available first:
#   1. models/deploy_zone.onnx - a U-Net (efficientnet-b4, 3 classes, IoU ~0.99 vs hand labels),
#      the same "deploy_zone_sdk" model used by other CoC bots. Per pixel it predicts:
#          0 = DEPLOYABLE   troops may be dropped here
#          1 = NO_DEPLOY    the red zone around the base (the red line)
#          2 = INTERFACE   UI to avoid (resource bars, army bar, buttons)
#      The file is not committed: drop it into runtime/models/ and this module picks it up
#      automatically (needs the onnxruntime package; install for everyone via requirements.txt).
#   2. Fallback: the in-game deploy border (attack.redline): the border line and everything
#      inside it is forbidden, so points on the border are safe.
#   3. Last resort: the outer deploy edges (attack.geometry.FOUR_SIDES) - always legal ground.
#
# deploy_ring() walks rays out of the base and returns drop points hugging the OUTSIDE of the
# forbidden zone around the whole map, so every wave has somewhere legal to land.
import os

import cv2
import numpy as np

from attack import redline
from attack.geometry import FOUR_SIDES
from utils.runtime_paths import resolve_resource_path

import fixed_points as fp


IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], np.float32)   # normalization used by the SDK
IMAGENET_STD = np.array([0.229, 0.224, 0.225], np.float32)
MAX_EDGE = 1280                     # the model input is never upscaled
ALIGN = 32                           # tensor sides are zero-padded to a multiple of this
SAFETY_PX = 12                       # stay this far outside the predicted forbidden zone
RING_ANGLES = 96                     # rays out of the base used to build the drop ring
STEP_PX = 4
MIN_RING_POINTS = 24
OUT_MARGIN = 8                       # never drop this close to the screen edge
REDLINE_SAMPLES = 24                 # fallback: points sampled along each red-line edge

_session = None
_session_path = None
_last_error = ''
_last_mask = None               # forbidden mask of the last deploy_ring() call (for wave point checks)
_last_cls = None                # raw class map of the last predict() (for debug images)
_last_origin = None             # ring origin actually used (TH or geometric base centre)
_last_stats = {}                # raw / validated / rejected counts + source of the last ring
ENABLED = {'on': True}          # the compact form's ONNX red-line toggle (off = fallback border)


def model_path():
    try:
        return resolve_resource_path('models/deploy_zone.onnx')
    except Exception:
        return None


def onnx_ready():
    """(usable, why-not) - for the log line that says which zone source served the battle."""
    path = model_path()
    if not path or not os.path.exists(path):
        return False, 'models/deploy_zone.onnx not found'
    try:
        import onnxruntime  # noqa: F401
    except ImportError:
        return False, 'onnxruntime is not installed'
    return True, ''


def _get_session():
    global _session, _session_path, _last_error
    path = model_path()
    if not path or not os.path.exists(path):
        return None
    if _session is not None and _session_path == path:
        return _session
    try:
        import onnxruntime as ort
        providers = [p for p in ('CUDAExecutionProvider', 'DmlExecutionProvider', 'CPUExecutionProvider')
                     if p in ort.get_available_providers()]
        _session = ort.InferenceSession(path, providers=providers)
        _session_path = path
        _last_error = ''
    except Exception as exc:
        _session, _session_path, _last_error = None, None, f'{exc.__class__.__name__}: {exc}'
    return _session


def last_mask():
    """The forbidden mask behind the last deploy_ring() call, or None (model not used)."""
    return _last_mask


def last_classes():
    """The raw (H, W) class map of the last predict() call, or None (for debug images)."""
    return _last_cls


def last_ring_origin():
    """The origin the last deploy_ring() used: Town Hall or geometric base centre."""
    return _last_origin


def last_stats():
    """Counts and actual source of the last deploy_ring() (for logs and debug images)."""
    return dict(_last_stats)


def predict(frame):
    """(H, W) uint8 class map (0 deployable / 1 no-deploy / 2 interface) at frame size, or None."""
    sess = _get_session()
    if sess is None or frame is None or frame.size == 0:
        return None
    global _last_error
    try:
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w = rgb.shape[:2]
        k = min(MAX_EDGE / max(w, h), 1.0)
        sw, sh = max(1, round(w * k)), max(1, round(h * k))
        if (sw, sh) != (w, h):
            rgb = cv2.resize(rgb, (sw, sh), interpolation=cv2.INTER_LINEAR)
        x = (rgb.astype(np.float32) / 255.0 - IMAGENET_MEAN) / IMAGENET_STD
        tw, th = -(-sw // ALIGN) * ALIGN, -(-sh // ALIGN) * ALIGN
        tensor = np.zeros((1, 3, th, tw), np.float32)
        tensor[0, :, :sh, :sw] = x.transpose(2, 0, 1)
        out = sess.run([sess.get_outputs()[0].name], {sess.get_inputs()[0].name: tensor})[0][0]
        cls = out.argmax(axis=0)[:sh, :sw].astype(np.uint8)
        if (sw, sh) != (w, h):
            cls = cv2.resize(cls, (w, h), interpolation=cv2.INTER_NEAREST)
        _last_error = ''
        return cls
    except Exception as exc:
        _last_error = f'{exc.__class__.__name__}: {exc}'
        return None


def _ui_mask(shape):
    m = np.zeros(shape[:2], bool)
    if shape[1] == 860 and shape[0] == 732:
        for x1, y1, x2, y2 in fp.DEPLOY_ZONE_COMPACT_UI_REGIONS:
            m[y1:y2, x1:x2] = True
        return m
    for x1, y1, x2, y2 in redline.UI_REGIONS:
        m[y1:y2, x1:x2] = True
    return m


def forbidden_mask(frame):
    """bool (H, W): True where troops may NOT be dropped, or None when no model ran."""
    global _last_cls
    cls = predict(frame)
    _last_cls = cls
    if cls is None:
        return None
    no = (cls == 1) | (cls == 2)
    no = cv2.dilate(no.astype(np.uint8), np.ones((SAFETY_PX, SAFETY_PX), np.uint8)).astype(bool)
    no |= _ui_mask(frame.shape)
    return no


def _dedupe(points):
    """Stable first-occurrence de-duplication of integer screen points."""
    seen, out = set(), []
    for p in points:
        q = (int(round(p[0])), int(round(p[1])))
        if q not in seen:
            seen.add(q)
            out.append(q)
    return out


def _valid_point(point, shape, mask, margin=OUT_MARGIN):
    """Screen bounds + margin + forbidden mask; the mask already includes the UI regions."""
    x, y = int(round(point[0])), int(round(point[1]))
    h, w = shape[:2]
    if not (margin <= x < w - margin and margin <= y < h - margin):
        return False
    return mask is None or not mask[y, x]


def is_safe_point(point, shape, mask):
    """Public check for jittered taps: inside the screen margin and outside the forbidden zone."""
    return _valid_point(point, shape, mask)


def _mask_center(cls, shape):
    """Geometric base centre: centroid of the largest class-1 area, UI excluded."""
    if cls is None:
        return None
    base = ((cls == 1) & ~_ui_mask(shape)).astype(np.uint8)
    n, _labels, stats, centroids = cv2.connectedComponentsWithStats(base, connectivity=8)
    if n <= 1:
        return None
    areas = stats[1:, cv2.CC_STAT_AREA]
    i = int(areas.argmax()) + 1
    if areas[i - 1] < shape[0] * shape[1] * 0.002:
        return None
    return (float(centroids[i][0]), float(centroids[i][1]))


def deploy_ring(frame, center=None, source_log=None):
    """[(x, y), ...] drop points just outside the forbidden zone, ordered around the base.

    ONNX model first; without it the red-line border; without that the outer edges. The ONNX
    ring uses the best of the requested origin (Town Hall) and the geometric centre of the
    class-1 area, so an off-centre Town Hall cannot shrink coverage. All points are validated
    after generation and de-duplicated. `source_log` gets the actual selected source only.
    The mask used is remembered for last_mask(), so callers can re-check jittered points."""
    global _last_mask, _last_cls, _last_origin, _last_stats
    mask = forbidden_mask(frame) if ENABLED['on'] else None
    _last_mask = mask
    if mask is None:
        _last_cls = None                    # never leave a class map from the previous battle
    avoid = mask if mask is not None else _ui_mask(frame.shape)
    points, source, origin, raw, geo = [], 'no validated drop points', None, 0, None

    if mask is not None:
        centers = []
        if center is not None:
            centers.append((int(center[0]), int(center[1])))
        geo = _mask_center(_last_cls, frame.shape)
        if geo is not None and all(abs(geo[0] - c[0]) + abs(geo[1] - c[1]) > 2 for c in centers):
            centers.append(geo)
        for c in centers:
            ring_c = _dedupe(_onnx_ring(frame, c, mask))
            valid_c = [p for p in ring_c if _valid_point(p, frame.shape, mask)]
            if len(valid_c) > len(points):
                points, raw, origin = valid_c, len(ring_c), c
        if len(points) >= MIN_RING_POINTS:
            source = f'deploy_zone.onnx ({len(points)} points)'

    if len(points) < MIN_RING_POINTS:
        red = _dedupe(_redline_ring(frame))
        raw = len(red)
        points = [p for p in red if _valid_point(p, frame.shape, avoid)]
        if len(points) >= MIN_RING_POINTS:
            source = f'red line ({len(points)} points)'

    if len(points) < MIN_RING_POINTS:
        edge = _dedupe(_edge_ring())
        raw = len(edge)
        points = [p for p in edge if _valid_point(p, frame.shape, avoid)]
        if points:
            source = f'outer deploy edges (fallback, {len(points)} points)'

    if source_log is not None:
        suffix = f' ({_last_error})' if _last_error and not points else ''
        source_log.append(source + suffix)
    _last_origin = origin
    _last_stats = {
        'raw': raw, 'validated': len(points), 'rejected': max(0, raw - len(points)),
        'source': source + (f' ({_last_error})' if _last_error and not points else ''),
        'origin': origin, 'mask_center': geo if mask is not None else None,
    }
    return points


def _onnx_ring(frame, center, mask):
    if mask is None:
        return []
    h, w = frame.shape[:2]
    cx, cy = center
    points = []
    for i in range(RING_ANGLES):
        ang = 2.0 * np.pi * i / RING_ANGLES
        dx, dy = np.cos(ang), np.sin(ang)
        x = float(cx)
        y = float(cy)
        seen_forbidden = False
        found = None
        d = 0.0
        while d < 2000:
            ix, iy = int(round(x)), int(round(y))
            if not (0 <= ix < w and 0 <= iy < h):
                break
            if mask[iy, ix]:
                seen_forbidden = True
            elif seen_forbidden:
                # first deployable pixel after leaving the red zone: step a little further out
                for extra in (6, 12, 24):
                    ox, oy = int(round(x + dx * extra)), int(round(y + dy * extra))
                    if (0 <= ox < w and 0 <= oy < h and not mask[oy, ox]
                            and OUT_MARGIN <= ox <= w - OUT_MARGIN and OUT_MARGIN <= oy <= h - OUT_MARGIN):
                        found = (ox, oy)
                        break
                if found:
                    break
            x += dx * STEP_PX
            y += dy * STEP_PX
            d += STEP_PX
        if found:
            points.append(found)
    return points


def _redline_ring(frame, source_log=None):
    """Fallback ring: points on the deploy border detected by attack.redline."""
    pts = []
    try:
        depths = redline.detect(frame)
        if depths:
            cx, cy = frame.shape[1] / 2.0, frame.shape[0] / 2.0
            for edge_index, depth_list in depths.items():
                for j in range(REDLINE_SAMPLES):
                    t = (j + 0.5) / REDLINE_SAMPLES
                    px, py = redline.point_on_line(edge_index, depth_list, t)
                    ix, iy = int(round(px)), int(round(py))
                    if not (0 <= ix < frame.shape[1] and 0 <= iy < frame.shape[0]):
                        continue
                    # a hair further out is always legal ground
                    dx, dy = ix - cx, iy - cy
                    n = (dx * dx + dy * dy) ** 0.5 or 1.0
                    pts.append((int(round(ix + dx / n * 6)), int(round(iy + dy / n * 6))))
    except Exception:
        pts = []
    if source_log is not None:
        source_log.append(f'red line ({len(pts)} points)' if len(pts) >= MIN_RING_POINTS
                          else 'red line failed')
    return pts


def _edge_ring():
    """Last resort: the outer deploy edges themselves (always legal ground)."""
    pts = []
    for p1, p2 in FOUR_SIDES:
        for j in range(1, 20):
            t = j / 20.0
            pts.append((int(round(p1[0] + (p2[0] - p1[0]) * t)),
                        int(round(p1[1] + (p2[1] - p1[1]) * t))))
    return pts
