"""Live: run the real preflight on the real screen with OCR disabled.

Proves end to end (real templates, real capture, real loop) that an unreadable HUD is not
reported as ready. Bounded by the function's own 3 s settle deadline, so it cannot hang.
"""
import sys

sys.path.insert(0, r'F:\ForkCOC\Clashofclans-REKTBOT\source')

from core import control
control.BotControl.running = True

from emulator import adb
import main as bot
from vision import vision as vision_mod
adb.set_host('127.0.0.1')
adb.set_port(21523)
adb._CACHED_TARGET = '127.0.0.1:21523'

v = vision_mod.Vision(display_size=(860, 732))
bot.GLOBAL_VISION = v
v._autoit_ocr = None
v._home_counter_ocr = None

ready, reason = bot._check_compact_display(v)
print(f'RESULT: ready={ready} reason={reason}', flush=True)
print('VERDICT:', 'PASS' if (ready is False and reason == 'counters') else 'FAIL', flush=True)
