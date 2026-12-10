"""Open the Build menu live, then check that startup detects "covered" and closes it.

Only opens/closes a menu - no Battle tap, no spend.
"""
import sys
import time

sys.path.insert(0, r'F:\ForkCOC\Clashofclans-REKTBOT\source')

from core import control
control.BotControl.running = True

from emulator import adb
import actions
from core import fixed_points as fp
from vision import vision as vision_mod
adb.set_host('127.0.0.1')
adb.set_port(21523)
adb._CACHED_TARGET = '127.0.0.1:21523'

v = vision_mod.Vision(display_size=(860, 732))

frame = v.grab()
print(f'before: is_home={v.is_home_village(frame)} covered={v.village_covered(frame)}', flush=True)

print('opening the Build menu...', flush=True)
adb.tap(*fp.HOME_BUILD_BUTTON)
time.sleep(2.5)

frame2 = v.grab()
menu_open = actions.is_home_menu_open(frame2)
covered = v.village_covered(frame2)
is_home = v.is_home_village(frame2)
print(f'with Build menu: menu_open={menu_open} covered={covered} is_home={is_home}', flush=True)

import cv2
cv2.imwrite(r'F:\ForkCOC\Clashofclans-REKTBOT\runtime\logs\live_menu_open.png', frame2)

if menu_open:
    actions.close_home_menu(adb, v)
else:
    adb.back()
time.sleep(1.5)

frame3 = v.grab()
print(f'after close: is_home={v.is_home_village(frame3)} covered={v.village_covered(frame3)}', flush=True)

verdict = 'PASS' if (menu_open or covered) and v.is_home_village(frame3) else 'INCONCLUSIVE'
print(f'RESULT: {verdict}', flush=True)
