"""Read-only: what is on the MEmu screen, and what the effective config looks like.

No taps, no farming. Used to pick the right live scenario and to confirm the profile list.
"""
import sys

sys.path.insert(0, r'F:\ForkCOC\Clashofclans-REKTBOT\source')

from core import control
control.BotControl.running = True

from emulator import adb
import actions
from vision import vision as vision_mod
from profiles.config_manager import ConfigManager

adb.set_host('127.0.0.1')
adb.set_port(21523)
adb._CACHED_TARGET = '127.0.0.1:21523'

v = vision_mod.Vision(display_size=(860, 732))
frame = v.grab()
print(f'shape            = {None if frame is None else frame.shape}')
print(f'is_home_village  = {v.is_home_village(frame)}')
print(f'is_on_bb         = {v.is_on_builder_base(frame)}')
print(f'menu_open        = {actions.is_home_menu_open(frame)}')
print(f'covered          = {v.village_covered(frame)}')
if v.is_home_village(frame):
    print(f'read_loot        = {v.read_loot(frame)}')
    print(f'read_builders    = {v.read_builders_free(frame)}')

cm = ConfigManager()
g = cm.load()
print()
print('GLOBAL: MULTI_VILLAGE_ENABLED =', g.get('MULTI_VILLAGE_ENABLED'),
      '| START_PROFILE =', g.get('START_PROFILE'),
      '| BB_ONLY =', g.get('BB_ONLY'))

try:
    from profiles.shared_prefs import SharedPrefsManager
    sp = SharedPrefsManager()
    print('shared_prefs profiles =', sp.list_saved_profiles(), 'root_mode =', sp.root_mode())
except Exception as exc:
    print('shared_prefs unavailable:', exc)

import cv2
cv2.imwrite(r'F:\ForkCOC\Clashofclans-REKTBOT\runtime\logs\live_state.png', frame)
print('\nframe -> runtime/logs/live_state.png')
