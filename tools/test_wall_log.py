"""Regression: upgrade_walls() must not claim "finished" when nothing was attempted.

Calls the real walls.upgrade_walls() with a stub Vision/ADB and captures stdout.

Run:  .venv\\Scripts\\python.exe -u tools/test_wall_log.py
"""
import io
import sys
import contextlib

sys.path.insert(0, r'F:\ForkCOC\Clashofclans-REKTBOT\source')

import walls

PASS, FAIL = [], []


def check(name, cond, detail=''):
    (PASS if cond else FAIL).append(name)
    print(f'{"PASS" if cond else "FAIL"}  {name}' + (f'  [{detail}]' if detail else ''))


class StubADB:
    def tap(self, *a):
        pass

    def swipe(self, *a, **k):
        pass

    def back(self):
        pass


class StubVision:
    """Counters below the start level -> the loop must break before any wall search."""

    # The wall logic reads the fill % from the HUD bars; model them as amount / capacity.
    CAPACITY = {'gold': 16_000_000, 'elixir': 17_000_000}

    def __init__(self, gold, elixir, builders=2):
        self.gold = gold
        self.elixir = elixir
        self.builders = builders
        self.menu_checks = 0

    def grab(self):
        import numpy as np
        return np.zeros((732, 860, 3), np.uint8)

    def read_loot(self, screen=None):
        return self.gold, self.elixir, None

    def get_loot_bar_fill_ratios(self, screen=None):
        return {'gold': min(1.0, self.gold / self.CAPACITY['gold']),
                'elixir': min(1.0, self.elixir / self.CAPACITY['elixir']),
                'dark': 0.0}

    def read_builders_free(self, screen=None, region=None):
        return self.builders

    def match_template(self, *a, **k):
        return None

    def match_template_region(self, *a, **k):
        return None


def run(gold, elixir, builders=2):
    buf = io.StringIO()
    searched = {'n': 0}
    real = walls.find_wall_entry

    def spy(*a, **k):
        searched['n'] += 1
        return False

    walls.find_wall_entry = spy
    walls._no_walls_until = 0.0
    try:
        with contextlib.redirect_stdout(buf):
            walls.upgrade_walls(StubADB(), StubVision(gold, elixir, builders),
                                stats=None, cfg={'WALL_START_FILL_PERCENT': 90,
                                                 'WALL_STOP_FILL_PERCENT': 5})
    finally:
        walls.find_wall_entry = real
    return buf.getvalue(), searched['n']


# The exact case from the user's log: 4,783,790 gold / 3,163,427 elixir at 90% start.
out, searches = run(4_783_790, 3_163_427)
check('below the start level -> "Insufficient loot" is logged',
      'Insufficient loot for wall upgrades' in out)
check('below the start level -> no wall search was run', searches == 0, f'{searches} searches')
check('below the start level -> does NOT log "Wall upgrades finished"',
      'Wall upgrades finished' not in out, out.strip().splitlines()[-1] if out.strip() else '')
check('below the start level -> no "wall upgrade(s) this cycle"',
      'wall upgrade(s) this cycle' not in out)

# 0 is a real balance, not "unreadable": it must not be treated as a failed read.
out0, searches0 = run(0, 0)
check('a 0 balance still reaches the "Insufficient loot" branch, not "Could not read"',
      'Insufficient loot' in out0 and 'Could not read the storages' not in out0)
check('a 0 balance still logs no "finished"', 'Wall upgrades finished' not in out0)

# Above the start level: the wall search runs. It finds nothing, so it must say so and the
# "finished" line is allowed but must carry the "no upgrade made" note.
out_hi, searches_hi = run(15_000_000, 16_000_000)
check('above the start level -> the wall search runs', searches_hi >= 1, f'{searches_hi} searches')
check('above the start level -> logs the no-wall recheck',
      'No upgradeable walls' in out_hi, out_hi.strip().splitlines()[-1] if out_hi.strip() else '')
check('above the start level -> "finished" says no upgrade was made',
      'Wall upgrades finished (no upgrade made)' in out_hi)
check('above the start level -> never claims a wall upgrade happened',
      'wall upgrade(s) this cycle' not in out_hi)


print()
print(f'RESULT: {len(PASS)} passed, {len(FAIL)} failed')
for f in FAIL:
    print('   FAILED:', f)
sys.exit(0 if not FAIL else 1)
