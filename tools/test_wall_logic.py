"""Probe the wall loop for logic holes.

Drives the REAL walls.upgrade_walls() with a scripted Vision so every branch is reachable,
and records what the loop did: how many finds, how many purchases, and which resource.

Run:  .venv\\Scripts\\python.exe -u tools/test_wall_logic.py
"""
import contextlib
import io
import sys

sys.path.insert(0, r'F:\ForkCOC\Clashofclans-REKTBOT\source')

import walls

PASS, FAIL = [], []


def check(name, cond, detail=''):
    (PASS if cond else FAIL).append(name)
    print(f'{"PASS" if cond else "FAIL"}  {name}' + (f'  [{detail}]' if detail else ''))


class StubADB:
    def __init__(self):
        self.taps = []

    def tap(self, *a):
        self.taps.append(a)

    def swipe(self, *a, **k):
        pass

    def back(self):
        pass


class ScriptedVision:
    """Serves a queue of (gold, elixir) balances; each purchase lowers the resource it spent."""

    def __init__(self, balances, cost=3_000_000, builders=2, capacity=None):
        self.balances = list(balances)
        self.cost = cost
        self.builders = builders
        self.spent = {'gold': 0, 'elixir': 0}
        self.capacity = capacity or {'gold': 16_000_000, 'elixir': 17_000_000}

    def current(self):
        gold, elixir = self.balances[0]
        return gold - self.spent['gold'], elixir - self.spent['elixir']

    def charge(self, resource):
        self.spent[resource] += self.cost

    def grab(self):
        import numpy as np
        return np.zeros((732, 860, 3), np.uint8)

    def read_loot(self, screen=None):
        gold, elixir = self.current()
        return gold, elixir, 0

    def read_builders_free(self, screen=None, region=None):
        return self.builders

    def match_template(self, *a, **k):
        return None

    def match_template_region(self, *a, **k):
        return None

    def get_loot_bar_fill_ratios(self, screen=None):
        # The wall logic reads the fill % from the HUD bars. Model the bar as
        # amount / capacity so a test can drive the percentage through the amounts.
        gold, elixir = self.current()
        cap = self.capacity
        return {'gold': max(0.0, min(1.0, gold / cap['gold'])),
                'elixir': max(0.0, min(1.0, elixir / cap['elixir'])),
                'dark': 0.0}


def run(balances, cost=3_000_000, cfg=None, find_results=None):
    v = ScriptedVision(balances, cost=cost)
    adb = StubADB()
    find_seq = list(find_results or [])
    calls = {'find': 0, 'perform': 0, 'performed': []}

    real_find = walls.find_wall_entry
    real_perform = walls.perform_wall_upgrade

    def find_spy(*a, **k):
        calls['find'] += 1
        if find_seq:
            return find_seq.pop(0)
        return True

    def perform_spy(dev, vis, st, use_gold, use_elixir):
        calls['perform'] += 1
        calls['performed'].append('gold' if use_gold else 'elixir')
        v.charge('gold' if use_gold else 'elixir')
        return 'upgraded'

    walls.find_wall_entry = find_spy
    walls.perform_wall_upgrade = perform_spy
    walls._no_walls_until = 0.0
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            walls.upgrade_walls(adb, v, stats=None, cfg=cfg or {
                'WALL_START_FILL_PERCENT': 90, 'WALL_STOP_FILL_PERCENT': 5})
    finally:
        walls.find_wall_entry = real_find
        walls.perform_wall_upgrade = real_perform
    return buf.getvalue(), calls, adb


# ---- 1. both resources above the start level: each gets walls, then hands over --------
# gold 15M / 17M cap, elixir 16.5M / 17M cap: both >= 90%. Both must be spent from.
out, calls, adb = run(
    balances=[(15_000_000, 16_500_000)],
    cost=3_000_000,
    cfg={'WALL_START_FILL_PERCENT': 90, 'WALL_STOP_FILL_PERCENT': 5,
         'WALL_START_FILL_PERCENT': 90, 'WALL_STOP_FILL_PERCENT': 5})
check('1a both-eligible: both resources are spent from',
      set(calls['performed']) == {'gold', 'elixir'},
      f"performed={calls['performed']}")
check('1b both-eligible: stops at the reserve instead of draining',
      0 < calls['perform'] < walls.MAX_WALL_UPGRADES_PER_VISIT,
      f"perform={calls['perform']}")

# ---- 2. the per-visit safety cap ------------------------------------------------------
class Jitter:
    """Every read is a little lower, so the loop always thinks another wall is affordable."""

    def __init__(self):
        self.gold = 15_000_000
        self.capacity = {'gold': 16_000_000, 'elixir': 17_000_000}

    def grab(self):
        import numpy as np
        return np.zeros((732, 860, 3), np.uint8)

    def read_loot(self, screen=None):
        return self.gold, 0, 0

    def get_loot_bar_fill_ratios(self, screen=None):
        # The bar stays near-full the whole time: 1 gold per wall never moves it.
        return {'gold': min(1.0, self.gold / self.capacity['gold']),
                'elixir': 0.0, 'dark': 0.0}

    def match_template(self, *a, **k):
        return None

    def match_template_region(self, *a, **k):
        return None


v = Jitter()
bought = {'n': 0}
real_find, real_perform = walls.find_wall_entry, walls.perform_wall_upgrade
walls.find_wall_entry = lambda *a, **k: True


def perform_jitter(dev, vis, st, use_gold, use_elixir):
    bought['n'] += 1
    v.gold -= 1              # a "wall" that costs 1 gold: the bar barely moves
    return 'upgraded'


walls.perform_wall_upgrade = perform_jitter
walls._no_walls_until = 0.0
buf = io.StringIO()
try:
    with contextlib.redirect_stdout(buf):
        walls.upgrade_walls(StubADB(), v, stats=None,
                            cfg={'WALL_START_FILL_PERCENT': 90, 'WALL_STOP_FILL_PERCENT': 5})
finally:
    walls.find_wall_entry = real_find
    walls.perform_wall_upgrade = real_perform
out = buf.getvalue()
check('2a OCR jitter cannot drain a storage in one visit',
      bought['n'] == walls.MAX_WALL_UPGRADES_PER_VISIT, f"bought={bought['n']}")
check('2b the cap is logged', 'upgrade cap for this visit' in out)

# ---- 3. unreadable counter is shown as unreadable, not as 0 --------------------------
class HalfUnreadable:
    def grab(self):
        import numpy as np
        return np.zeros((732, 860, 3), np.uint8)

    def read_loot(self, screen=None):
        return None, 12_000_000, None

    def match_template(self, *a, **k):
        return None

    def match_template_region(self, *a, **k):
        return None


buf = io.StringIO()
walls._no_walls_until = 0.0
with contextlib.redirect_stdout(buf):
    walls.upgrade_walls(StubADB(), HalfUnreadable(), stats=None,
                        cfg={'WALL_START_FILL_PERCENT': 90, 'WALL_STOP_FILL_PERCENT': 5})
out = buf.getvalue()
check('3a an unreadable gold counter is not printed as "0"',
      'gold unreadable' in out and 'gold 0,' not in out, out.strip().splitlines()[1])


# ---- 4. a collector ticking during a purchase must not cancel the other resource -----
class Ticking:
    """gold 94% and elixir 94% eligible. A gold mine ticks +5k during the gold purchase, so
    gold reads HIGHER afterwards. Elixir must still be spent."""

    def __init__(self):
        self.reads = 0
        self.elixir_spent = 0

    def grab(self):
        import numpy as np
        return np.zeros((732, 860, 3), np.uint8)

    def _amounts(self):
        if self.reads <= 1:
            return 15_000_000, 16_000_000
        return 15_005_000, 16_000_000 - self.elixir_spent

    def read_loot(self, screen=None):
        self.reads += 1
        gold, elixir = self._amounts()
        return gold, elixir, 0

    def get_loot_bar_fill_ratios(self, screen=None):
        gold, elixir = self._amounts()
        return {'gold': min(1.0, gold / 16_000_000),
                'elixir': min(1.0, elixir / 17_000_000),
                'dark': 0.0}

    def match_template(self, *a, **k):
        return None

    def match_template_region(self, *a, **k):
        return None


v = Ticking()
performed = []
real_find, real_perform = walls.find_wall_entry, walls.perform_wall_upgrade
walls.find_wall_entry = lambda *a, **k: True


def perform_tick(dev, vis, st, use_gold, use_elixir):
    performed.append('gold' if use_gold else 'elixir')
    if use_elixir:
        v.elixir_spent += 2_000_000
    return 'upgraded'


walls.perform_wall_upgrade = perform_tick
walls._no_walls_until = 0.0
buf = io.StringIO()
try:
    with contextlib.redirect_stdout(buf):
        walls.upgrade_walls(StubADB(), v, stats=None,
                            cfg={'WALL_START_FILL_PERCENT': 90, 'WALL_STOP_FILL_PERCENT': 5,
                                 'WALL_START_FILL_PERCENT': 90, 'WALL_STOP_FILL_PERCENT': 5})
finally:
    walls.find_wall_entry = real_find
    walls.perform_wall_upgrade = real_perform
out = buf.getvalue()
check('4a a rising counter skips only that resource, the other still spends',
      performed[:2] == ['gold', 'elixir'], f'performed={performed}')
check('4b the skip is explained in the log', 'moving on to the other resource' in out)

print()
print(f'RESULT: {len(PASS)} passed, {len(FAIL)} failed')
for f in FAIL:
    print('   FAILED:', f)
sys.exit(0 if not FAIL else 1)
