"""Live scenario B: switch to a DIFFERENT profile with the bot's own mechanism and verify the
handoff reports that profile's numbers, never the previous account's.

Sequence:
  1. read and print the current account (A) from the real screen
  2. switch_to_profile(B) using profiles.profile_manager (the bot's own path)
  3. read and print the screen again (B)
  4. run _confirm_handoff and show the state

No battle, no upgrade. Run: .venv\\Scripts\\python.exe -u tools/live_profile_switch.py B
"""
import sys

sys.path.insert(0, r'F:\ForkCOC\Clashofclans-REKTBOT\source')

from core import control
control.BotControl.running = True

from emulator import adb
import cv2
import time
import main as bot
from vision import vision as vision_mod
from profiles.profile_manager import ProfileManager
from profiles.config_manager import ConfigManager

target = sys.argv[1] if len(sys.argv) > 1 else None
if not target:
    print('usage: live_profile_switch.py <PROFILE_NAME>')
    sys.exit(2)

adb.set_host('127.0.0.1')
adb.set_port(21523)
adb._CACHED_TARGET = '127.0.0.1:21523'

v = vision_mod.Vision(display_size=(860, 732))
bot.GLOBAL_VISION = v
bot.adb = adb

stamp = int(time.time())


def snapshot(tag):
    frame = v.grab()
    loot = v.read_loot(frame) if v.is_home_village(frame) else (None, None, None)
    builders = v.read_builders_free(frame) if v.is_home_village(frame) else None
    path = rf'F:\ForkCOC\Clashofclans-REKTBOT\runtime\logs\{tag}_{stamp}.png'
    if frame is not None:
        cv2.imwrite(path, frame)
    print(f'{tag}: is_home={v.is_home_village(frame)} loot={loot} builders={builders}')
    print(f'{tag}: image -> {path}')
    return loot, builders


print('=== before switch ===')
loot_a, builders_a = snapshot('live_switch_before')

cm = ConfigManager()
g = cm.load()
print('profiles =', g.get('MULTI_VILLAGE_ENABLED'), '| START_PROFILE =', g.get('START_PROFILE'))

print(f'\n=== switching to {target} via ProfileManager (bot mechanism) ===')
pm = ProfileManager(v)
bot.last_profile_switch = time.time()
ok = pm.switch_to_profile(target)
print(f'switch_to_profile({target}) -> {ok}')
if not ok:
    print('VERDICT: FAIL (switch did not complete)')
    sys.exit(1)

print('\n=== after switch ===')
loot_b, builders_b = snapshot('live_switch_after')

merged = cm.load(target)
bot.active_config = merged
bot.active_config['BB_ONLY'] = bool(merged.get('BB_ONLY', False))
print('effective BB_ONLY =', bot.active_config.get('BB_ONLY'))

bot.profile_handoff = 'unconfirmed'
ok_handoff = bot._confirm_handoff(v, target, 'home')
print(f'_confirm_handoff -> {ok_handoff} | state={bot.profile_handoff!r}')

same = (loot_a == loot_b)
print()
print(f'A loot = {loot_a} builders={builders_a}')
print(f'B loot = {loot_b} builders={builders_b}')
print(f'accounts differ on screen: {not same}')
verdict = 'PASS' if ok_handoff and bot.profile_handoff == 'ready' and loot_b[0] is not None else 'FAIL'
print(f'VERDICT: {verdict}')
