"""Installer check used by the build workflow: import the whole bot from an installed copy and open the
Clash Rekt Bot form off-screen, saving a screenshot.

  <installed python> tools/ci_smoke.py <installed app dir> <screenshot.png>
"""
import importlib
import os
import sys
from unittest.mock import patch

target, shot = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
os.environ['APP_LAUNCH_DIR'] = os.path.join(target, 'runtime')
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, os.path.join(target, 'source'))
os.chdir(os.path.join(target, 'runtime'))

MODULES = ['emulator.adb', 'emulator.startup', 'vision.vision', 'main', 'home.home_core',
           'emulator.zoomnorm', 'emulator.ui2_zoom', 'builder_base.base', 'village.collect',
           'village.upgrades', 'village.ranked', 'village.war', 'attack.lootmax', 'attack.edragon', 'attack.dragon', 'attack.csv_script',
           'core.fixed_points', 'core.control', 'core.stats', 'core.scheduler', 'core.recovery',
           'crb.theme', 'crb.form_window', 'crb.app', 'ui.bot_worker', 'profiles.profile_manager']
for name in MODULES:
    importlib.import_module(name)
print(f'imported {len(MODULES)} modules')

from emulator import adb  # noqa: E402
print('adb found at', adb._resolve_adb_path())

import crb.app  # noqa: E402
app = crb.app.create_app()
from crb.form_window import FormMainWindow  # noqa: E402
from smart import service  # noqa: E402

# Exercise remote registration without opening sockets or contacting Telegram.
with patch('smart.remote.restart') as telegram, patch('smart.webdash.restart') as web:
    w = FormMainWindow()
    telegram.assert_called_once()
    web.assert_called_once()
w.show()
with patch.object(w, 'start_bot') as start:
    assert service.do('start')
    app.processEvents()
    start.assert_called_once_with()
if not w.grab().save(shot):
    raise RuntimeError(f'could not save screenshot: {shot}')
w.close()
app.processEvents()
sys.__stdout__.write(f'window OK, screenshot {shot}\n')
sys.__stdout__.flush()
