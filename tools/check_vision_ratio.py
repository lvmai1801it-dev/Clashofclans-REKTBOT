"""Validate vision.get_loot_bar_fill_ratios() on the real saved frames."""
import sys

sys.path.insert(0, r'F:\ForkCOC\Clashofclans-REKTBOT\source')

import cv2

from core import control
control.BotControl.running = True
from emulator import adb
from vision import vision as vision_mod
adb.set_host('127.0.0.1')
adb.set_port(21523)
adb._CACHED_TARGET = '127.0.0.1:21523'

v = vision_mod.Vision(display_size=(860, 732))

FRAMES = [
    ('MaiCongChua A', (6_349_960, 12_824_709, 310_000),
     r'F:\ForkCOC\Clashofclans-REKTBOT\runtime\logs\live_switch_before_1796588153.png'),
    ('MaiCongChua B', (7_529_739, 14_098_855, 310_000),
     r'F:\ForkCOC\Clashofclans-REKTBOT\runtime\logs\recovered_1796588580.png'),
    ('MaiIT001', (5_443_466, 721_483, 148_864),
     r'F:\ForkCOC\Clashofclans-REKTBOT\runtime\logs\live_preflight_frame.png'),
]

lines = []
seen = {}
for tag, amounts, path in FRAMES:
    img = cv2.imread(path)
    ratios = v.get_loot_bar_fill_ratios(img)
    lines.append(f'=== {tag}')
    for name, amount in zip(('gold', 'elixir', 'dark'), amounts):
        r = ratios[name]
        cap = amount / r if r > 0.03 else 0
        lines.append(f'  {name:6s} {amount:>10,} -> {r:6.1%}  implied cap={cap:,.0f}')
        seen.setdefault((tag.split()[0], name), []).append((amount, r))
    lines.append('')

lines.append('--- monotonic same account ---')
for key, vals in seen.items():
    if len(vals) > 1:
        ok = all(b[1] > a[1] for a, b in zip(vals, vals[1:]))
        lines.append(f'{key}: {["{:,.0f}->{:.1%}".format(a, r) for a, r in vals]} '
                     f'{"OK" if ok else "BAD"}')

with open(r'C:\Users\PC\AppData\Local\Temp\vision_ratio.txt', 'w', encoding='utf-8') as f:
    f.write('\n'.join(lines))
