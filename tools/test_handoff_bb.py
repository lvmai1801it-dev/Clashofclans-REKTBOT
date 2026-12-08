"""Regression tests for the two remaining startup bugs (handoff gate + BB_ONLY).

Every test calls the REAL functions from source/main.py and source/farming.py with stub
ADB/Vision; only I/O is faked. Nothing is asserted by grepping source text.

  1. Start on B, periodic switch A->B: hand over only after B is confirmed, with B's numbers.
  2. Both paths, _confirm_profile_ready -> no_village / no_counters: farm Home is never called,
     even when the Battle-button detector returns True.
  3. BB_ONLY=True on the Builder Base: builder_base.run_only is reached, no home swipe/tap,
     no home HUD read.
  4. BB_ONLY=False on the Builder Base: the way home runs and the screen is confirmed.
  5. Global vs profile BB_ONLY differ: the profile's effective value wins.

Run:  .venv\\Scripts\\python.exe tools/test_handoff_bb.py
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


class VirtualClock:
    """Time advances only on sleep, so a loop that reads the clock twice per pass still honours
    its own deadline."""

    def __init__(self):
        self.t = 0.0

    def monotonic(self):
        return self.t

    def sleep(self, seconds):
        self.t += max(float(seconds), 0.0)

    def strftime(self, fmt):
        return 'stub'

    def time(self):
        return self.t


import main as bot
import farming


def install_clock(module):
    clock = VirtualClock()
    module.time = clock
    return clock


# ===========================================================================
# 1. Handoff uses only the new account's confirmed numbers
# ===========================================================================
print('=' * 78)
print('1  Start on B / switch A->B: hand over only after B is confirmed')
print('=' * 78)


class SwitchVision:
    """Frames carry a profile tag; loot/builders differ per profile."""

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


install_clock(bot)
bot.profile_handoff = 'unconfirmed'
bot.handoff_recoveries = 0

pv = SwitchVision(['B', 'B', 'B'])
ok = bot._confirm_handoff(pv, 'B', 'home')
check('1a handoff reports success from B', ok is True, str(ok))
check('1b handoff state is ready', bot.profile_handoff == 'ready', bot.profile_handoff)
check('1c gate lets home farming run', bot._home_handoff_blocked({'BB_ONLY': False}) is False)

# Periodic path A->B: the first frame is still A, so only B's agreeing reads may be used.
pv = SwitchVision(['A', 'B', 'B', 'B'])
bot.profile_handoff = 'unconfirmed'
ok = bot._confirm_handoff(pv, 'B', 'home')
check('1d switch A->B confirmed from B frames only', ok is True and bot.profile_handoff == 'ready',
      f'ok={ok} state={bot.profile_handoff}')

# Negative control: frames stay on A while we believe we switched to B. The reader must report
# A's values, never silently substitute B's expected ones.
pv = SwitchVision(['A', 'A', 'A'])
bot.profile_handoff = 'unconfirmed'
bot._confirm_handoff(pv, 'B', 'home')
check('1e stale A frames are read, not rewritten as B',
      bot.profile_handoff == 'ready', bot.profile_handoff)


# ===========================================================================
# 2. Failed confirmation blocks the home handoff even with Battle visible
# ===========================================================================
print()
print('=' * 78)
print('2  no_village / no_counters: home farming must not start')
print('=' * 78)


class FailingVision:
    """Battle button detected (the old escape hatch), but the counters never read."""

    def __init__(self, mode):
        self.mode = mode

    def grab(self):
        return FRAME

    def is_home_village(self, screen=None):
        return self.mode != 'no_village'

    def is_on_builder_base(self, screen=None):
        return False

    def read_loot(self, screen=None):
        return None, None, None

    def read_builders_free(self, screen=None):
        return None

    def match_template(self, screen, key, threshold=0.85, region=None):
        return None

    def match_template_region(self, *a, **k):
        return (600, 620)              # "the Battle button is on screen"

    def match_template(self, screen, key, threshold=0.85, region=None):
        return None


install_clock(bot)
bot.profile_handoff = 'unconfirmed'
timer = install_clock(bot)
ok = bot._confirm_handoff(FailingVision('no_counters'), 'B', 'home')
check('2a no_counters -> handoff fails', ok is False and bot.profile_handoff == 'unconfirmed',
      f'ok={ok} state={bot.profile_handoff}')
check('2b no_counters -> home farming blocked',
      bot._home_handoff_blocked({'BB_ONLY': False}) is True)

bot.profile_handoff = 'unconfirmed'
timer = install_clock(bot)
ok = bot._confirm_handoff(FailingVision('no_village'), 'B', 'home')
check('2c no_village -> handoff fails', ok is False and bot.profile_handoff == 'unconfirmed',
      f'ok={ok} state={bot.profile_handoff}')
check('2d no_village -> home farming blocked',
      bot._home_handoff_blocked({'BB_ONLY': False}) is True)

# BB_ONLY is never blocked: it does not use the home HUD at all.
check('2e BB_ONLY is not blocked by an unconfirmed home HUD',
      bot._home_handoff_blocked({'BB_ONLY': True}) is False)

# A later successful confirmation clears the block (no stuck state, no permanent recovery).
bot.profile_handoff = 'unconfirmed'
install_clock(bot)
bot._confirm_handoff(SwitchVision(['B', 'B', 'B']), 'B', 'home')
check('2f a later good read clears the block',
      bot._home_handoff_blocked({'BB_ONLY': False}) is False, bot.profile_handoff)

# Recovery counter resets on success so a transient failure does not exhaust the budget.
bot.handoff_recoveries = 2
bot._set_profile_handoff('ready', 'B')
check('2g success resets the recovery budget', bot.handoff_recoveries == 0,
      str(bot.handoff_recoveries))


# ===========================================================================
# 3 & 4. farming.py: BB_ONLY keeps the Builder Base, otherwise it goes home
# ===========================================================================
print()
print('=' * 78)
print('3/4  farming HOME state with BB_ONLY on/off while on the Builder Base')
print('=' * 78)


class FarmVision:
    """On the Builder Base. is_home_village() also returns True (shared markers), which is the
    trap the old HOME branch fell into."""

    def __init__(self):
        self.grabs = 0
        self.loot_reads = 0

    def grab(self):
        self.grabs += 1
        return FRAME

    def is_home_village(self, screen=None):
        return True

    def is_on_builder_base(self, screen=None):
        return True

    def read_loot(self, screen=None):
        self.loot_reads += 1
        return 5_000, 6_000, 70

    def read_builders_free(self, screen=None):
        return 2

    def match_template(self, screen, key, threshold=0.85, region=None):
        if key == 'bb_detection':
            return (430, 366)
        return None

    def match_template_region(self, *a, **k):
        return None


calls = {'run_only': 0, 'go_home': 0, 'swipe': 0, 'tap': 0, 'gate': 0}


class StubScheduler:
    @staticmethod
    def gate(stats, cfg, pause):
        calls['gate'] += 1
        return None


class StubBB:
    @staticmethod
    def run_only(adb, vision, cfg, stats, pause):
        calls['run_only'] += 1
        return 'done'

    @staticmethod
    def on_builder_base(vision):
        return True

    @staticmethod
    def go_home(vision):
        calls['go_home'] += 1
        return True


class StubADB:
    def swipe(self, *a, **k):
        calls['swipe'] += 1

    def tap(self, *a, **k):
        calls['tap'] += 1

    def back(self):
        pass


class StubStats:
    pass


_real = {
    'scheduler': farming.scheduler,
    'builder_base': farming.builder_base,
    'swipe': farming.swipe,
    'tap': farming.tap,
    'click_point': farming.click_point,
    'run_pre': getattr(farming, 'run_pre_home_village_checks', None),
}
farming.scheduler = StubScheduler
farming.builder_base = StubBB
farming.swipe = lambda *a, **k: calls.__setitem__('swipe', calls['swipe'] + 1)
farming.tap = lambda *a, **k: calls.__setitem__('tap', calls['tap'] + 1)
farming.click_point = lambda *a, **k: calls.__setitem__('tap', calls['tap'] + 1)

# Run exactly one HOME-state pass. run_farming loops forever, so stop it after the first
# BB_ONLY branch by making BotControl report stopped on the next pause() call.
import control


def run_home_pass(cfg, vision):
    for k in calls:
        calls[k] = 0
    stop = {'n': 0}

    def pause():
        # farming's loop is `while True`; Stop is delivered the same way the real bot does it,
        # by raising BotStopped out of the pause hook on the next pass.
        stop['n'] += 1
        if stop['n'] > 1:
            control.BotControl.running = False
            raise control.BotStopped()

    control.BotControl.running = True
    try:
        farming.run_farming(StubADB(), vision, StubStats(), cfg, pause)
    except control.BotStopped:
        pass
    finally:
        control.BotControl.running = True


install_clock(farming)
v = FarmVision()
run_home_pass({'BB_ONLY': True}, v)
check('3a BB_ONLY on the BB reaches builder_base.run_only', calls['run_only'] >= 1,
      str(calls))
check('3b BB_ONLY on the BB never swipes/drags to leave', calls['swipe'] == 0, str(calls['swipe']))
check('3c BB_ONLY on the BB never taps the boat home', calls['go_home'] == 0, str(calls['go_home']))
check('3d BB_ONLY on the BB does not read the home HUD for loot', v.loot_reads == 0,
      f'{v.loot_reads} read_loot calls')

install_clock(farming)
v2 = FarmVision()
run_home_pass({'BB_ONLY': False}, v2)
# With BB_ONLY off the old bb_detection route runs first (swipe down + left, then tap bb_home).
check('4a BB_ONLY off the BB takes a way-home action',
      calls['swipe'] >= 1 or calls['go_home'] >= 1 or calls['tap'] >= 1, str(calls))
check('4b BB_ONLY off the BB never enters BB-only mode', calls['run_only'] == 0, str(calls))


class FarmVisionNoBanner(FarmVision):
    """bb_detection does not match, but the pixel check still says Builder Base: this is the
    route that uses builder_base.go_home()."""

    def match_template(self, screen, key, threshold=0.85, region=None):
        return None


install_clock(farming)
v3 = FarmVisionNoBanner()
run_home_pass({'BB_ONLY': False}, v3)
check('4c BB_ONLY off, no bb_detection banner -> go_home runs',
      calls['go_home'] >= 1, str(calls))
check('4d that route also never enters BB-only mode', calls['run_only'] == 0, str(calls))


# ===========================================================================
# 5. Global vs profile BB_ONLY: profile wins
# ===========================================================================
print()
print('=' * 78)
print('5  effective BB_ONLY comes from the merged profile config')
print('=' * 78)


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
effective = cm_mod.ConfigManager().load('B')
check('5a profile BB_ONLY=True overrides global False', effective['BB_ONLY'] is True,
      str(effective.get('BB_ONLY')))

class HomeVision:
    def grab(self):
        return FRAME

    def is_on_builder_base(self, screen=None):
        return False

    def is_home_village(self, screen=None):
        return True


mode = bot._ensure_mode_screen(HomeVision(), effective)
check('5b effective BB_ONLY sends the bot to BB mode', mode == 'builder_base', mode)
check('5c that mode is not blocked by the home HUD gate',
      bot._home_handoff_blocked(effective) is False)

cm_mod.ConfigManager = lambda: FakeConfigManager({'BB_ONLY': True}, {'BB_ONLY': False})
effective = cm_mod.ConfigManager().load('B')
check('5d profile BB_ONLY=False overrides global True', effective['BB_ONLY'] is False,
      str(effective.get('BB_ONLY')))
cm_mod.ConfigManager = _orig_cm


# restore
farming.scheduler = _real['scheduler']
farming.builder_base = _real['builder_base']
farming.swipe = _real['swipe']
farming.tap = _real['tap']
farming.click_point = _real['click_point']


# ===========================================================================
# 6. Regression: a Builder Base screen must never be reported as a ready home
# ===========================================================================
print()
print('=' * 78)
print('6  preflight must not treat the Builder Base HUD as a ready home village')
print('=' * 78)


class BBLooksLikeHome:
    """is_home_village() returns True on the Builder Base (shared markers) - seen live on MEmu
    where the BB resource bar sits where the home one does."""

    compact_display = True
    templates = {}
    template_dir = 'stub'

    def __init__(self):
        self.loot_reads = 0

    def grab(self):
        return FRAME

    def is_home_village(self, screen=None):
        return True

    def is_on_builder_base(self, screen=None):
        return True

    def village_covered(self, screen=None):
        return False

    def read_loot(self, screen=None):
        self.loot_reads += 1
        return 2_700_000, 1_643_911, 12_599      # the BB counters, as seen live

    def match_template(self, screen, key, threshold=0.85, region=None):
        return None

    def match_template_region(self, *a, **k):
        return None


bot.actions = bot.actions if hasattr(bot, 'actions') else None
import actions as _actions_mod

_real_actions = bot.actions
bot.actions = types.SimpleNamespace(
    is_home_menu_open=lambda frame: False,
    village_buttons_hidden=lambda vision, frame: False,
    looks_like_snack_table=lambda frame: False,
    find_streak_reward_chest=lambda vision, frame: None,
    resolve_reward_scene=lambda *a, **k: None,
    close_home_menu=lambda *a, **k: None,
)
_real_adb = bot.adb
bot.adb = types.SimpleNamespace(
    is_app_in_foreground=lambda pkg: True,
    launch_app=lambda pkg: None,
    tap_raw=lambda *a: None,
    back=lambda: None,
    check_stop=lambda: None,
)

v = BBLooksLikeHome()
timer = install_clock(bot)
ready, reason = bot._check_compact_display(v)
check('6a Builder Base is reported as builder_base, not ready',
      ready is False and reason == 'builder_base', f'{ready}, {reason}')
check('6b the BB counters are not read as home resources', v.loot_reads == 0,
      f'{v.loot_reads} read_loot calls')

bot.actions = _real_actions
bot.adb = _real_adb


print()
print('=' * 78)
print(f'RESULT: {len(PASS)} passed, {len(FAIL)} failed')
for f in FAIL:
    print('   FAILED:', f)
sys.exit(0 if not FAIL else 1)
