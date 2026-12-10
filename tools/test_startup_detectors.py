"""Behavioural tests for the new startup detectors (offline, synthetic frames).

These run the real methods on real numpy frames - no emulator needed.
"""
import sys

sys.path.insert(0, r'F:\ForkCOC\Clashofclans-REKTBOT\source')

import numpy as np

from vision import vision as vision_mod
from emulator import ui2_zoom

PASS, FAIL = [], []


def check(name, cond, detail=''):
    (PASS if cond else FAIL).append(name)
    print(f'{"PASS" if cond else "FAIL"}  {name}' + (f'  [{detail}]' if detail else ''))


# ---------------------------------------------------------------------------
# village_covered: brightness gate, tested without loading 260 templates.
# ---------------------------------------------------------------------------
class FakeVision:
    """Mimics just the three methods village_covered/_marker_lit/is_home_village use."""

    compact_display = True

    def __init__(self, matched, lit):
        self._matched = matched
        self._lit = lit

    def match_template(self, screen, key, threshold=0.85, region=None):
        return (100, 100) if key in self._matched else None

    def _marker_lit(self, screen, key, region, min_ratio=0.8):
        return key in self._lit


village_covered = vision_mod.Vision.village_covered
is_home = vision_mod.Vision.is_home_village

frame = np.zeros((732, 860, 3), np.uint8)

# Two markers match and both are bright -> village ready, not covered.
bright = FakeVision({'attack_button', 'build_button'}, {'attack_button', 'build_button'})
check('village_covered: bright HUD is NOT covered', village_covered(bright, frame) is False)

# Two markers match but both are dimmed -> a menu is on top.
dim = FakeVision({'attack_button', 'build_button'}, set())
check('village_covered: dimmed HUD IS covered', village_covered(dim, frame) is True)

# Only one marker -> not enough evidence for either state.
single = FakeVision({'attack_button'}, set())
check('village_covered: one marker is not enough', village_covered(single, frame) is False)

# Nothing matches -> not the village at all.
nothing = FakeVision(set(), set())
check('village_covered: no markers is not covered', village_covered(nothing, frame) is False)

# is_home_village must stay False for the dimmed case (that is why village_covered exists).
check('is_home_village: dimmed HUD is NOT home',
      is_home(dim, frame) is False,
      'covered village must not report ready')

# Non-compact display must short-circuit.
off = FakeVision({'attack_button', 'build_button'}, set())
off.compact_display = False
check('village_covered: ignored outside compact display', village_covered(off, frame) is False)


# ---------------------------------------------------------------------------
# zoom_out_verified: the contract that matters is (sent, confirmed).
# ---------------------------------------------------------------------------
class ZoomVision:
    compact_display = True

    def __init__(self, sent):
        self.sent = sent


sent_calls = []


def fake_zoom_out(debug=False):
    sent_calls.append(debug)
    return sent_ok[0]


sent_ok = [True]
original = ui2_zoom.zoom_out
ui2_zoom.zoom_out = fake_zoom_out

# Gesture delivered, accept -> confirmed True when a scale within tolerance is measured.
from emulator import zoomnorm
orig_measure = zoomnorm.measure_scale
zoomnorm.measure_scale = lambda v, screen=None: (0.92, 0.92, (400, 400))
sent, confirmed = ui2_zoom.zoom_out_verified(ZoomVision(True))
check('zoom_out_verified: 0.92x (the 860 reference) -> confirmed',
      sent is True and confirmed is True, f'{sent}, {confirmed}')

# Gesture delivered, wrong scale -> must NOT claim confirmation.
zoomnorm.measure_scale = lambda v, screen=None: (0.46, 0.81, (400, 400))
sent, confirmed = ui2_zoom.zoom_out_verified(ZoomVision(True))
check('zoom_out_verified: 0.46x -> NOT confirmed',
      sent is True and confirmed is False, f'{sent}, {confirmed}')

# Gesture delivered, no Town Hall -> must NOT claim confirmation.
zoomnorm.measure_scale = lambda v, screen=None: (None, 0.0, None)
sent, confirmed = ui2_zoom.zoom_out_verified(ZoomVision(True))
check('zoom_out_verified: no Town Hall -> NOT confirmed',
      sent is True and confirmed is False, f'{sent}, {confirmed}')

# Gesture NOT delivered -> (False, False), never a false confirmation.
sent_ok[0] = False
sent, confirmed = ui2_zoom.zoom_out_verified(ZoomVision(False))
check('zoom_out_verified: gesture failed -> (False, False)',
      sent is False and confirmed is False, f'{sent}, {confirmed}')

ui2_zoom.zoom_out = original
zoomnorm.measure_scale = orig_measure


print()
print(f'RESULT: {len(PASS)} passed, {len(FAIL)} failed')
for f in FAIL:
    print('   FAILED:', f)
sys.exit(0 if not FAIL else 1)
