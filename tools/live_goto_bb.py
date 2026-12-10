"""Move the game to the Builder Base using the bot's own go_to_builder_base().

Only sails there; no battle, no upgrade. Prints before/after state and saves both frames.

Run:  .venv\\Scripts\\python.exe -u tools/live_goto_bb.py
"""
import sys
import time

sys.path.insert(0, r'F:\ForkCOC\Clashofclans-REKTBOT\source')

from core import control
control.BotControl.running = True

from emulator import adb
import cv2
import builder_base
from vision import vision as vision_mod
adb.set_host('127.0.0.1')
adb.set_port(21523)
adb._CACHED_TARGET = '127.0.0.1:21523'

v = vision_mod.Vision(display_size=(860, 732))
adb.DEBUG_VISION = v

stamp = int(time.time())


def shot(tag):
    frame = v.grab()
    path = rf'F:\ForkCOC\Clashofclans-REKTBOT\runtime\logs\{tag}_{stamp}.png'
    if frame is not None:
        cv2.imwrite(path, frame)
    on_bb = v.is_on_builder_base(frame)
    home = v.is_home_village(frame)
    print(f'{tag}: is_on_bb={on_bb} is_home={home} -> {path}')
    return on_bb


print('before:')
if shot('live_bb_before'):
    print('already on the Builder Base')
    sys.exit(0)

print('sailing to the Builder Base...')
ok = builder_base.go_to_builder_base(v)
print(f'go_to_builder_base -> {ok}')
time.sleep(2)
after = shot('live_bb_after')
print('VERDICT:', 'PASS' if after else 'FAIL')
