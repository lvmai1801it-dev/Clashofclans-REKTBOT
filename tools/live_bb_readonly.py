"""Live, READ-ONLY checks for the BB_ONLY path - no main(), no farming, no taps.

Proves on the real MEmu screen that:
  * _check_compact_display reports reason='builder_base' (not 'ready') when on the Builder Base
  * _ensure_mode_screen returns 'builder_base' with BB_ONLY=True and never calls go_home
  * _ensure_mode_screen returns 'home'/'bb_stuck' with BB_ONLY=False and does call go_home

go_home is spied, not executed, so the game is not moved.

Run:  .venv\\Scripts\\python.exe -u tools/live_bb_readonly.py
"""
import sys

sys.path.insert(0, r'F:\ForkCOC\Clashofclans-REKTBOT\source')

from core import control
control.BotControl.running = True

from emulator import adb
import main as bot
import builder_base as bb_mod
from vision import vision as vision_mod
adb.set_host('127.0.0.1')
adb.set_port(21523)
adb._CACHED_TARGET = '127.0.0.1:21523'

v = vision_mod.Vision(display_size=(860, 732))
bot.GLOBAL_VISION = v
bot.adb = adb

frame = v.grab()
on_bb = v.is_on_builder_base(frame)
is_home = v.is_home_village(frame)
print(f'screen: is_on_bb={on_bb} is_home={is_home}')
if not on_bb:
    print('NOT on the Builder Base - move the game there first; skipping the BB_ONLY checks')
    sys.exit(1)

# --- check 1: preflight must not call the BB a ready home village ---------------------
# Stop the loop as soon as it reports builder_base so this stays read-only.
calls = {'go_home': 0}
real_go_home = bb_mod.go_home


def go_home_spy(vision=None):
    calls['go_home'] += 1
    print('[SPY] builder_base.go_home called')
    return True


bb_mod.go_home = go_home_spy
try:
    ready, reason = bot._check_compact_display(v)
finally:
    bb_mod.go_home = real_go_home

print(f'preflight -> ready={ready} reason={reason} go_home_calls={calls["go_home"]}')
check1 = (ready is False and reason == 'builder_base' and calls['go_home'] == 0)
print(f'CHECK1 preflight reports builder_base, not ready: {"PASS" if check1 else "FAIL"}')

# --- check 2: BB_ONLY=True keeps the Builder Base -------------------------------------
calls['go_home'] = 0
bb_mod.go_home = go_home_spy
try:
    mode_true = bot._ensure_mode_screen(v, {'BB_ONLY': True})
finally:
    bb_mod.go_home = real_go_home
print(f'_ensure_mode_screen(BB_ONLY=True) -> {mode_true!r} go_home={calls["go_home"]}')
check2 = (mode_true == 'builder_base' and calls['go_home'] == 0)
print(f'CHECK2 BB_ONLY=True stays on the Builder Base: {"PASS" if check2 else "FAIL"}')

# --- check 3: BB_ONLY=False goes home (spied, game not moved) --------------------------
calls['go_home'] = 0
bb_mod.go_home = go_home_spy
try:
    mode_false = bot._ensure_mode_screen(v, {'BB_ONLY': False})
finally:
    bb_mod.go_home = real_go_home
print(f'_ensure_mode_screen(BB_ONLY=False) -> {mode_false!r} go_home={calls["go_home"]}')
check3 = (calls['go_home'] == 1 and mode_false == 'home')
print(f'CHECK3 BB_ONLY=False sails home: {"PASS" if check3 else "FAIL"}')

print()
print('VERDICT:', 'PASS' if (check1 and check2 and check3) else 'FAIL')
