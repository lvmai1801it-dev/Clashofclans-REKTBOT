# ACBot Basic v1.6.7 - vision: OpenCV template matching, digit recognition, screen-state detection.
# Reconstructed from Pyarmor-decrypted bytecode (vision, Python 3.10).
#
# Notes on naming:
#   * The original source was passed through a minifier before Pyarmor: the `self` parameter of
#     each method (and some nested helpers / closure cells) carry single-letter names (A, B, C, ...).
#     Those argument/function names are real and are preserved verbatim.
#   * Local variables were obfuscated by Pyarmor (_var_var_N) and have been renamed by usage.
#   * No OCR engine (Tesseract etc.) is used anywhere: all digits are read by matching binarised
#     glyph crops against PNG digit templates (templates/digits/ui, templates/digits/battle).
import time
import re
import cv2
import adb
import numpy as np
import os
from pathlib import Path
import fixed_points as fp
import defaults
from utils.runtime_paths import resolve_resource_path, app_root, bundle_root
from fixed_points import crop
from digit_ocr import DigitOCR

VISION_DEBUG = False
ATTACK_DEBUG = False
ARMY_DEBUG = False
THZONE_DEBUG = False
# The "x" glyph on a troop card is 6x6 (AmountX_0_92.png). It matches above 0.99 on a real card
# and below 0.86 on background noise; 0.9 keeps the card's own glyph and rejects the rest.
AMOUNT_X_THRESHOLD = 0.9


def _digits_to_int(text):
    """Lấy phần số từ kết quả OCR glyph, như StringRegExpReplace(..., "\\D", "").

    Trả về int, hoặc None nếu không có chữ số. AutoIt coi "0" là đọc thất bại
    ở getTroopCountSmall nên caller sẽ thử getTroopCountBig.
    """
    if not text:
        return None
    digits = re.sub(r'\D', '', text)
    if not digits:
        return None
    try:
        return int(digits)
    except ValueError:
        return None


# Permanent home-village buttons (template, screen region). Any two of them identify the home village
# when the Magic Items / Inventory button does not match (see is_home_village).
HOME_MARKERS = (
    ('attack_button', (0, 585, 130, 732)),
    ('build_button', (720, 590, 860, 732)),
    ('shop_button_home', (740, 305, 860, 430)),
    ('magic_items', (630, 630, 735, 732)),
)


class Vision:

    # ------------------------------------------------------------------ template loading

    @staticmethod
    def _imread_unicode_safe(path, mode):
        data = np.fromfile(str(path), dtype=np.uint8)
        if data.size == 0:
            return None
        return cv2.imdecode(data, mode)

    def _template_path(D, sub_path=''):
        sub = sub_path
        base = D.template_dir
        if base.is_absolute():
            return base / sub if sub else base
        rel = base / sub if sub else base
        return resolve_resource_path(str(rel))

    def _template_scan_roots(E):
        """Template roots: [<bundle>/templates, <app>/templates] (external app folder overrides/extends)."""
        base = E.template_dir
        if base.is_absolute():
            return [base]
        roots = []
        bundle_dir = bundle_root() / base
        app_dir = app_root() / base
        if bundle_dir.exists():
            roots.append(bundle_dir)
        if app_dir.exists() and app_dir != bundle_dir:
            roots.append(app_dir)
        if not roots:
            roots.append(resolve_resource_path(str(base)))
        return roots

    def load_digit_templates(A):
        A.DIGIT_UI = {}
        A.DIGIT_BATTLE = {}
        for folder, target in ((A._template_path('digits/ui'), A.DIGIT_UI),
                               (A._template_path('digits/battle'), A.DIGIT_BATTLE)):
            for png in Path(folder).glob('*.png'):
                digit = png.stem[0]          # first char of file name is the digit label
                img = A._imread_unicode_safe(png, cv2.IMREAD_GRAYSCALE)
                if img is None:
                    continue
                _, img = cv2.threshold(img, 180, 255, cv2.THRESH_BINARY)
                target.setdefault(digit, []).append(img)
        if VISION_DEBUG:
            print('[VISION] UI digits:', {k: len(v) for k, v in A.DIGIT_UI.items()})
            print('[VISION] Battle digits:', {k: len(v) for k, v in A.DIGIT_BATTLE.items()})

    def load_all_templates(C, root=None):
        templates = {}
        roots = [Path(root)] if root is not None else C._template_scan_roots()
        for root_dir in roots:
            for p in Path(root_dir).rglob('*.png'):
                if p.relative_to(root_dir).parts[0] in ('digits', 'tabs', 'townhall', 'walls', 'cc_requests'):
                    continue
                key = p.stem.lower()
                tpl = C.load_template(str(p), cv2.IMREAD_GRAYSCALE)
                if tpl is None:
                    print('Failed to load:', p)
                    continue
                templates[key] = tpl     # later roots (app dir) override earlier (bundle) by stem
        if VISION_DEBUG:
            print(f'[VISION] Loaded {len(templates)} templates')
        return templates

    def _load_template_group(B, subdir, mode=cv2.IMREAD_COLOR):
        group = {}
        for root_dir in B._template_scan_roots():
            folder = root_dir / subdir
            if not (folder.exists() and folder.is_dir()):
                continue
            for p in folder.glob('*.png'):
                key = p.stem.lower()
                group[key] = B.load_template(str(p), mode)
        return group

    def __init__(A, display_size=None):
        # 860x732 is the only supported screen now: the 1600x900 profile was removed.
        A.compact_display = True
        A.template_dir = Path(defaults.TEMPLATES_DIR)
        A.last_th_pos = None
        A.DIGIT_UI = {}
        A.DIGIT_BATTLE = {}
        A.load_digit_templates()
        # "b" comes from build.png - a stray non-digit crop that made the set look populated
        # and kept the fallback below from ever running, so no digit could be matched at all.
        A.DIGIT_BATTLE.pop('b', None)
        if A.compact_display and not A.DIGIT_BATTLE:
            # The 860 result screen draws the same glyph shapes as the 1600 battle digits.
            # match_digit_battle resizes each sample to the glyph, so the 1600 set reads the
            # 860 "You got" numbers (checked: 366715 / 503522 / 8933).
            # shortcut: the 860 set still has no digits/battle of its own, so read the
            # legacy templates/ folder; cut a 860 set and drop this fallback when convenient.
            old_base = Path('templates')
            for root_dir in (app_root() / old_base, bundle_root() / old_base):
                folder = root_dir / 'digits' / 'battle'
                if not folder.is_dir():
                    continue
                for png in folder.glob('*.png'):
                    digit = png.stem[0]
                    if digit not in '0123456789':
                        continue
                    img = A._imread_unicode_safe(png, cv2.IMREAD_GRAYSCALE)
                    if img is None:
                        continue
                    _, img = cv2.threshold(img, 180, 255, cv2.THRESH_BINARY)
                    A.DIGIT_BATTLE.setdefault(digit, []).append(img)
        A.home_digit_templates = {}
        A._home_counter_ocr = None
        A._autoit_ocr = None
        if A.compact_display:
            try:
                A._home_counter_ocr = DigitOCR(A._template_path('digits/home'))
            except (OSError, ValueError, cv2.error) as exc:
                print(f'[VISION] Could not load home DigitOCR templates: {exc}')
            # OCR AutoIt: glyph thưa + so luma tuyệt đối. Độc lập với DigitOCR,
            # dùng được cho mọi vùng HUD (vàng/elixir/kim cương/thời gian).
            try:
                from autoit_ocr import AutoItOcr, default_samples_dir
                samples = default_samples_dir()
                if samples is not None:
                    A._autoit_ocr = AutoItOcr(samples)
                    print(f'[VISION] AutoIt OCR ready: {len(A._autoit_ocr.available())} models ({samples})')
                else:
                    print('[VISION] AutoIt OCR skipped: lib/OcrSamples not found')
            except Exception as exc:
                print(f'[VISION] AutoIt OCR unavailable: {exc}')
            for digit, template in A._load_template_group('digits/home', cv2.IMREAD_GRAYSCALE).items():
                if len(digit) == 1 and digit in '0123456789' and template is not None:
                    glyph = template['img']
                    if cv2.countNonZero(glyph):
                        A.home_digit_templates[digit] = A._normalise_home_digit(glyph)
        A.templates = A.load_all_templates()
        A.tab_templates = A._load_template_group('tabs', cv2.IMREAD_COLOR)
        if A.compact_display:
            # 860 cards are square; the 1600 tab pictures are wide art slices and do not
            # scale to them (0.5/0.42/0.35 only produced false positives). Use the 860
            # set only, and ignore mis-cropped thumbnails (e.g. a 14x11 digit).
            A.tab_templates = {k: t for k, t in A.tab_templates.items()
                               if t and min(t['w'], t['h']) >= 24}
        A.th_templates = A._load_template_group('townhall', cv2.IMREAD_COLOR)
        A.wall_level_templates = A._load_template_group('walls', cv2.IMREAD_COLOR)
        A.cc_request_templates = A._load_template_group('cc_requests', cv2.IMREAD_COLOR)
        A.cg_templates = {}
        A.cg_ui_templates = {}
        A.cg_super_templates = {}
        A.army_edit_templates = A._load_template_group('army_edit', cv2.IMREAD_COLOR)
        for root_dir in A._template_scan_roots():
            cg_dir = root_dir / 'clangames'
            if not (cg_dir.exists() and cg_dir.is_dir()):
                continue
            for p in cg_dir.glob('*.png'):
                key = p.stem.lower()
                tpl = A.load_template(str(p), cv2.IMREAD_COLOR)
                if key.startswith('cgsuper_'):
                    A.cg_super_templates[key] = tpl
                elif key.startswith('cg_') or key.startswith('cgarmy_') or key.startswith('cgspell_'):
                    A.cg_templates[key] = tpl
                elif key.startswith('ui_'):
                    A.cg_ui_templates[key] = tpl
        if VISION_DEBUG:
            print(f'[VISION] Clan Games loaded{len(A.cg_templates)} challenges, '
                  f'{len(A.cg_ui_templates)} ui, {len(A.cg_super_templates)} super')
        A.TH_ALLOWED_POLY = np.array(fp.TH_ZONE_POLY, dtype=np.int32)
        A.tab_matches = {}
        A.tab_scores = {}
        A.use_smallest_troop_bar_size = False
        A._tab_scale_locked = False

    def apply_runtime_config(A, config):
        pass

    # ------------------------------------------------------------------ troop bar (attack tabs)

    def _detect_tabs_for_scale(Z, roi, search_region, tab_scale):
        region = search_region
        scale = tab_scale
        found = {}
        matches = {}
        scores = {}
        for name, tpl in Z.tab_templates.items():
            img = tpl['img']
            w = int(tpl['w'])
            h = int(tpl['h'])
            if scale != 1.0:
                scaled = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
                if scaled is None or scaled.size == 0:
                    continue
                img = scaled
                h, w = img.shape[:2]
            if name.startswith('hero_'):
                thr = 0.8
            elif name.startswith('spell_'):
                thr = 0.8
            elif name.startswith('troop_'):
                thr = 0.9
            elif name.startswith('siege_'):
                thr = 0.7
            else:
                thr = 0.75
            res = cv2.matchTemplate(roi, img, cv2.TM_CCOEFF_NORMED)
            if name.startswith('spell_'):
                # Spells may occupy up to two slots: collect up to 2 separated peaks.
                _, max_val, _, _ = cv2.minMaxLoc(res)
                if max_val < thr:
                    continue
                multi_thr = max(0.88, max_val - 0.05)
                ys, xs = np.where(res >= multi_thr)
                candidates = []
                for x, y in zip(xs, ys):
                    score = float(res[y, x])
                    cx = x + w // 2                      # NB: x not offset by region[0] (as in original)
                    cy = region[1] + y + h // 2
                    candidates.append((score, cx, cy))
                candidates.sort(key=lambda item: item[0], reverse=True)
                min_dist = int(max(w, h) * 0.6)
                picked = []
                for score, cx, cy in candidates:
                    if any(abs(cx - px) < min_dist and abs(cy - py) < min_dist for _, px, py in picked):
                        continue
                    picked.append((score, cx, cy))
                    if len(picked) >= 2:
                        break
                if picked:
                    found[name] = (picked[0][1], picked[0][2])
                    matches[name] = [(px, py) for _, px, py in picked]
                    scores[name] = float(picked[0][0])
                    if ATTACK_DEBUG:
                        print(f'[VISION] Tab {name} found x{len(picked)} (best={picked[0][0]:.2f})')
                continue
            method = cv2.TM_CCORR_NORMED if name.startswith('siege_') else cv2.TM_CCOEFF_NORMED
            result = cv2.matchTemplate(roi, img, method) if name.startswith('siege_') else res
            _, max_val, _, max_loc = cv2.minMaxLoc(result)
            if max_val >= thr:
                cx = max_loc[0] + w // 2
                cy = region[1] + max_loc[1] + h // 2
                found[name] = (cx, cy)
                matches[name] = [(cx, cy)]
                scores[name] = float(max_val)
                if ATTACK_DEBUG:
                    print(f'[VISION] Tab {name} found ({max_val:.2f})')
        # FIX (21 Nov): siege cards are matched with TM_CCORR_NORMED, which scores 0.87-0.94 on any
        # card, so every siege picture "matched" somewhere and the first one in the list was used
        # (seen: the x0 Archer card was tapped as "siege barracks" while the real machine, 0.99, was
        # never played). A battle has one siege slot: keep the best match only, and not even that one
        # when a known troop, hero or spell card sits on the same slot.
        siege = [n for n in found if n.startswith('siege_')]
        if siege:
            best = max(siege, key=lambda n: scores.get(n, 0.0))
            bx = found[best][0]
            near = int(45 * scale)
            taken = any(abs(px - bx) < near for n, pts in matches.items() if not n.startswith('siege_')
                        for px, _py in pts)
            for n in siege:
                if n != best or taken:
                    found.pop(n, None)
                    matches.pop(n, None)
                    scores.pop(n, None)
        return found, matches, scores

    def detect_tabs(A):
        screen = A.grab()
        h, w, _c = screen.shape
        if (w, h) == (860, 732):
            region = (0, fp.TROOP_BAR_Y, w, h)
            scales = (1.0, 1.05, 0.95)
        else:
            region = fp.TROOP_BAR_REGION
            scales = (1.0, 0.8)
        roi = crop(screen, region)
        if ATTACK_DEBUG:
            cv2.imwrite('DEBUG_TABS_ROI.png', roi)
        if A.compact_display:
            candidates = [(scale, *A._detect_tabs_for_scale(roi, region, scale)) for scale in scales]
            scale, found, matches, scores = max(candidates,
                key=lambda item: (len(item[1]), sum(item[3].values())))
            A.tab_matches, A.tab_scores = matches, scores
            print(f'[VISION] 860x732 troop-card scale {scale:.2f}: {len(found)} detected.')
            return found
        if not A._tab_scale_locked:
            found_100, matches_100, scores_100 = A._detect_tabs_for_scale(roi, region, 1.0)
            found_80, matches_80, scores_80 = A._detect_tabs_for_scale(roi, region, 0.8)
            use_small = len(found_80) > len(found_100) or (
                len(found_80) == len(found_100) and sum(scores_80.values()) > sum(scores_100.values()))
            A.use_smallest_troop_bar_size = use_small
            A._tab_scale_locked = True
            label = '80%' if use_small else '100%'
            print(f'[VISION] Troop bar scale : {label}')
            A.tab_matches = matches_80 if use_small else matches_100
            A.tab_scores = scores_80 if use_small else scores_100
            return found_80 if use_small else found_100
        scale = 0.8 if A.use_smallest_troop_bar_size else 1.0
        found, matches, scores = A._detect_tabs_for_scale(roi, region, scale)
        A.tab_matches = matches
        A.tab_scores = scores
        return found

    # ------------------------------------------------------------------ capture / generic matching

    def grab(A):
        return adb.screenshot()

    def grab_full(A):
        return adb.screenshot()

    def load_template(B, path, mode=cv2.IMREAD_GRAYSCALE):
        img = B._imread_unicode_safe(path, mode)
        if img is None:
            raise RuntimeError(f'Could not load {path}')
        h, w = img.shape[:2]
        return {'img': img, 'w': w, 'h': h}

    def match_any_template(E, roi_gray, template_keys, threshold=0.9):
        for key in template_keys:
            tpl = E.templates.get(key)
            if not tpl:
                continue
            res = cv2.matchTemplate(roi_gray, tpl['img'], cv2.TM_CCOEFF_NORMED)
            _, max_val, _, _ = cv2.minMaxLoc(res)
            if VISION_DEBUG:
                print(f'[VISION] {key} match score: {max_val:.3f}')
            if max_val >= threshold:
                return True, key
        return False, None

    def match_template_region(E, region, template_key, threshold=0.85):
        box = region
        key = template_key
        x1, y1, x2, y2 = box
        screen = E.grab()
        roi = screen[y1:y2, x1:x2]
        if roi.size == 0:
            return None
        tpl = E.templates.get(key)
        if not tpl:
            tpl = E.cc_request_templates.get(key)
        if not tpl:
            return None
        tpl_img = tpl['img']
        if roi.shape[0] < tpl_img.shape[0] or roi.shape[1] < tpl_img.shape[1]:
            if VISION_DEBUG:
                print(f'[VISION] {key} larger than region {box}, skipping')
            return None
        if len(tpl_img.shape) == 3 and len(roi.shape) == 3:
            roi_gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
            tpl_gray = cv2.cvtColor(tpl_img, cv2.COLOR_BGR2GRAY)
            res = cv2.matchTemplate(roi_gray, tpl_gray, cv2.TM_CCOEFF_NORMED)
        elif len(tpl_img.shape) == 2 and len(roi.shape) == 3:
            roi_gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
            res = cv2.matchTemplate(roi_gray, tpl_img, cv2.TM_CCOEFF_NORMED)
        else:
            res = cv2.matchTemplate(roi, tpl_img, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)
        if VISION_DEBUG:
            print(f'[VISION] {key} region score: {max_val:.3f}')
        if max_val < threshold:
            return None
        cx = x1 + max_loc[0] + tpl['w'] // 2
        cy = y1 + max_loc[1] + tpl['h'] // 2
        return cx, cy

    def match_template_region_multiscale(D, region, template_key, threshold=0.85, scales=None):
        key = template_key
        scale_list = scales
        if scale_list is None:
            scale_list = [round(i * 0.1, 1) for i in range(5, 11)]   # 0.5 .. 1.0
        x1, y1, x2, y2 = region
        screen = D.grab()
        roi = screen[y1:y2, x1:x2]
        if roi.size == 0:
            return None
        tpl = D.templates.get(key)
        if not tpl:
            tpl = D.cc_request_templates.get(key)
        if not tpl:
            return None
        tpl_img = tpl['img']
        if len(tpl_img.shape) == 3:
            tpl_gray = cv2.cvtColor(tpl_img, cv2.COLOR_BGR2GRAY)
        else:
            tpl_gray = tpl_img
        roi_gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY) if len(roi.shape) == 3 else roi
        roi_h, roi_w = roi_gray.shape[:2]
        best_val = -1
        best_loc = None
        best_w = 0
        best_h = 0
        for s in scale_list:
            th, tw = tpl_gray.shape[:2]
            sw = max(1, int(tw * s))
            sh = max(1, int(th * s))
            if sh > roi_h or sw > roi_w:
                continue
            scaled = cv2.resize(tpl_gray, (sw, sh), interpolation=cv2.INTER_AREA)
            res = cv2.matchTemplate(roi_gray, scaled, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(res)
            if max_val > best_val:
                best_val = max_val
                best_loc = max_loc
                best_w = sw
                best_h = sh
        if best_val < threshold or best_loc is None:
            return None
        cx = x1 + best_loc[0] + best_w // 2
        cy = y1 + best_loc[1] + best_h // 2
        return cx, cy

    def find_all_templates(B, key, threshold=0.85):
        if key not in B.templates:
            return []
        screen = B.grab()
        gray = cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY)
        tpl_img = B.templates[key]['img']
        h, w = tpl_img.shape[:2]
        res = cv2.matchTemplate(gray, tpl_img, cv2.TM_CCOEFF_NORMED)
        ys, xs = np.where(res >= threshold)
        points = list(zip(xs, ys))
        results = []
        for x, y in points:
            cx = x + w // 2
            cy = y + h // 2
            duplicate = False
            for ex, ey, ew, eh in results:
                ecx = ex + ew // 2
                ecy = ey + eh // 2
                if abs(cx - ecx) < w * 0.6 and abs(cy - ecy) < h * 0.6:
                    duplicate = True
                    break
            if not duplicate:
                results.append((x, y, w, h))
        results.sort(key=lambda b: b[1])
        return results

    # ------------------------------------------------------------------ army / home screen

    def find_army_bars(D):
        screen = D.grab()
        _h, _w, _c = screen.shape
        region = (665, 127, 1268, 894)
        roi = crop(screen, region)
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        tpl_img = D.templates['army_bar']['img']
        th = D.templates['army_bar']['h']
        tw = D.templates['army_bar']['w']
        res = cv2.matchTemplate(gray, tpl_img, cv2.TM_CCOEFF_NORMED)
        thr = 0.9
        hits = []
        for y in range(res.shape[0]):
            for x in range(res.shape[1]):
                score = res[y, x]
                if score >= thr:
                    cx = region[0] + x + tw // 2
                    cy = region[1] + y + th // 2
                    hits.append((cx, cy, score))
        hits.sort(key=lambda m: m[1])
        slots = []
        min_gap = th
        for x, y, score in hits:
            if not slots or abs(y - slots[-1][1]) > min_gap:
                slots.append((x, y))
        if ARMY_DEBUG:
            for i, (x, y) in enumerate(slots):
                print(f'[VISION] Slot {i} at y={y}')
                cv2.circle(screen, (x, y), 8, (0, 255, 0), -1)
            cv2.imwrite('debug_army_bars_clicks.png', screen)
            print(f'[VISION] Found {len(slots)} army bars')
        return slots

    def find_army_button(C):
        screen = C.grab()
        _h, _w, _c = screen.shape
        region = fp.HOME_BUTTONS_LEFT_REGION
        roi = crop(screen, region)
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        tpl = C.templates['army_button']
        res = cv2.matchTemplate(gray, tpl['img'], cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)
        if ARMY_DEBUG:
            print(f'[VISION] Army button match score: {max_val:.3f}')
        if max_val >= 0.9:
            cx = region[0] + max_loc[0] + tpl['w'] // 2
            cy = region[1] + max_loc[1] + tpl['h'] // 2
            return cx, cy
        return None

    def find_army_dropdown(C):
        screen = C.grab()
        h, w, _c = screen.shape
        region = (int(w * 0.25), 0, int(w * 0.75), int(h * 0.5))
        roi = crop(screen, region)
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        tpl = C.templates['army_dropdown']
        res = cv2.matchTemplate(gray, tpl['img'], cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)
        if ARMY_DEBUG:
            print(f'[VISION] Army dropdown match score: {max_val:.3f}')
        if max_val >= 0.9:
            cx = region[0] + max_loc[0] + tpl['w'] // 2
            cy = region[1] + max_loc[1] + tpl['h'] // 2
            return cx, cy
        return None

    def _marker_lit(A, screen, key, region, min_ratio=0.8):
        """True when the best match of `key` in `region` is about as bright as the template itself
        (a darkened match means a window or menu is covering the village)."""
        tpl = A.templates[key]['img']
        tpl_gray = tpl if tpl.ndim == 2 else cv2.cvtColor(tpl, cv2.COLOR_BGR2GRAY)
        x1, y1, x2, y2 = region
        roi = cv2.cvtColor(screen[y1:y2, x1:x2], cv2.COLOR_BGR2GRAY)
        if roi.shape[0] < tpl_gray.shape[0] or roi.shape[1] < tpl_gray.shape[1]:
            return False
        _mn, _mx, _ml, loc = cv2.minMaxLoc(cv2.matchTemplate(roi, tpl_gray, cv2.TM_CCOEFF_NORMED))
        patch = roi[loc[1]:loc[1] + tpl_gray.shape[0], loc[0]:loc[0] + tpl_gray.shape[1]]
        return float(patch.mean()) >= min_ratio * float(tpl_gray.mean())

    def village_covered(A, screen=None):
        """True when the home HUD buttons match but are dimmed, i.e. a window/menu is on top.

        is_home_village() deliberately returns False in that case (a covered HUD must not be
        mistaken for a ready village), so startup uses this to tell "menu open" apart from
        "not the village at all" and can close the menu instead of giving up."""
        if screen is None:
            screen = A.grab()
        if not A.compact_display or screen is None:
            return False
        matched = dark = 0
        for key, region in HOME_MARKERS:
            if not A.match_template(screen, key, 0.8, region=region):
                continue
            matched += 1
            if not A._marker_lit(screen, key, region):
                dark += 1
        return matched >= 2 and dark >= 2

    def is_home_village(A, screen=None):
        if screen is None:
            screen = A.grab()
        if A.compact_display:
            if screen is None or screen.shape[:2] != (732, 860):
                return False
            return sum(bool(A.match_template(screen, key, 0.8, region=region))
                       and A._marker_lit(screen, key, region)
                       for key, region in HOME_MARKERS) >= 2
        h, w, _c = screen.shape
        region = (int(w * 0.5), int(h * 0.5), w, h)       # bottom-right quadrant
        roi = crop(screen, region)
        if VISION_DEBUG:
            cv2.imwrite('debug_home_roi.png', roi)
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        matched, key = A.match_any_template(gray, template_keys=['magic_items'], threshold=0.9)
        if matched:
            if VISION_DEBUG:
                print(f'[VISION] HOME VILLAGE DETECTED via {key} ✅')
            return True
        # UPDATE (Clash of Titans, 16 Nov 2026): the Magic Items button becomes the Inventory button and
        # the Battle button gets "small UI changes". One changed icon must not hide the home village, so
        # any two of the other permanent home buttons also count.
        # A marker only counts at full brightness: an open window (upgrade, Battle menu...) darkens
        # everything behind it, and template matching alone ignores brightness.
        hits = [k for k, region in HOME_MARKERS
                if k in A.templates and A.match_template(screen, k, 0.8, region=region)
                and A._marker_lit(screen, k, region)]
        if len(hits) >= 2:
            if VISION_DEBUG:
                print(f'[VISION] HOME VILLAGE DETECTED via {hits} ✅')
            return True
        if VISION_DEBUG:
            print('[VISION] NOT home village ❌')
        return False

    def is_in_battle(A):
        screen = A.grab()
        h, w, _c = screen.shape
        x1, y1, x2, y2 = ((0, 565, 135, 635) if (w, h) == (860, 732)
                          else (6, 502, 217, 749))
        region = (max(0, min(x1, w - 1)), max(0, min(y1, h - 1)),
                  max(1, min(x2, w)), max(1, min(y2, h)))
        roi = crop(screen, region)
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        matched, key = A.match_any_template(
            gray, template_keys=['end_battle', 'end_battle0.8', 'surrender_battle'], threshold=0.9)
        if ATTACK_DEBUG and matched:
            print(f'[VISION] Battle detected via {key}')
        return matched

    def is_battle_end(E):
        screen = E.grab()
        h, w, _c = screen.shape
        region = (int(w * 0.35), int(h * 0.6), int(w * 0.65), h)
        roi = crop(screen, region)
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        if ATTACK_DEBUG:
            cv2.imwrite('debug_battle_end_roi.png', roi)
        debug_img = screen.copy()
        for key in ('return_home', 'claim_reward', 'card_claim'):
            tpl = E.templates.get(key)
            if not tpl:          # template not cut yet (e.g. an 860x732 set during migration)
                continue
            res = cv2.matchTemplate(gray, tpl['img'], cv2.TM_CCOEFF_NORMED)
            _min_val, max_val, _min_loc, max_loc = cv2.minMaxLoc(res)
            if ATTACK_DEBUG:
                print(f'[VISION] {key} score: {max_val:.3f}')
                bx = region[0] + max_loc[0]
                by = region[1] + max_loc[1]
                th, tw = tpl['img'].shape[:2]
                cv2.rectangle(debug_img, (bx, by), (bx + tw, by + th), (0, 0, 255), 2)
            if max_val >= 0.85:
                if ATTACK_DEBUG:
                    cv2.imwrite(f'debug_battle_end_{key}_MATCH.png', debug_img)
                return True
        if ATTACK_DEBUG:
            cv2.imwrite('debug_battle_end_NO_MATCH.png', debug_img)
        return False

    def find_okay_button(B):
        screen = B.grab()
        gray = cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY)
        tpl = B.templates['okay_button']
        res = cv2.matchTemplate(gray, tpl['img'], cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)
        if ARMY_DEBUG:
            print(f'[VISION] CC button score: {max_val:.3f}')
        if max_val >= 0.9:
            cx = max_loc[0] + tpl['w'] // 2
            cy = max_loc[1] + tpl['h'] // 2
            return cx, cy
        return None

    def find_wall_upgrade(O, full_screen=False, screen=None):
        if screen is None:
            screen = O.grab()
        gray = cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY)
        x1, y1, x2, y2 = fp.UPGRADE_LIST_REGION
        roi = gray[y1:y2, x1:x2]
        tpl = O.templates['wall_upgrade']
        res = cv2.matchTemplate(roi, tpl['img'], cv2.TM_CCOEFF_NORMED)
        thr = 0.9
        mask = (res >= thr).astype(np.uint8)
        num, labels, stats, _centroids = cv2.connectedComponentsWithStats(mask, connectivity=8)
        candidates = []
        for i in range(1, num):
            left = stats[i, cv2.CC_STAT_LEFT]
            top = stats[i, cv2.CC_STAT_TOP]
            cw = stats[i, cv2.CC_STAT_WIDTH]
            ch = stats[i, cv2.CC_STAT_HEIGHT]
            if cw <= 0 or ch <= 0:
                continue
            patch = res[top:top + ch, left:left + cw].copy()
            lbl = labels[top:top + ch, left:left + cw]
            patch[lbl != i] = -1.0
            _, peak, _, peak_loc = cv2.minMaxLoc(patch)
            if peak < thr:
                continue
            px = left + peak_loc[0]
            py = top + peak_loc[1]
            label = screen[y1 + py:y1 + py + tpl['h'], x1 + px:x1 + px + tpl['w']].astype(np.int16)
            b, g, r = label.transpose(2, 0, 1)
            white = (b > 175) & (g > 175) & (r > 175) & (np.abs(r - b) < 55)
            green = (g > 135) & (g > r + 20) & (g > b + 35)
            # A green "Wall" entry places a new segment instead of selecting an existing one.
            if white.mean() < 0.1 or green.sum() >= white.sum():
                continue
            candidates.append((px, py, float(peak)))
        if VISION_DEBUG:
            print(f'[VISION] wall_upgrade candidate groups: {len(candidates)}')
        if candidates:
            left, top, score = max(candidates, key=lambda item: item[1])   # lowest on screen
            cx = x1 + left + tpl['w'] // 2
            cy = y1 + top + tpl['h'] // 2
            if VISION_DEBUG:
                dbg = screen.copy()
                tl = (x1 + left, y1 + top)
                br = (x1 + left + tpl['w'], y1 + top + tpl['h'])
                cv2.rectangle(dbg, tl, br, (0, 0, 255), 2)
                cv2.circle(dbg, (cx, cy), 5, (0, 255, 0), -1)
                cv2.putText(dbg, f'score={score:.3f}', (tl[0], max(20, tl[1] - 8)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1, cv2.LINE_AA)
                cv2.imwrite('debug_wall_upgrade_match.png', dbg)
                print(f'[VISION] wall_upgrade selected box={tl}->{br} center=({cx},{cy}) score={score:.3f}')
            return cx, cy
        return None

    # ------------------------------------------------------------------ town hall

    def find_townhall(B):
        screen = B.grab()
        best_score = 0
        best_pos = None
        best_name = None
        # On the compact screen the only TH templates are small leftovers from the 1600 set
        # (18x20 px crops of unrelated UI); they match noise at ~0.4-0.5 and would point the
        # deploy ring at a random corner. Accept nothing below 0.6 there and let
        # get_townhall_pos fall back to the base centre.
        min_score = 0.6
        for name, tpl in B.th_templates.items():
            res = cv2.matchTemplate(screen, tpl['img'], cv2.TM_CCOEFF_NORMED)   # colour (BGR) match
            while True:
                _, score, _, loc = cv2.minMaxLoc(res)
                if score < min_score:
                    break
                cx = loc[0] + tpl['w'] // 2
                cy = loc[1] + tpl['h'] // 2
                # suppress this peak in the result map, then look for the next one
                cv2.rectangle(res, loc, (loc[0] + tpl['w'], loc[1] + tpl['h']), 0, -1)
                if not B.th_inside_allowed_area(cx, cy):
                    continue
                if score > best_score:
                    best_score = score
                    best_pos = (cx, cy)
                    best_name = name
        if best_pos:
            B.last_th_pos = best_pos
            B.last_th_name = best_name
            print(f'[ATTACK] TH accepted: {best_name}')
            if THZONE_DEBUG:
                print(f'[ATTACK DEBUG] TH accepted: {best_name} {best_pos} score={best_score:.3f}')
                B.debug_draw_th_grid(screen, best_pos)
            return best_pos
        print('[VISION]TH not detected')
        B._save_unknown_th(screen)
        return None

    def _save_unknown_th(A, screen):
        """A Town Hall no template knows (TH19 from the Clash of Titans update, or a TH19 troop skin):
        keep the scouting screen (at most one every 10 minutes) so a th19 template can be cut from it
        (templates/townhall/th19*.png). The attack still runs, aimed at the base centre.

        The 860x732 profile has no usable TH templates at all, so every compact battle would land
        here; skip it there (the deploy ring already uses the base centre) instead of saving a
        frame per battle."""
        if getattr(A, 'compact_display', False):
            return
        now = time.time()
        if now - getattr(A, '_last_unknown_th', 0) < 600:
            return
        A._last_unknown_th = now
        try:
            folder = os.path.join('logs', 'th_unknown')
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, f"th_unknown_{time.strftime('%Y-%m-%d_%H-%M-%S')}.png")
            cv2.imwrite(path, screen)
            print(f'[VISION] Unknown Town Hall (new TH19?) - screen saved to {path} for a template')
        except Exception:
            pass

    def get_townhall_pos(A, fallback=(791, 429)):
        if A.compact_display:
            fallback = (430, 366)          # centre of the 860x732 map
        pos = A.find_townhall()
        if pos:
            return pos
        if A.last_th_pos:
            return A.last_th_pos
        return fallback

    def detect_wall_level(C):
        screen = C.grab()
        roi = crop(screen, fp.WALL_LEVEL_CHECK_REGION)
        best_key = None
        best_score = 0
        for key, tpl in C.wall_level_templates.items():
            res = cv2.matchTemplate(roi, tpl['img'], cv2.TM_CCOEFF_NORMED)
            _, score, _, _ = cv2.minMaxLoc(res)
            if score > best_score:
                best_score = score
                best_key = key
        if VISION_DEBUG:
            print('Wall level match:', best_key, best_score)
        if best_key and best_score > 0.7:
            return int(best_key.replace('lvl', ''))
        return None

    # ------------------------------------------------------------------ loot / digit reading
    def read_loot(I, screen=None):
        """Home-village gold/elixir/dark counters (top-right) for 860x732 display.

        Toạ độ lấy từ ocr_regions (port nguyên VillageReport.au3:39-41).
        MyBot đọc làng nhà bằng "coc-ms"; loot=True để tự bake nếu chữ chuyển
        màu vàng sự kiện và lọc \\D thay vì huỷ cả kết quả.
        """
        if screen is None:
            screen = I.grab()

        import ocr_regions as _orr
        gold = I._read_autoit_counter(screen, _orr.HOME_GOLD, _orr.HOME_MODEL, loot=True)
        elixir = I._read_autoit_counter(screen, _orr.HOME_ELIXIR, _orr.HOME_MODEL, loot=True)
        dark = I._read_autoit_counter(screen, _orr.HOME_DARK, _orr.HOME_MODEL, loot=True)

        if gold is None:
            gold = I._read_compact_home_counter(screen, fp.HOME_GOLD_REGION)
        if elixir is None:
            elixir = I._read_compact_home_counter(screen, fp.HOME_ELIXIR_REGION)
        if dark is None:
            dark = I._read_compact_home_counter(screen, fp.HOME_DARK_REGION)

        return gold, elixir, dark

    @staticmethod
    def _normalise_home_digit(glyph):
        x, y, w, h = cv2.boundingRect(glyph)
        return cv2.resize(glyph[y:y + h, x:x + w], (24, 32), interpolation=cv2.INTER_LINEAR)

    def _match_loot_digit(self, glyph):
        """Enemy-loot digits on the 860 screen. The home digit set (10 glyphs, 24x32)
        reads the enemy panel correctly; digits/ui gave 1150 for 3350."""
        if not getattr(self, 'compact_display', False) or not self.home_digit_templates:
            return self.match_digit(glyph)
        normal = self._normalise_home_digit(glyph)
        best_score, best_digit = 0.0, ''
        for digit, sample in self.home_digit_templates.items():
            try:
                score = cv2.matchTemplate(normal, sample, cv2.TM_CCOEFF_NORMED).item()
            except Exception:
                continue
            if score > best_score:
                best_score, best_digit = score, digit
        return best_digit if best_score >= 0.6 else ''

    def _read_compact_home_counter(self, screen, region):
        if self._home_counter_ocr is None or screen is None:
            return None
        x1, y1, x2, y2 = region
        if not (0 <= x1 < x2 <= screen.shape[1] and 0 <= y1 < y2 <= screen.shape[0]):
            return None
        digits = self._home_counter_ocr.read(screen, (x1, y1, x2 - x1, y2 - y1))
        return int(digits) if digits is not None else None

    def _read_autoit_counter(self, screen, region, model='coc-ms', loot=False):
        """Đọc số HUD bằng OCR AutoIt (glyph thưa, so luma tuyệt đối).

        Không dùng Tesseract và không dùng template ảnh: glyph đọc từ
        lib/OcrSamples của MyBot. Nhanh (~2 ms cho 125x20) và giữ đúng hành vi
        của MyBot gốc. Trả về None nếu OCR chưa nạp được hoặc không khớp.

        loot=True: dùng read_loot() để tự xử lý chữ vàng sự kiện
        (_OcrNormalizeYellowLoot của MyBot) và lọc \\D thay vì huỷ cả kết quả.
        """
        ocr = getattr(self, '_autoit_ocr', None)
        if ocr is None or screen is None:
            return None
        x1, y1, x2, y2 = region
        if not (0 <= x1 < x2 <= screen.shape[1] and 0 <= y1 < y2 <= screen.shape[0]):
            return None
        crop_img = screen[y1:y2, x1:x2]
        if crop_img.size == 0:
            return None
        if loot:
            text = ocr.read_loot(crop_img, model)
        else:
            text = ocr.read(crop_img, model, remove_space=True)
            text = re.sub(r'\D', '', text)
        if not text:
            return None
        try:
            return int(text)
        except ValueError:
            return None

    def _enemy_loot_regions(D, screen):
        """Enemy available-loot regions, shifted by the offset of the 'available_loot' anchor template."""
        h, w = screen.shape[:2]
        if (w, h) == (860, 732):
            # The 860 loot panel is at a fixed place. The anchor shift moved the gold
            # region down by 12 px (y78 instead of y70) and every number was missed.
            return (fp.ENEMY_GOLD_REGION, fp.ENEMY_ELIXIR_REGION,
                    fp.ENEMY_DARK_REGION)
        else:
            base = (fp.ENEMY_GOLD_REGION, fp.ENEMY_ELIXIR_REGION, fp.ENEMY_DARK_REGION)
            search_region = fp.ENEMY_LOOT_ANCHOR_SEARCH_REGION

        anchor = D.templates.get('available_loot')
        if not anchor:
            return base
        hit = D.match_template(screen, 'available_loot', fp.ENEMY_LOOT_ANCHOR_THRESHOLD,
                               region=search_region)
        if not hit:
            return base
        ref_x, ref_y = fp.ENEMY_LOOT_ANCHOR_TOP_LEFT if (w, h) != (860, 732) else (base[0][0], base[0][1] - 27)
        dx = int(hit[0] - anchor['w'] // 2) - ref_x
        dy = int(hit[1] - anchor['h'] // 2) - ref_y
        return tuple((x1 + dx, y1 + dy, x2 + dx, y2 + dy) for x1, y1, x2, y2 in base)

    def detect_loot(F):
        """Enemy base available loot (gold, elixir, dark) during scouting."""
        screen = F.grab()
        gold_r, elixir_r, dark_r = F._enemy_loot_regions(screen)
        if getattr(F, 'compact_display', False) and getattr(F, '_autoit_ocr', None) is not None:
            # OCR AutoIt, dùng đúng profile riêng của MyBot cho từng tài nguyên
            # (GetResources.au3:33/35/43). Toạ độ lấy từ ocr_regions.
            # read_loot() tự bake khi gặp loot vàng sự kiện.
            import ocr_regions as _orr
            gold = F._read_autoit_counter(screen, _orr.ENEMY_GOLD, _orr.ENEMY_MODELS['gold'], loot=True)
            elixir = F._read_autoit_counter(screen, _orr.ENEMY_ELIXIR, _orr.ENEMY_MODELS['elixir'], loot=True)
            dark = F._read_autoit_counter(screen, _orr.ENEMY_DARK, _orr.ENEMY_MODELS['dark'], loot=True)
            if gold or elixir or dark:
                if ATTACK_DEBUG:
                    print(f'[VISION] Enemy Loot (AutoIt) G:{gold} E:{elixir} D:{dark}')
                return gold or 0, elixir or 0, dark or 0
        if getattr(F, 'compact_display', False) and F._home_counter_ocr is not None:
            # DigitOCR reads the 860 enemy panel as-is (white or event-yellow digits);
            # the old glyph mask read 97/77/0 instead of 391076/337739/5224.
            gold, elixir, dark = (F._read_compact_home_counter(screen, r) or 0
                                  for r in (gold_r, elixir_r, dark_r))
            if ATTACK_DEBUG:
                print(f'[VISION] Enemy LootG:{gold} E:{elixir} D:{dark}')
            return gold, elixir, dark
        gold_img = crop(screen, gold_r)
        elixir_img = crop(screen, elixir_r)
        dark_img = crop(screen, dark_r)

        def B(crop, yellow=False):
            hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
            if yellow:
                lower = np.array([26, 120, 200])
                upper = np.array([36, 255, 255])
            else:
                lower = np.array([0, 0, 200])
                upper = np.array([180, 60, 255])
            mask = cv2.inRange(hsv, lower, upper)
            mask = cv2.resize(mask, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_LINEAR)
            _, mask = cv2.threshold(mask, 180, 255, cv2.THRESH_BINARY)
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            boxes = []
            for c in contours:
                x, y, w, h = cv2.boundingRect(c)
                if h > 12 and w > 4:
                    boxes.append((x, y, w, h))
            boxes.sort(key=lambda b: b[0])
            if yellow:
                # the number ends at the first wide gap: what follows is the "2x" of the event (digits
                # sit at most 24 px apart in this doubled mask, the "2x" starts 70 px or more later)
                for i in range(1, len(boxes)):
                    if boxes[i][0] - (boxes[i - 1][0] + boxes[i - 1][2]) > 44:
                        boxes = boxes[:i]
                        break
            text = ''
            for x, y, w, h in boxes:
                glyph = mask[y:y + h, x:x + w]
                glyph = cv2.copyMakeBorder(glyph, 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=0)
                text += F._match_loot_digit(glyph)
            return int(text) if text else 0

        # UPDATE (21 Nov, "Loot Available 2x" event): the heading changes and the numbers turn yellow
        # with a cupcake and "2x" after each, so the white-digit reader returned 0/0/0 for every base
        # and the bot skipped them all. When the usual heading is not on screen, read yellow digits;
        # the usual white reading stays as it was, and is the fallback when no yellow digit is found.
        event_look = False
        if F.templates.get('available_loot'):
            event_look = not F.match_template(screen, 'available_loot', fp.ENEMY_LOOT_ANCHOR_THRESHOLD,
                                              region=fp.ENEMY_LOOT_ANCHOR_SEARCH_REGION)
        if event_look:
            gold, elixir, dark = B(gold_img, True), B(elixir_img, True), B(dark_img, True)
            if not (gold or elixir or dark):
                gold, elixir, dark = B(gold_img), B(elixir_img), B(dark_img)
        else:
            gold = B(gold_img)
            elixir = B(elixir_img)
            dark = B(dark_img)
        if ATTACK_DEBUG:
            print(f'[VISION] Enemy LootG:{gold} E:{elixir} D:{dark}')
        return gold, elixir, dark

    def stable_loot_read(E):
        loot = E.detect_loot()
        if not loot:
            return None
        gold, elixir, dark = loot
        if not (0 <= gold <= 15000000):
            gold = 0
        if not (0 <= elixir <= 15000000):
            elixir = 0
        if not (0 <= dark <= 1000000):
            dark = 0
        return gold, elixir, dark

    # Storage-bar colour samples (BGR) used to measure how full each resource bar is.
    _LOOT_BAR_COLORS = {
        'gold': [np.array([13, 192, 231], dtype=np.int16), np.array([101, 217, 242], dtype=np.int16)],
        'elixir': [np.array([192, 39, 192], dtype=np.int16), np.array([217, 118, 217], dtype=np.int16)],
        'dark': [np.array([51, 13, 39], dtype=np.int16), np.array([126, 101, 118], dtype=np.int16)],
    }
    _LOOT_BAR_TOLERANCE = 16

    def get_loot_bar_fill_ratios(A, screen=None):
        """Tỉ lệ đầy của thanh vàng / elixir / dark, 0.0..1.0.

        Thanh nằm trong HUD góc trên-phải, và HUD DỊCH SANG TRÁI khi menu Build mở
        (đo được: vàng x 202..847 lúc đóng, 299..491 lúc mở với nền lấp đầy). Vì vậy
        toạ độ cố định trong fixed_points chỉ đúng khi menu đóng, và bot hay đọc lúc
        menu mở -> luôn ra 0.0. Ở đây tự dò dải thanh theo màu rồi mới đo tỉ lệ.
        """
        img = screen
        if img is None:
            img = A.grab()
        if img is None or img.size == 0:
            return {n: 0.0 for n in ('gold', 'elixir', 'dark')}

        ratios = {}
        for name in ('gold', 'elixir', 'dark'):
            ratios[name] = A._bar_fill_ratio(img, A._LOOT_BAR_COLORS[name], A._LOOT_BAR_TOLERANCE)
        return ratios

    def _bar_fill_ratio(A, img, colors, tolerance):
        """Phần trăm đã đầy của một thanh tài nguyên trong HUD.

        Đoạn đặc màu = phần đã đầy. Chiều rộng toàn thanh lấy theo khoảng cách từ đầu
        đoạn màu tới mép trái của khung số tài nguyên bên phải (số đó luôn dán sát thanh),
        trừ phần đệm của khung. Dò "rãnh tối" không dùng được vì thanh gần đầy thì không
        còn rãnh, và bản đồ phía dưới cũng đầy pixel cùng màu.
        """
        top = img[0:100, :].astype(np.int16)
        mask = np.zeros(top.shape[:2], dtype=bool)
        for color in colors:
            mask |= np.all(np.abs(top - color) <= tolerance, axis=2)

        rows = mask.sum(axis=1)
        band = [y for y, n in enumerate(rows) if n >= 40]
        if not band:
            return 0.0
        groups, cur = [], [band[0]]
        for y in band[1:]:
            if y - cur[-1] <= 2:
                cur.append(y)
            else:
                groups.append(cur)
                cur = [y]
        groups.append(cur)
        rows_sel = max(groups, key=len)

        mid = rows_sel[len(rows_sel) // 2]
        xs = np.nonzero(mask[mid])[0]
        if xs.size == 0:
            return 0.0
        x_start = int(xs.min())
        x_fill_end = int(xs.max())

        # The bar's own frame ends where the dark rounded border of the HUD pill starts:
        # scan right for the first run of near-black (>8 px) after the fill.
        row = top[mid]
        luma = (row[:, 2] + 2 * row[:, 1] + row[:, 0]) >> 2
        x = x_fill_end + 1
        dark_run = 0
        x_bar_end = x_fill_end
        while x < luma.size:
            if luma[x] < 70:
                dark_run += 1
                if dark_run >= 8:
                    x_bar_end = x - dark_run
                    break
            else:
                dark_run = 0
                x_bar_end = x
            x += 1

        total = x_bar_end - x_start
        if total <= 0:
            return 0.0
        return float(min(1.0, (x_fill_end - x_start + 1) / total))

    _LOOT_BAR_THRESHOLD = 1.0

    def is_on_builder_base(A, screen=None):
        """Đang ở làng phụ không — pixel màu 844,65 như MyBot IsMainPageBuilderBase.

        Rẻ hơn template matching: 1 lần đọc pixel thay vì crop + correlate.
        Entry lấy từ ScreenCoordinates.au3:24 ($aIsOnBuilderBase).
        """
        img = screen if screen is not None else A.grab()
        if img is None:
            return False
        try:
            import storage_checks
            return storage_checks.is_on_builder_base(img)
        except Exception:
            return False

    def read_bb_report(A, screen=None):
        """Đọc tài nguyên làng phụ — BuilderBaseReport.au3:37-41."""
        img = screen if screen is not None else A.grab()
        if img is None:
            return None
        try:
            import builder_base
            return builder_base.read_report(A, img)
        except Exception:
            return None

    def read_builders(A, screen=None, builder_base=False):
        """Đọc số thợ xây free/total — getBuilderCount.au3:17.

        Trả về (free, total) hoặc None. Dùng nguyên cách AutoIt: thử nhiều độ
        lệch dọc và nhiều model, lấy kết quả hợp lệ đầu tiên.
        """
        img = screen if screen is not None else A.grab()
        if img is None:
            return None
        try:
            import ocr_regions as _orr
            return _orr.read_builders(A._autoit_ocr, img, builder_base=builder_base)
        except Exception:
            return None

    def read_lab_builder(A, screen=None, raw_count=False):
        """Đọc bộ đếm lab — getLabBuilderCount (getBuilderCount.au3:89)."""
        img = screen if screen is not None else A.grab()
        if img is None:
            return None
        try:
            import ocr_regions as _orr
            return _orr.read_lab_builder(A._autoit_ocr, img, raw_count=raw_count)
        except Exception:
            return None

    def read_troop_quantity(A, x, y, screen=None, spell=False):
        """Đọc số lượng lính/khí tại (x, y) — getBarracksNewTroopQuantity."""
        img = screen if screen is not None else A.grab()
        if img is None:
            return None
        try:
            import ocr_regions as _orr
            return _orr.read_troop_quantity(A._autoit_ocr, img, x, y, spell=spell)
        except Exception:
            return None

    def read_capacity(A, box, kind='camps', screen=None):
        """Đọc sức chứa camp/spell/siege/CC — getArmyCampCap và họ."""
        img = screen if screen is not None else A.grab()
        if img is None:
            return None
        try:
            import ocr_regions as _orr
            return _orr.read_capacity(A._autoit_ocr, img, box, kind=kind)
        except Exception:
            return None

    def is_loot_full(A, screen=None):
        """Kho đầy chưa — dùng cách AutoIt (2 pixel kiểm) là chính.

        MyBot isGoldFull/isElixirFull/isDarkElixirFull kiểm 2 pixel: một sáng ở
        đỉnh thanh, một tối ở vạch giới hạn. Chính xác hơn đo tỉ lệ thanh, vốn
        sai khi có shield/hiệu ứng/màu sự kiện. Fallback về đo tỉ lệ chỉ khi
        các entry pixel_checks không có trong bảng.

        Cờ sticky được giữ trên Vision để không nhảy trạng thái khi thanh dao
        động quanh vạch — cần cho SWITCH_ON_LOOT_FULL và multi-village.
        """
        img = screen if screen is not None else A.grab()
        if img is None:
            return {k: False for k in ('gold', 'elixir', 'dark')}

        state = getattr(A, '_storage_state', None)
        if state is None:
            try:
                import storage_checks
                state = storage_checks.StorageState()
                resume = getattr(A, '_loot_resume_thresholds', None)
                if resume:
                    state.set_resume(*resume)
                A._storage_state = state
            except Exception:
                state = None

        if state is not None:
            try:
                values = A.read_loot(img)
                gold, elixir, dark = values if values else (None, None, None)
                return state.all_full(img, gold=gold, elixir=elixir, dark=dark)
            except Exception:
                pass

        # Fallback: đo tỉ lệ thanh như bản cũ
        ratios = A.get_loot_bar_fill_ratios(img)
        return {k: v >= A._LOOT_BAR_THRESHOLD for k, v in ratios.items()}

    def read_builders_free(I, screen=None, region=None):
        """Read the 'free/total' builder counter; returns the number left of the slash glyph.

        The tab pill ("0/5") is read with the AutoIt profile coc-upgrademenu-count, the same
        one MyBot uses (getOcrAndCapture("coc-upgrademenu-count", ...)). The old glyph-split
        path read a correct "0/5" as 4 because the digit set does not match this font.
        """
        img = screen
        if img is None:
            img = I.grab()
        x1, y1, x2, y2 = region or fp.HOME_BUILDER_COUNT_REGION
        roi = img[y1:y2, x1:x2]
        if roi.size == 0:
            return None

        ocr = getattr(I, '_autoit_ocr', None)
        if ocr is not None:
            for dy in (0, -1, 1, -2, 2):
                band = img[max(0, y1 + dy):y2 + dy, x1:x2]
                if band.size == 0:
                    continue
                text = ocr.read(band, 'coc-upgrademenu-count')
                m = re.search(r'(\d)\s*#\s*(\d)', text.replace(' ', ''))
                if not m:
                    m = re.search(r'(\d)#(\d)', text.replace(' ', ''))
                if m:
                    free, total = int(m.group(1)), int(m.group(2))
                    if 0 <= free <= total and total > 0:
                        return free
            return None

        mask = cv2.inRange(cv2.cvtColor(roi, cv2.COLOR_BGR2HSV), np.array([0, 0, 220]), np.array([180, 30, 255]))
        contours, _hier = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        boxes = []
        for c in contours:
            x, y, w, h = cv2.boundingRect(c)
            if 6 < h <= 30 and w > 2:
                boxes.append((x, y, w, h, float((mask[y:y + h, x:x + w] > 0).mean())))
        boxes.sort(key=lambda b: b[0])
        if len(boxes) < 3:
            return None
        slash_idx = min(range(len(boxes)), key=lambda i: boxes[i][4])   # lowest fill ratio = '/' glyph
        if region is not None:
            # Build tab counters fit one digit on either side of the slash.
            if len(boxes) != 3 or slash_idx != 1:
                return None
            digits = []
            for x, y, w, h, _fill in (boxes[0], boxes[2]):
                glyph = cv2.copyMakeBorder(mask[y:y + h, x:x + w], 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=0)
                digits.append(I.match_digit_battle(glyph))
            if all(digits):
                free, total = map(int, digits)
                if 0 <= free <= total and total > 0:
                    return free
            return None
        text = ''
        for idx, (x, y, w, h, _fill) in enumerate(boxes):
            if idx >= slash_idx:
                break
            glyph = cv2.copyMakeBorder(mask[y:y + h, x:x + w], 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=0)
            text += I.match_digit_battle(glyph) or ''
        return int(text) if text else None

    def find_treasure_hunt(B):
        screen = B.grab()
        gray = cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY)
        tpl = B.templates.get('treasure_hunt')
        if not tpl:              # template not cut yet (e.g. an 860x732 set during migration)
            return None
        res = cv2.matchTemplate(gray, tpl['img'], cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)
        if VISION_DEBUG:
            print(f'[VISION] Treasure hunt score: {max_val:.3f}')
        if max_val >= 0.85:
            return max_loc[0] + tpl['w'] // 2, max_loc[1] + tpl['h'] // 2
        return None

    def find_treasure_chest(B):
        screen = B.grab()
        gray = cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY)
        tpl = B.templates.get('treasure_chest')
        if not tpl:              # template not cut yet (e.g. an 860x732 set during migration)
            return None
        res = cv2.matchTemplate(gray, tpl['img'], cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)
        if VISION_DEBUG:
            print(f'[VISION] Treasure chest score: {max_val:.3f}')
        if max_val >= 0.85:
            return max_loc[0] + tpl['w'] // 2, max_loc[1] + tpl['h'] // 2
        return None

    def read_battle_end_loot(M, debug=False):
        """Battle-end loot, read once the result screen has stopped changing.

        FIX: the bonus numbers appear one after another (gold, then elixir, then dark elixir). Reading
        the screen once, the moment the battle ended, missed some or all of them on about every
        third attack, so the loot totals were too low (found by smart/ledger.py: loot won did not
        equal loot offered + bonus; the saved screen showed the full bonus). Read until two reads
        0.6 s apart agree, at most 6 times."""
        last = M._read_battle_end_loot_once(debug)
        for _ in range(5):
            time.sleep(0.6)
            now = M._read_battle_end_loot_once(debug)
            if now == last:
                break
            last = now
        return last

    def _read_battle_end_loot_once(M, debug=False):
        """One read of the battle-end screen: sum of 'top' and 'bottom' rows per resource."""
        screen = M.grab()
        gold_top = crop(screen, fp.BATTLE_GOLD_TOP_REGION)
        elixir_top = crop(screen, fp.BATTLE_ELIXIR_TOP_REGION)
        dark_top = crop(screen, fp.BATTLE_DARK_TOP_REGION)
        gold_bot = crop(screen, fp.BATTLE_GOLD_BOTTOM_REGION)
        elixir_bot = crop(screen, fp.BATTLE_ELIXIR_BOTTOM_REGION)
        dark_bot = crop(screen, fp.BATTLE_DARK_BOTTOM_REGION)

        def B(img, name):
            label = name
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            _, mask = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY)
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            boxes = []
            for c in contours:
                x, y, w, h = cv2.boundingRect(c)
                if h > 8 and w > 4:
                    boxes.append((x, y, w, h))
            boxes.sort(key=lambda b: b[0])
            text = ''
            if ATTACK_DEBUG:
                vis = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)
            for i, (x, y, w, h) in enumerate(boxes):
                glyph = mask[y:y + h, x:x + w]
                glyph = cv2.copyMakeBorder(glyph, 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=0)
                digit = M.match_digit_battle(glyph)
                text += digit
                if ATTACK_DEBUG:
                    cv2.rectangle(vis, (x, y), (x + w, y + h), (0, 255, 0), 1)
                    cv2.putText(vis, digit, (x, y - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 255), 1)
                    cv2.imwrite(f'debug_digit_{label}_{i}.png', glyph)
                    print(f"[DIGIT {label}] box={(x, y, w, h)}'{digit}'")
            if ATTACK_DEBUG:
                ts = int(time.time() * 1000)
                cv2.imwrite(f'debug_battle_mask_{label}_{ts}.png', mask)
                cv2.imwrite(f'debug_battle_boxes_{label}_{ts}.png', vis)
                cv2.imwrite(f'debug_battle_crop_{label}_{ts}.png', img)
                print(f'[BATTLE DIGITS {label}]', text)
            return int(text) if text else 0

        g_top = B(gold_top, 'gold_top')
        g_bot = B(gold_bot, 'gold_bot')
        e_top = B(elixir_top, 'elixir_top')
        e_bot = B(elixir_bot, 'elixir_bot')
        d_top = B(dark_top, 'dark_top')
        d_bot = B(dark_bot, 'dark_bot')
        gold = g_top + g_bot
        elixir = e_top + e_bot
        dark = d_top + d_bot
        if ATTACK_DEBUG:
            print('[BATTLE LOOT DEBUG]')
            print(f'   GOLD   top={g_top}   bot={g_bot}   total={gold}')
            print(f'   ELIXIR top={e_top} bot={e_bot} total={elixir}')
            print(f'   DARK   top={d_top}   bot={d_bot}   total={dark}')
        return gold, elixir, dark

    def detect_battle_end_stars(G, debug=False):
        """Count lit stars on the result screen.

        1600x900: mean grey brightness > 150 in a 40x40 patch around each star point.
        860x732: the three star slots are big and sit on a dark green panel, so a star is
        counted when >=12% of the 36x36 patch is near-white (>190). An unlit slot stays
        below 175, so this does not fire on the empty sockets (measured 02/12/2026).
        """
        screen = G.grab()
        points = fp.BATTLE_STAR_POINTS
        stars = 0
        for x, y in points:
            if getattr(G, 'compact_display', False):
                patch = screen[max(0, y - 18):y + 18, max(0, x - 18):x + 18]
                if patch.size == 0:
                    continue
                gray = cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY)
                bright = float(np.mean(gray > 190))
                if ATTACK_DEBUG or debug:
                    print('[STAR DEBUG] bright ratio:', round(bright, 3))
                if bright > 0.12:
                    stars += 1
                continue
            patch = screen[y - 20:y + 20, x - 20:x + 20]
            if patch.size == 0:
                continue
            gray = cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY)
            brightness = float(np.mean(gray))
            if ATTACK_DEBUG:
                print('[STAR DEBUG] brightness:', brightness)
                cv2.imwrite(f'debug_star_{x}_{y}.png', gray)
            if brightness > 150:
                stars += 1
        return stars

    def match_template(E, screen, template_key, threshold=0.85, region=None):
        box = region
        img = screen
        key = template_key
        tpl = E.templates.get(key)
        if not tpl:
            tpl = E.cc_request_templates.get(key)
        if not tpl:
            return None
        if box is not None:
            x1, y1, x2, y2 = box
            roi = img[y1:y2, x1:x2]
            offset = (x1, y1)
        else:
            roi = img
            offset = (0, 0)
        if roi is None or roi.size == 0:
            # An out-of-frame region (e.g. a 1600x900 region on a smaller screen) must mean
            # "no match", never an OpenCV assertion crash.
            if VISION_DEBUG:
                print(f'[VISION] {key} skipped: empty region {box} for image '
                      f'{(img.shape[1], img.shape[0]) if img is not None else None}')
            return None
        roi_gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        if len(tpl['img'].shape) == 3:
            tpl_gray = cv2.cvtColor(tpl['img'], cv2.COLOR_BGR2GRAY)
        else:
            tpl_gray = tpl['img']
        ih, iw = roi_gray.shape[:2]
        th, tw = tpl_gray.shape[:2]
        if ih < th or iw < tw:
            if VISION_DEBUG:
                print(f'[VISION] {key} skipped: image {iw}x{ih} smaller than template {tw}x{th}')
            return None
        res = cv2.matchTemplate(roi_gray, tpl_gray, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)
        if max_val < threshold:
            return None
        cx = max_loc[0] + tpl['w'] // 2 + offset[0]
        cy = max_loc[1] + tpl['h'] // 2 + offset[1]
        if VISION_DEBUG:
            print(f'[VISION] {key} match {max_val:.2f} at {(cx, cy)}')
        return cx, cy

    def collect_collectors(B, region=None, threshold=0.85):
        box = region
        screen = B.grab()
        if screen is None:
            return {}
        if box is None:
            box = fp.COLLECTOR_SEARCH_REGION
        found = {}
        for key in ('gold_collector',):
            pos = B.match_template(screen, key, threshold=threshold, region=box)
            if pos:
                found[key] = pos
        return found

    def _troop_count_box_from_x(I, img, tab_pos, x_off, y_off, box_w, box_h):
        """Locate the "x" glyph on the card and read the digits right after it (MyBot's way).

        GetAttackBar.au3 finds the AmountX picture on the bar and takes that Y as the row of the
        number, instead of trusting a fixed offset from the card centre. The event cards are
        laid out differently (the number sits lower and in the middle), so the fixed offset cut
        the digits in half and OCR returned nothing - a 30-stack was then deployed as 4.
        Returns (x1, y1, x2, y2) or None.
        """
        tpl = I.templates.get('amount_x')
        if not tpl:
            return None
        th, tw = tpl['img'].shape[:2]
        # search a narrow band around the card so another card's "x" is never picked
        sx1 = max(int(tab_pos[0] - 40), 0)
        sx2 = min(int(tab_pos[0] + 60), img.shape[1])
        sy1 = max(int(tab_pos[1] - 70), 0)
        sy2 = min(int(tab_pos[1] + 10), img.shape[0])
        if sx1 >= sx2 or sy1 >= sy2:
            return None
        roi = img[sy1:sy2, sx1:sx2]
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY) if roi.ndim == 3 else roi
        tpl_gray = tpl['img']
        if tpl_gray.ndim == 3:
            tpl_gray = cv2.cvtColor(tpl_gray, cv2.COLOR_BGR2GRAY)
        if gray.shape[0] < th or gray.shape[1] < tw:
            return None
        res = cv2.matchTemplate(gray, tpl_gray, cv2.TM_CCOEFF_NORMED)
        _mn, score, _ml, loc = cv2.minMaxLoc(res)
        if score < AMOUNT_X_THRESHOLD:
            return None
        # digits start 6 px right of the "x" and 6 px up (measured on a live 860 card)
        x1 = sx1 + loc[0] + 6
        y1 = sy1 + loc[1] - 6
        return (max(x1, 0), max(y1, 0), min(x1 + box_w, img.shape[1]), min(y1 + box_h, img.shape[0]))

    def read_troop_count(I, tab_pos, screen=None, debug=False):
        """Đọc 'xN' trên thanh lính — dùng OCR glyph AutoIt như MyBot.

        MyBot (GetAttackBar.au3:167-168) đọc số lượng bằng:
            getTroopCountSmall(ocrX, ocrY)                       -> model "coc-t-s"
            nếu = 0: getTroopCountBig(ocrX, ocrY - 2)            -> model "coc-t-b"

        Trước đây Python dùng HSV mask + findContours + matchTemplate
        (TM_CCOEFF_NORMED) nên đọc sai số lượng. Nay chuyển sang glyph thưa
        của AutoIt: so luma tuyệt đối, không cần mask màu, không cần template
        ảnh — đúng thuật toán đã được cộng đồng MyBot hiệu chỉnh nhiều năm.

        tab_pos: (x, y) tâm tile trên attack bar (từ vision.tab_matches).
        Trả về int hoặc None.
        """
        img = screen
        if img is None:
            img = I.grab()
        ocr = getattr(I, '_autoit_ocr', None)
        if img is None or ocr is None:
            return None

        tab_x, tab_y = tab_pos
        if I.use_smallest_troop_bar_size:
            x_off = fp.TROOP_COUNT_X_OFFSET_SMALL
            y_off = fp.TROOP_COUNT_Y_OFFSET_SMALL
            box_w = fp.TROOP_COUNT_BOX_WIDTH_SMALL
            box_h = fp.TROOP_COUNT_BOX_HEIGHT_SMALL
        else:
            x_off = fp.TROOP_COUNT_X_OFFSET
            y_off = fp.TROOP_COUNT_Y_OFFSET
            box_w = fp.TROOP_COUNT_BOX_WIDTH
            box_h = fp.TROOP_COUNT_BOX_HEIGHT

        # Boxes to try: the one anchored on the "x" glyph first (works for event cards too),
        # then the old fixed offset so a missing template cannot regress normal cards.
        boxes = []
        anchored = I._troop_count_box_from_x(img, tab_pos, x_off, y_off, box_w, box_h)
        if anchored is not None:
            boxes.append(anchored)
        cx = tab_x + x_off
        fx1 = max(int(cx - box_w // 2), 0)
        fx2 = min(int(cx + box_w // 2), img.shape[1])
        fy2 = min(int(tab_y - y_off), img.shape[0])
        fy1 = max(int(fy2 - box_h), 0)
        if fx1 < fx2 and fy1 < fy2:
            boxes.append((fx1, fy1, fx2, fy2))

        for x1, y1, x2, y2 in boxes:
            # getTroopCountSmall -> model coc-t-s (getOcr.au3:245, 57x16)
            text = ocr.read(img[y1:y2, x1:x2], fp.TROOP_COUNT_MODEL_SMALL, remove_space=True)
            value = _digits_to_int(text)
            if value:
                return value

            # getTroopCountBig -> model coc-t-b, lệch lên 2px (getOcr.au3:249, 55x17)
            y1b = max(y1 - 2, 0)
            y2b = max(y2 - 2, y1b + 1)
            if y1b < y2b:
                text = ocr.read(img[y1b:y2b, x1:x2], fp.TROOP_COUNT_MODEL_BIG, remove_space=True)
                value = _digits_to_int(text)
                if value:
                    return value

        if ATTACK_DEBUG:
            print(f'[TROOP COUNT] no glyph match at ({tab_x},{tab_y})')
        return None

    def match_digit_battle(E, roi):
        glyph = roi
        best_digit = None
        best_score = 0
        # 860 digits are ~8x11 px. Blowing both up to 30x40 blurred them into each other, so
        # "3" scored 0.255 and lost to "1" (0.618). Match at the glyph's own size instead.
        samples_map = E.DIGIT_BATTLE or E.DIGIT_UI
        for digit, samples in samples_map.items():
            if digit not in '0123456789':
                continue
            for sample in samples:
                tpl = cv2.resize(sample, glyph.shape[::-1], interpolation=cv2.INTER_AREA)
                score = cv2.matchTemplate(glyph, tpl, cv2.TM_CCOEFF_NORMED).max()
                if score > best_score:
                    best_score = score
                    best_digit = digit
        if best_score > 0.40:
            return best_digit
        return ''

    def match_digit(F, roi):
        glyph = roi
        glyph = cv2.resize(glyph, (30, 40), interpolation=cv2.INTER_LINEAR)
        best_digit = None
        best_score = 0
        # 860 digits are 14-22 px tall; the old 35 px floor was for 1600 captures.
        min_height = 8
        for digit, samples in F.DIGIT_UI.items():
            if digit not in '0123456789':          # ignore x / icon crops stored in digits/ui
                continue
            for sample in samples:
                if sample.shape[0] < min_height:
                    continue
                tpl = cv2.resize(sample, glyph.shape[::-1], interpolation=cv2.INTER_LINEAR)
                res = cv2.matchTemplate(glyph, tpl, cv2.TM_CCOEFF_NORMED)
                score = res.max()
                if score > best_score:
                    best_score = score
                    best_digit = digit
        if best_score > 0.55:
            return best_digit
        return ''

    # ------------------------------------------------------------------ clan castle / misc

    def find_request_available(D, debug=False):
        screen = D.grab()
        gray = cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY)
        for key in ('cc_cake', 'request_available'):
            tpl = D.templates.get(key)
            if not tpl:
                continue
            res = cv2.matchTemplate(gray, tpl['img'], cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(res)
            if max_val < 0.85:
                continue
            x, y = max_loc
            th, tw = tpl['img'].shape[:2]
            patch = screen[y:y + th, x:x + tw]
            if patch.size == 0:
                continue
            if key != 'cc_cake':
                # Greyed-out (disabled) request button has ~no saturation.
                hsv = cv2.cvtColor(patch, cv2.COLOR_BGR2HSV)
                sat = hsv[:, :, 1]
                mean_sat = float(sat.mean())
                if mean_sat < 10:
                    continue
            return x + tw // 2, y + th // 2
        return None

    def find_cg_request_available(D, debug=False):
        screen = D.grab()
        gray = cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY)
        tpl = D.templates.get('request_available')
        if not tpl:
            return None
        res = cv2.matchTemplate(gray, tpl['img'], cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)
        if max_val < 0.85:
            return None
        x, y = max_loc
        th, tw = tpl['img'].shape[:2]
        patch = screen[y:y + th, x:x + tw]
        if patch.size == 0:
            return None
        hsv = cv2.cvtColor(patch, cv2.COLOR_BGR2HSV)
        sat = hsv[:, :, 1]
        mean_sat = float(sat.mean())
        if mean_sat < 10:
            return None
        return x + tw // 2, y + th // 2

    def th_inside_allowed_area(A, x, y):
        return cv2.pointPolygonTest(A.TH_ALLOWED_POLY, (x, y), False) >= 0

    def debug_draw_th_grid(C, screen, th_pos=None):
        pos = th_pos
        img = screen.copy()
        cv2.polylines(img, [C.TH_ALLOWED_POLY], isClosed=True, color=(0, 255, 0), thickness=3)
        if pos:
            cv2.circle(img, pos, 10, (0, 0, 255), -1)
            cv2.putText(img, 'TH', (pos[0] + 10, pos[1]), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        if THZONE_DEBUG:
            ts = int(time.time() * 1000)
            cv2.imwrite(f'debug_th_grid_{ts}.png', img)

    def is_cost_red(D, region, screen=None):
        """True when >5% of the region's pixels are red (cost text shown red = not affordable)."""
        roi = D.capture_region(region) if screen is None else crop(screen, region)
        if roi is None or roi.size == 0:
            return False
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        lower1 = np.array([0, 80, 150])
        upper1 = np.array([10, 255, 255])
        lower2 = np.array([170, 80, 150])
        upper2 = np.array([180, 255, 255])
        mask1 = cv2.inRange(hsv, lower1, upper1)
        mask2 = cv2.inRange(hsv, lower2, upper2)
        mask = cv2.bitwise_or(mask1, mask2)
        red_ratio = np.sum(mask > 0) / mask.size
        return red_ratio > 0.05

    def capture_region(F, region):
        x1, y1, x2, y2 = region
        screen = F.grab()
        x1 = max(0, x1)
        y1 = max(0, y1)
        x2 = min(screen.shape[1], x2)
        y2 = min(screen.shape[0], y2)
        return screen[y1:y2, x1:x2]

    def find_error_dialog(D):
        """Scan templates/errors/error_*.png; return (name, pos) preferring the matching *_button.png."""
        errors_dir = D._template_path('errors')
        if not os.path.exists(errors_dir):
            return None
        screen = D.grab()
        gray = cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY)

        def E(image_path, threshold=0.85):
            tpl = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
            if tpl is None:
                return None
            res = cv2.matchTemplate(gray, tpl, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(res)
            if max_val < threshold:
                return None
            th, tw = tpl.shape[:2]
            return max_loc[0] + tw // 2, max_loc[1] + th // 2

        for fname in os.listdir(errors_dir):
            if not (fname.startswith('error_') and fname.endswith('.png')):
                continue
            if fname.endswith('_button.png'):
                continue
            name = fname.replace('.png', '')
            button_name = f'{name}_button.png'
            dialog_path = os.path.join(errors_dir, fname)
            button_path = os.path.join(errors_dir, button_name)
            dialog_pos = E(dialog_path, 0.85)
            if not dialog_pos:
                continue
            if os.path.exists(button_path):
                button_pos = E(button_path, 0.85)
                if button_pos:
                    return name, button_pos
            return name, dialog_pos
        return None

    def find_upgrade_buttons(E, threshold=0.85):
        screen = E.grab()
        gray = cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY)
        keys = ['wall_chain']
        points = []
        for key in keys:
            tpl = E.templates.get(key)
            if tpl is None:
                print(f'[VISION]Missing template: {key}')
                continue
            tpl_img = tpl['img'] if isinstance(tpl, dict) else tpl
            th, tw = tpl_img.shape[:2]
            res = cv2.matchTemplate(gray, tpl_img, cv2.TM_CCOEFF_NORMED)
            ys, xs = np.where(res >= threshold)
            for x, y in zip(xs, ys):
                cx = x + tw // 2
                cy = y + th // 2
                points.append((cx, cy))
        unique = []
        for cx, cy in points:
            if any(abs(cx - ux) < 25 and abs(cy - uy) < 25 for ux, uy in unique):
                continue
            unique.append((cx, cy))
        unique.sort(key=lambda p: p[0])
        return unique

    def match_two_templates(H, screen, key, threshold=0.85):
        gray = cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY)
        tpl = H.templates.get(key)
        if tpl is None:
            return []
        if isinstance(tpl, dict):
            tpl = tpl['img']
        th, tw = tpl.shape[:2]
        res = cv2.matchTemplate(gray, tpl, cv2.TM_CCOEFF_NORMED)
        loc = np.where(res >= threshold)
        points = []
        for pt in zip(*loc[::-1]):
            points.append((pt[0] + tw // 2, pt[1] + th // 2))
        filtered = []
        for x, y in points:
            keep = True
            for fx, fy in filtered:
                if abs(x - fx) < 40 and abs(y - fy) < 40:
                    keep = False
                    break
            if keep:
                filtered.append((x, y))
        return filtered

    def debug_match_score(B, img, key):
        name = key
        if name not in B.templates:
            print(f'[VISION] Template not loaded: {name}')
            return None
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        tpl_img = B.templates[name]['img']
        res = cv2.matchTemplate(gray, tpl_img, cv2.TM_CCOEFF_NORMED)
        _min_val, max_val, _min_loc, _max_loc = cv2.minMaxLoc(res)
        print(f'[VISION DEBUG] {name} score: {max_val:.4f}')
        return max_val

    # ------------------------------------------------------------------ clan games

    def match_clangames(O, region, templates, threshold=0.85):
        tpl_map = templates
        thr = threshold
        x1, y1, x2, y2 = region
        screen = O.grab()
        roi = screen[y1:y2, x1:x2]
        if roi.size == 0:
            return None, None, 0
        best_score = 0
        best_name = None
        best_loc = None
        best_size = None
        if VISION_DEBUG:
            print(f'[CLAN GAMES DEBUG] Searching {len(tpl_map)} templates with threshold {thr}')
        for name, tpl in tpl_map.items():
            th, tw = tpl['img'].shape[:2]
            if th >= roi.shape[0] or tw >= roi.shape[1]:
                continue
            res = cv2.matchTemplate(roi, tpl['img'], cv2.TM_CCOEFF_NORMED)   # colour (BGR) match
            _, score, _, loc = cv2.minMaxLoc(res)
            if VISION_DEBUG:
                print(f'[CLAN GAMES DEBUG]   {name}: {score:.3f}' + (' ✓' if score >= thr else ''))
            if score > best_score:
                best_score = score
                best_name = name
                best_loc = loc
                best_size = (tw, th)
        if best_score < thr or best_loc is None:
            if VISION_DEBUG:
                print(f'[CLAN GAMES DEBUG] No match above threshold. Best: {best_name} at {best_score:.3f}')
            return None, None, best_score
        cx = x1 + best_loc[0] + best_size[0] // 2
        cy = y1 + best_loc[1] + best_size[1] // 2
        if VISION_DEBUG:
            print(f'[CLAN GAMES] BEST: {best_name} score={best_score:.3f}')
        return best_name, (cx, cy), best_score

    def find_clan_games_start_scaled(E, debug=False):
        dbg = debug
        if dbg:
            print('[CLAN GAMES] Builder swipe down')
        adb.swipe(*fp.BUILDER_SWIPE_UP)
        time.sleep(1.0)
        # FIX: the original only tried scales <= 1.0 and returned the first hit >= 0.75. On MEmu the
        # zoomed-out village renders the Clan Games building ~5-10% larger (clangames_start1 scores
        # 0.75 at 1.0x but 0.92 at 1.05x), so detection flipped between found / "Unable to start".
        # Search slightly larger scales too and keep the best match over all templates and scales.
        scales = [1.0, 1.05, 1.1, 0.95, 0.9, 0.85]
        screen = E.grab()
        gray = cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY)
        best = None  # (score, cx, cy, key, scale)
        for key in ('clangames_start3', 'clangames_start1', 'clangames_start2'):
            tpl = E.templates.get(key)
            if not tpl:
                print(f'[CLAN GAMES] Template {key} missing')
                continue
            for s in scales:
                if dbg:
                    print(f'[CLAN GAMES] Searching {key} at scale {s}')
                scaled = cv2.resize(tpl['img'], None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC)
                th, tw = scaled.shape[:2]
                if th >= gray.shape[0] or tw >= gray.shape[1]:
                    continue
                res = cv2.matchTemplate(gray, scaled, cv2.TM_CCOEFF_NORMED)
                _, score, _, loc = cv2.minMaxLoc(res)
                if dbg:
                    print(f'[CLAN GAMES] {key} scale {s} score {score:.3f}')
                if score >= 0.75 and (best is None or score > best[0]):
                    best = (score, loc[0] + tw // 2, loc[1] + th // 2, key, s)
        if best:
            if dbg:
                print(f'[CLAN GAMES] Found start button via {best[3]} at scale {best[4]} ({best[0]:.3f})')
            return best[1], best[2]
        if dbg:
            print('[CLAN GAMES] Start button not found')
        return None
