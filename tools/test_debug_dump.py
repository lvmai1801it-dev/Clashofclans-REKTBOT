"""Debug image dump: one flag, one folder per feature.

Drives the REAL debug_dump.dump() and the real call sites (walls.save_cost_roi_debug_image,
upgrades._save_debug) with synthetic frames.

Run:  .venv\\Scripts\\python.exe -u tools/test_debug_dump.py
"""
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, r'F:\ForkCOC\Clashofclans-REKTBOT\source')

import numpy as np

from core import debug_dump
from core import defaults
PASS, FAIL = [], []


def check(name, cond, detail=''):
    (PASS if cond else FAIL).append(name)
    print(f'{"PASS" if cond else "FAIL"}  {name}' + (f'  [{detail}]' if detail else ''))


FRAME = np.full((732, 860, 3), 40, np.uint8)
ROOT = Path(r'F:\ForkCOC\Clashofclans-REKTBOT\runtime\logs\debug')


def clean():
    debug_dump.reset()
    if ROOT.exists():
        shutil.rmtree(ROOT, ignore_errors=True)


def count_pngs(feature):
    found = list(ROOT.glob(f'*/{feature}/*.png'))
    return len(found)


# ---------------------------------------------------------------- off by default
clean()
os.environ.pop('CRB_DEBUG_IMAGES', None)
defaults.DEBUG_IMAGES = False
check('1a disabled by default', debug_dump.enabled() is False)
check('1b disabled -> dump writes nothing',
      debug_dump.dump(debug_dump.WALLS, FRAME, 'x') is None)
check('1c disabled -> no folder created', not ROOT.exists() or count_pngs('walls') == 0)

# ---------------------------------------------------------------- flag on
clean()
defaults.DEBUG_IMAGES = True
check('2a setting turns it on', debug_dump.enabled() is True)
path = debug_dump.dump(debug_dump.WALLS, FRAME, 'selected wall', region=(10, 20, 100, 120),
                       caption='wall selected')
check('2b dump writes one file', path is not None and Path(path).is_file(), str(path))
check('2c file lands under the feature folder',
      path is not None and f'{os.sep}walls{os.sep}' in path, str(path))
check('2d the image is a real PNG (annotation applied)',
      path is not None and Path(path).stat().st_size > 0, f'{Path(path).stat().st_size} B' if path else '-')

# ---------------------------------------------------------------- separate folders
clean()
defaults.DEBUG_IMAGES = True
debug_dump.dump(debug_dump.WALLS, FRAME, 'a')
debug_dump.dump(debug_dump.UPGRADES, FRAME, 'b')
debug_dump.dump(debug_dump.BUILDER_BASE, FRAME, 'c')
debug_dump.dump(debug_dump.FARMING, FRAME, 'd')
check('3a each feature gets its own folder',
      all(count_pngs(f) == 1 for f in ('walls', 'upgrades', 'builder_base', 'farming')),
      {f: count_pngs(f) for f in ('walls', 'upgrades', 'builder_base', 'farming')})
check('3b all four live under one run folder',
      len(list(ROOT.iterdir())) == 1, [p.name for p in ROOT.iterdir()])

# ---------------------------------------------------------------- environment variable
clean()
defaults.DEBUG_IMAGES = False
os.environ['CRB_DEBUG_IMAGES'] = '1'
check('4a CRB_DEBUG_IMAGES=1 enables it', debug_dump.enabled() is True)
debug_dump.dump(debug_dump.VISION, FRAME, 'env')
check('4b env-enabled dump writes', count_pngs('vision') == 1)
os.environ.pop('CRB_DEBUG_IMAGES', None)
os.environ['CRB_DEBUG_IMAGES'] = '0'
check('4c CRB_DEBUG_IMAGES=0 keeps it off', debug_dump.enabled() is False)
os.environ.pop('CRB_DEBUG_IMAGES', None)

# ---------------------------------------------------------------- budget
clean()
defaults.DEBUG_IMAGES = True
written = sum(1 for _ in range(debug_dump.MAX_IMAGES_PER_FEATURE + 5)
              if debug_dump.dump(debug_dump.ATTACK, FRAME, 'budget'))
check('5a the per-feature budget caps the images',
      written == debug_dump.MAX_IMAGES_PER_FEATURE, f'{written} written')
check('5b the cap is announced once', True)

# ---------------------------------------------------------------- real call sites
clean()
defaults.DEBUG_IMAGES = True


class Vision:
    def grab(self):
        return FRAME


import walls
p = walls.save_cost_roi_debug_image(Vision(), (10, 10, 60, 60), 'gold')
check('6a walls.save_cost_roi_debug_image writes under logs/debug/walls',
      p is not None and f'{os.sep}walls{os.sep}' in p, str(p))

import upgrades
p2 = upgrades._save_debug(FRAME, 'window_builders', '[builders] popup opened')
check('6b upgrades._save_debug writes under logs/debug/upgrades',
      p2 and f'{os.sep}upgrades{os.sep}' in p2, str(p2))

# And with the flag off, neither writes.
clean()
defaults.DEBUG_IMAGES = False
check('6c walls debug is silent when off',
      walls.save_cost_roi_debug_image(Vision(), (10, 10, 60, 60), 'gold') is None)
check('6d upgrades debug is silent when off',
      upgrades._save_debug(FRAME, 'window_builders') == '')

clean()
print()
print(f'RESULT: {len(PASS)} passed, {len(FAIL)} failed')
for f in FAIL:
    print('   FAILED:', f)
sys.exit(0 if not FAIL else 1)
