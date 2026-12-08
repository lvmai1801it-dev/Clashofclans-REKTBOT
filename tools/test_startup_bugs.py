"""Regression tests for the three remaining startup bugs (real functions, stubbed I/O).

All target functions are imported from source/main.py and called for real; only ADB, Vision
frames and the clock are simulated. Nothing is asserted by grepping the source.

  1. _check_compact_display -> (ready, reason)
  2. _confirm_profile_ready shared by both profile-switch paths
  3. _ensure_mode_screen keeps BB_ONLY on the Builder Base

Run:  .venv\\Scripts\\python.exe tools/test_startup_bugs.py
"""
import sys
import types

sys.path.insert(0, r'F:\ForkCOC\Clashofclans-REKTBOT\source')

import numpy as np

PASS, FAIL = [], []


def check(name, cond, detail=''):
    (PASS if cond else FAIL).append(name)
    print(f'{"PASS" if cond else "FAIL"}  {name}' + (f'  [{detail}]' if detail else ''))


FRAME = np.zeros((732, 860, 3), np.uint8)


# ===========================================================================
# Bug 1 / bug 3 preflight: _check_compact_display
# ===========================================================================
import main as bot


class ScriptedVision:
    """Returns a scripted sequence of screen states, then repeats the last one."""

    compact_display = True
    templates = {}
    template_dir = 'stub'

    def __init__(self, states):
        self.states = list(states)
        self.calls = 0
        self.cur = self.states[0]
        self.loot_n = 0

    def grab(self):
        # Hold one state for the whole loop iteration: _state() is consulted several times.
        self.cur = self.states[min(self.calls, len(self.states) - 1)]
        self.calls += 1
        return FRAME

    def _state(self):
        return self.cur

    # -- screen predicates -------------------------------------------------
    def is_home_village(self, screen=None):
        return self._state().startswith('home')

    def is_on_builder_base(self, screen=None):
        return self._state() == 'bb'

    def village_covered(self, screen=None):
        return False

    def read_loot(self, screen=None):
        state = self._state()
        if state == 'home_none':
            return None, None, None
        if state == 'home_zero':
            return 0, 0, 0
        if state == 'home_ok':
            return 5_000_000, 6_000_000, 100_000
        if state == 'home_ok_nodark':
            return 5_000_000, 6_000_000, None
        if state == 'home_drift':
            # Different every read: never settles, so the loop keeps waiting.
            self.loot_n += 1
            return 5_000_000 + self.loot_n, 6_000_000, 100_000
        return None, None, None

    def match_template(self, screen, key, threshold=0.85, region=None):
        if self._state() == 'battle_menu' and key == 'attack_screen_confirm':
            return (600, 120)
        return None

    def match_template_region(self, *a, **k):
        return None


class StubActions:
    def is_home_menu_open(self, frame):
        return False

    def village_buttons_hidden(self, vision, frame):
        return False

    def looks_like_snack_table(self, frame):
        return False

    def find_streak_reward_chest(self, vision, frame):
        return None

    def resolve_reward_scene(self, *a, **k):
        return None

    def close_home_menu(self, *a, **k):
        return None


class StubADB:
    def __init__(self):
        self.taps = []
        self.backs = 0

    def is_app_in_foreground(self, pkg):
        return True

    def launch_app(self, pkg):
        pass

    def tap_raw(self, *a):
        self.taps.append(a)

    def back(self):
        self.backs += 1


# Patch the module globals the function reads, and the clock so the 3 s deadline expires fast.
bot.actions = StubActions()
bot.adb = StubADB()

_real_monotonic = bot.time.monotonic


class VirtualClock:
    """Time advances only when the code sleeps, like a real loop that sleeps between polls.

    monotonic() is a pure read, so a branch that checks the clock several times per iteration
    does not fast-forward past its own deadline (that bug hid case 1c in an earlier version).
    """

    def __init__(self):
        self.t = 0.0
        self.sleeps = 0

    def monotonic(self):
        return self.t

    def sleep(self, seconds):
        self.sleeps += 1
        self.t += max(float(seconds), 0.0)

    def strftime(self, fmt):
        return 'stub'

    def time(self):
        return self.t


def install_clock():
    clock = VirtualClock()
    bot.time = clock
    return clock


def run_preflight(states):
    install_clock()
    v = ScriptedVision(states)
    return bot._check_compact_display(v)


class DriftThenGone:
    """Seen home for N frames with counters that never settle, then the HUD goes away."""

    compact_display = True
    templates = {}
    template_dir = 'stub'

    def __init__(self, home_frames=40):
        self.home_frames = home_frames
        self.n = 0
        self.loot_n = 0

    def grab(self):
        self.n += 1
        return FRAME

    def is_home_village(self, screen=None):
        return self.n <= self.home_frames

    def is_on_builder_base(self, screen=None):
        return False

    def village_covered(self, screen=None):
        return False

    def read_loot(self, screen=None):
        if self.n > self.home_frames:
            return None, None, None
        self.loot_n += 1
        return 5_000_000 + self.loot_n, 6_000_000, 100_000

    def match_template(self, screen, key, threshold=0.85, region=None):
        return None

    def match_template_region(self, *a, **k):
        return None


print('=' * 78)
print('BUG 1  preflight READY only when the counters really settled')
print('=' * 78)

ready, reason = run_preflight(['home_ok'])
check('1a home stable, two equal valid reads -> READY', ready is True and reason == 'ready',
      f'{ready}, {reason}')

ready, reason = run_preflight(['home_none'])
check('1b home seen, OCR never returns numbers -> NOT ready',
      ready is False and reason == 'counters', f'{ready}, {reason}')

# Seen home, then the HUD goes away while the counters are still unsettled: the old "home seen"
# must not survive, and the reported reason must name that case rather than "ready".
# Two home frames (unsatisfiable counters) then nothing, all inside the 3 s settle budget.
install_clock()
ready, reason = bot._check_compact_display(DriftThenGone(home_frames=2))
check('1c HUD disappears before settling -> NOT ready, reason lost_home',
      ready is False and reason == 'lost_home', f'{ready}, {reason}')

# Gold 0 on a real village is a legitimate balance, not "unreadable".
ready, reason = run_preflight(['home_zero'])
check('1d gold/elixir 0 and stable -> still READY', ready is True and reason == 'ready',
      f'{ready}, {reason}')

ready, reason = run_preflight(['home_ok_nodark'])
check('1e village without Dark Elixir (dark None) -> READY', ready is True and reason == 'ready',
      f'{ready}, {reason}')

ready, reason = run_preflight(['battle_menu'])
check('1f Battle menu open -> NOT ready, reason battle_menu',
      ready is False and reason == 'battle_menu', f'{ready}, {reason}')

ready, reason = run_preflight(['bb'])
check('1g Builder Base at preflight -> NOT home-ready, reason builder_base',
      ready is False and reason == 'builder_base', f'{ready}, {reason}')


# ===========================================================================
# Bug 2: _confirm_profile_ready
# ===========================================================================
print()
print('=' * 78)
print('BUG 2  post-switch confirmation uses the NEW account only')
print('=' * 78)

install_clock()


class ProfileVision:
    """Frames belong to a named profile; loot depends on the profile, not on which one we expect."""

    def __init__(self, frames):
        self.frames = frames            # list of profile names, one per grab
        self.n = 0
        self._current = None

    def grab(self):
        i = min(self.n, len(self.frames) - 1)
        self.n += 1
        self._current = self.frames[i]
        return FRAME if self._current else None

    def is_home_village(self, screen=None):
        return self._current is not None

    def is_on_builder_base(self, screen=None):
        return False

    def read_loot(self, screen=None):
        return {'A': (1_000, 2_000, 30), 'B': (9_000, 8_000, 70)}.get(self._current,
                                                                     (None, None, None))

    def read_builders_free(self, screen=None):
        return {'A': 4, 'B': 1}.get(self._current)


# a) Start on B: two agreeing frames show B -> all values from B, including builders.
pv = ProfileVision(['B', 'B', 'B'])
res = bot._confirm_profile_ready(pv, timeout=8)
check('2a start on B uses B loot and builders',
      res['status'] == 'ready' and (res['gold'], res['elixir'], res['dark'], res['builders'])
      == (9_000, 8_000, 70, 1), str(res))

# b) Switch succeeded, but the new village never appears -> no READY, no stale A data.
pv = ProfileVision([None, None, None, None])
res = bot._confirm_profile_ready(pv, timeout=2)
check('2b switch ok but village missing -> no ready, no counters',
      res['status'] != 'ready' and res['gold'] is None and res['builders'] is None, str(res))

# c) Village visible but OCR returns None -> no READY and no stale numbers.
class NoCounterVision(ProfileVision):
    def read_loot(self, screen=None):
        return None, None, None

pv = NoCounterVision(['B', 'B', 'B'])
res = bot._confirm_profile_ready(pv, timeout=2)
check('2c village visible, OCR unreadable -> no ready', res['status'] == 'no_counters', str(res))

# c2) A single frame is not enough: the HUD must be stable across two reads.
class OneShotVision:
    """First frame home+readable, then gone: the old account's HUD disappearing mid-reload."""

    def __init__(self):
        self.n = 0

    def grab(self):
        self.n += 1
        return FRAME

    def is_home_village(self, screen=None):
        return self.n <= 1

    def is_on_builder_base(self, screen=None):
        return False

    def read_loot(self, screen=None):
        return 5_000, 6_000, 70

    def read_builders_free(self, screen=None):
        return 2

pv = OneShotVision()
res = bot._confirm_profile_ready(pv, timeout=3)
check('2c2 one home frame then gone -> NOT ready', res['status'] != 'ready', str(res))

# d) Periodic switch: frames start on A, then land on B. Values must come from B only.
class SwitchVision:
    """A's frame is a village too, so a naive reader would return A's numbers on the first pass."""

    def __init__(self, sequence):
        self.sequence = sequence
        self.n = 0
        self.cur = sequence[0]

    def grab(self):
        self.cur = self.sequence[min(self.n, len(self.sequence) - 1)]
        self.n += 1
        return FRAME

    def is_home_village(self, screen=None):
        return True

    def is_on_builder_base(self, screen=None):
        return False

    def read_loot(self, screen=None):
        return {'A': (1_000, 2_000, 30), 'B': (9_000, 8_000, 70)}[self.cur]

    def read_builders_free(self, screen=None):
        return {'A': 4, 'B': 1}[self.cur]


# Starts on A (old account) for one frame, then B: only A,B,B... can satisfy "two equal reads".
pv = SwitchVision(['A', 'B', 'B', 'B'])
res = bot._confirm_profile_ready(pv, timeout=8)
check('2d values come from the account the switch landed on',
      (res['gold'], res['elixir'], res['dark'], res['builders']) == (9_000, 8_000, 70, 1),
      str(res))

# Negative control: the frame never changes to B, so the reader reports A exactly as seen
# rather than inventing B's numbers.
pv = SwitchVision(['A', 'A'])
res = bot._confirm_profile_ready(pv, timeout=2)
check('2d-control a stale frame is reported as read, never rewritten as B',
      (res['gold'], res['builders']) == (1_000, 4), str(res))

# e) Builder Base right after the switch -> status builder_base, not a home READY.
class BBVision:
    def grab(self):
        return FRAME

    def is_on_builder_base(self, screen=None):
        return True

    def is_home_village(self, screen=None):
        return False

    def read_loot(self, screen=None):
        return 1, 1, 1

pv = BBVision()
res = bot._confirm_profile_ready(pv, builder_base=True)
check('2e Builder Base after switch -> builder_base, not ready',
      res['status'] == 'builder_base', str(res))


# ===========================================================================
# Bug 3: _ensure_mode_screen
# ===========================================================================
print()
print('=' * 78)
print('BUG 3  BB_ONLY keeps the Builder Base')
print('=' * 78)

calls = {'go_home': 0}


class ModeVision:
    def __init__(self, on_bb):
        self.on_bb = on_bb

    def grab(self):
        return FRAME

    def is_on_builder_base(self, screen=None):
        return self.on_bb

    def is_home_village(self, screen=None):
        return not self.on_bb


import builder_base as bb_mod
_orig_go_home = bb_mod.go_home


def fake_go_home(vision=None):
    calls['go_home'] += 1
    return True


bb_mod.go_home = fake_go_home

calls['go_home'] = 0
reason = bot._ensure_mode_screen(ModeVision(True), {'BB_ONLY': False})
check('3a on BB, BB_ONLY False -> goes home',
      reason == 'home' and calls['go_home'] == 1, f'reason={reason} go_home={calls["go_home"]}')

calls['go_home'] = 0
reason = bot._ensure_mode_screen(ModeVision(True), {'BB_ONLY': True})
check('3b on BB, BB_ONLY True -> stays, no go_home call',
      reason == 'builder_base' and calls['go_home'] == 0, f'reason={reason} go_home={calls["go_home"]}')

# c) Effective value comes from the merged config: profile overrides global.
class FakeConfigManager:
    def __init__(self, global_cfg, profile_cfg):
        self.global_cfg = global_cfg
        self.profile_cfg = profile_cfg

    def load(self, profile=None):
        merged = dict(self.global_cfg)
        if profile:
            merged.update(self.profile_cfg)
        return merged


import profiles.config_manager as cm_mod
_orig_cm = cm_mod.ConfigManager
cm_mod.ConfigManager = lambda: FakeConfigManager({'BB_ONLY': False}, {'BB_ONLY': True})
# The merged view is what main() passes on; emulate that merge here without re-running main().
merged_cfg = cm_mod.ConfigManager().load('B')
calls['go_home'] = 0
reason = bot._ensure_mode_screen(ModeVision(True), merged_cfg)
check('3c profile BB_ONLY=True overrides global False -> stays on BB',
      merged_cfg.get('BB_ONLY') is True and reason == 'builder_base' and calls['go_home'] == 0,
      f'BB_ONLY={merged_cfg.get("BB_ONLY")} reason={reason}')
cm_mod.ConfigManager = _orig_cm

# With BB_ONLY on the bot must never be pushed onto the home-village track, even if it happens
# to be sitting on the home village: the BB flow sails to the Builder Base itself.
calls['go_home'] = 0
reason = bot._ensure_mode_screen(ModeVision(False), {'BB_ONLY': True})
check('3d BB_ONLY on while on home -> builder_base, home HUD not required',
      reason == 'builder_base' and calls['go_home'] == 0, f'reason={reason}')

# Control: BB_ONLY off on the home village -> home, no boat call.
calls['go_home'] = 0
reason = bot._ensure_mode_screen(ModeVision(False), {'BB_ONLY': False})
check('3d2 BB_ONLY off on home -> home',
      reason == 'home' and calls['go_home'] == 0, f'reason={reason}')


class BlankVision:
    """Loading / unknown screen: neither village nor Builder Base is recognised."""

    def grab(self):
        return FRAME

    def is_on_builder_base(self, screen=None):
        return False

    def is_home_village(self, screen=None):
        return False


calls['go_home'] = 0
reason = bot._ensure_mode_screen(BlankVision(), {'BB_ONLY': True})
check('3e BB_ONLY on, screen still loading -> builder_base, never forced home',
      reason == 'builder_base' and calls['go_home'] == 0, f'reason={reason}')

calls['go_home'] = 0
reason = bot._ensure_mode_screen(BlankVision(), {'BB_ONLY': False})
check('3f BB_ONLY off, screen still loading -> unknown, no go_home call',
      reason == 'unknown' and calls['go_home'] == 0, f'reason={reason}')

# A failed boat trip must surface as bb_stuck instead of being swallowed.
def failing_go_home(vision=None):
    calls['go_home'] += 1
    return False


bb_mod.go_home = failing_go_home
calls['go_home'] = 0
reason = bot._ensure_mode_screen(ModeVision(True), {'BB_ONLY': False})
check('3g boat home fails -> bb_stuck so the caller can recover',
      reason == 'bb_stuck' and calls['go_home'] == 1, f'reason={reason}')

bb_mod.go_home = _orig_go_home


print()
print('=' * 78)
print(f'RESULT: {len(PASS)} passed, {len(FAIL)} failed')
for f in FAIL:
    print('   FAILED:', f)
sys.exit(0 if not FAIL else 1)
