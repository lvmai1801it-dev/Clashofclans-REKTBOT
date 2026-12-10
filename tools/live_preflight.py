"""Live preflight on the running MEmu instance: connect, verify screen, identify the screen.

STOPS BEFORE ANY BATTLE TAP. It only reads: display, game state, village detection, loot counters.
Run:  .venv\\Scripts\\python.exe tools\\live_preflight.py
"""
import sys
import time

sys.path.insert(0, r'F:\ForkCOC\Clashofclans-REKTBOT\source')

from core import control
control.BotControl.running = True
control.BotControl.paused = False

from emulator import adb
import actions
from core import fixed_points as fp
from emulator import ui2_zoom
from vision import vision as vision_mod
report = []


def log(msg):
    report.append(msg)
    print(msg, flush=True)


adb.set_host('127.0.0.1')
adb.set_port(21523)
adb._CACHED_TARGET = '127.0.0.1:21523'

t0 = time.monotonic()
try:
    serial, (w, h), dpi = adb.prepare_display('127.0.0.1:21523', '860x732',
                                              wait_seconds=30, check_cancel=adb.check_stop)
    log(f'BLOCK display: OK {serial} {w}x{h} dpi={dpi} ({time.monotonic()-t0:.1f}s)')
except adb.DisplaySetupError as exc:
    log(f'BLOCK display: FAILED {exc}')
    open(r'F:\ForkCOC\Clashofclans-REKTBOT\runtime\logs\live_preflight.txt', 'w').write('\n'.join(report))
    sys.exit(1)

t1 = time.monotonic()
v = vision_mod.Vision(display_size=(860, 732))
log(f'BLOCK vision: {len(v.templates)} templates ({time.monotonic()-t1:.1f}s)')

t2 = time.monotonic()
frame = v.grab()
log(f'BLOCK capture: {None if frame is None else frame.shape} ({time.monotonic()-t2:.1f}s)')
if frame is None:
    log('RESULT: no frame, cannot continue')
    open(r'F:\ForkCOC\Clashofclans-REKTBOT\runtime\logs\live_preflight.txt', 'w').write('\n'.join(report))
    sys.exit(1)

t3 = time.monotonic()
is_home = v.is_home_village(frame)
log(f'BLOCK screen: is_home={is_home} ({time.monotonic()-t3:.1f}s)')

t4 = time.monotonic()
covered = v.village_covered(frame)
menu = actions.is_home_menu_open(frame)
bb = v.is_on_builder_base(frame)
log(f'BLOCK screen-state: menu_open={menu} covered={covered} builder_base={bb} '
    f'({time.monotonic()-t4:.1f}s)')

if is_home:
    t5 = time.monotonic()
    gold, elixir, dark = v.read_loot(frame)
    log(f'BLOCK counters: gold={gold!r} elixir={elixir!r} dark={dark!r} '
        f'({time.monotonic()-t5:.1f}s)')
    t6 = time.monotonic()
    builders = v.read_builders_free(frame)
    log(f'BLOCK builders: {builders!r} ({time.monotonic()-t6:.1f}s)')

    t7 = time.monotonic()
    sent, confirmed = ui2_zoom.zoom_out_verified(v)
    log(f'BLOCK zoom: gesture_sent={sent} image_confirmed={confirmed} '
        f'({time.monotonic()-t7:.1f}s)')

v.save = None
import cv2
cv2.imwrite(r'F:\ForkCOC\Clashofclans-REKTBOT\runtime\logs\live_preflight_frame.png', frame)
log('BLOCK frame saved: runtime/logs/live_preflight_frame.png')
log('RESULT: preflight finished, no Battle tap sent')

open(r'F:\ForkCOC\Clashofclans-REKTBOT\runtime\logs\live_preflight.txt', 'w',
     encoding='utf-8').write('\n'.join(report))
