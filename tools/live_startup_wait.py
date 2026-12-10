"""Run the real startup wait (_check_compact_display) on MEmu. No Battle tap is sent."""
import sys

sys.path.insert(0, r'F:\ForkCOC\Clashofclans-REKTBOT\source')

from core import control
control.BotControl.running = True
control.BotControl.paused = False

from emulator import adb
import main as bot_main
from vision import vision as vision_mod
adb.set_host('127.0.0.1')
adb.set_port(21523)
adb._CACHED_TARGET = '127.0.0.1:21523'

v = vision_mod.Vision(display_size=(860, 732))
bot_main.GLOBAL_VISION = v
ok = bot_main._check_compact_display(v)
print(f'RESULT: _check_compact_display -> {ok}', flush=True)
