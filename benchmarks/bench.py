#!/usr/bin/env python3
"""Offline benchmarks for the Engineering Harness.

Measures data and image processing only: no emulator, no game, no network. It reports median
and p95 over several runs together with the environment, so a number can always be traced to a
machine and a version. Nothing here claims a speed-up; it only records what is measured.

  python benchmarks/bench.py                 # default repeats
  python benchmarks/bench.py --repeats 15
  python benchmarks/bench.py --only audit
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'source'))
sys.path.insert(0, str(ROOT / 'tools'))

import audit                          # noqa: E402
from profiles import config_manager   # noqa: E402
import vision as vision_mod           # noqa: E402

REPORTS = ROOT / 'reports'


def timed(func, repeats: int) -> dict:
    samples = []
    result = None
    for _ in range(repeats):
        start = time.perf_counter()
        result = func()
        samples.append((time.perf_counter() - start) * 1000.0)
    samples.sort()
    return {
        'repeats': repeats,
        'median_ms': round(statistics.median(samples), 3),
        'p95_ms': round(samples[min(len(samples) - 1, int(round(0.95 * len(samples))) - 1)], 3),
        'min_ms': round(samples[0], 3),
        'max_ms': round(samples[-1], 3),
        '_result': result,
    }


def bench_audit_index(repeats: int) -> dict:
    measured = timed(lambda: audit.load_modules(), repeats)
    modules, symbols = measured.pop('_result')
    measured['detail'] = {'modules': len(modules), 'symbols': len(symbols)}
    return measured


def bench_duplicates(repeats: int) -> dict:
    modules, symbols = audit.load_modules()
    measured = timed(lambda: audit.find_duplicates(symbols, 0.85), repeats)
    found = measured.pop('_result')
    measured['detail'] = {
        'identical': len(found['identical']),
        'renamed': len(found['renamed']),
        'near': len(found['near']),
    }
    return measured


def bench_bar_ratio(repeats: int) -> dict:
    vision = vision_mod.Vision(display_size=(860, 732))
    frame = np.zeros((732, 860, 3), dtype=np.uint8)
    hue = 26
    hsv = np.zeros((732, 860, 3), dtype=np.uint8)
    hsv[17:22, 655:838] = (hue, 230, 235)
    frame = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
    measured = timed(lambda: vision.get_loot_bar_fill_ratios(frame), repeats)
    measured.pop('_result')
    measured['detail'] = {'frame': '860x732', 'bars': 3}
    return measured


def bench_template_match(repeats: int) -> dict:
    rng = np.random.default_rng(7)
    screen = rng.integers(0, 255, (732, 860), dtype=np.uint8)
    template = screen[300:340, 400:440].copy()
    measured = timed(
        lambda: cv2.matchTemplate(screen, template, cv2.TM_CCOEFF_NORMED).max(), repeats)
    measured.pop('_result')
    measured['detail'] = {'screen': '860x732', 'template': '40x40'}
    return measured


def bench_config_io(repeats: int) -> dict:
    def round_trip():
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(config_manager, 'BASE_DIR', tmp):
                cm = config_manager.ConfigManager()
                cm.save(cm.load(), None)
                return cm.load()

    measured = timed(round_trip, max(3, repeats // 3))
    measured.pop('_result')
    measured['detail'] = {'scope': 'temp folder, global config only'}
    return measured


BENCHES = {
    'audit-index': ('Đọc và lập chỉ mục toàn bộ source (AST)', bench_audit_index),
    'audit-duplicates': ('Phát hiện trùng lặp (3 tầng)', bench_duplicates),
    'vision-bar-ratio': ('Đo % thanh tài nguyên HUD', bench_bar_ratio),
    'cv2-template-match': ('Template matching trên khung 860x732', bench_template_match),
    'config-io': ('Đọc/ghi config qua file tạm', bench_config_io),
}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description='Offline benchmarks (read-only)')
    parser.add_argument('--repeats', type=int, default=9)
    parser.add_argument('--only', default='')
    args = parser.parse_args(argv)

    selected = {name: item for name, item in BENCHES.items()
                if not args.only or name in args.only.split(',')}

    results = {}
    for name, (label, func) in selected.items():
        print(f'[bench] {name} ...', flush=True)
        results[name] = func(args.repeats)
        results[name]['label'] = label

    env = {
        'generated': time.strftime('%Y-%m-%d %H:%M:%S'),
        'python': sys.version.split()[0],
        'platform': platform.platform(),
        'processor': platform.processor() or platform.machine(),
        'cpu_count': __import__('os').cpu_count(),
        'numpy': np.__version__,
        'opencv': cv2.__version__,
        'repeats': args.repeats,
        'note': 'Số đo trên máy này; không so sánh với máy khác khi chưa đo lại.',
    }

    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / 'benchmark.json').write_text(
        json.dumps({'environment': env, 'results': results}, ensure_ascii=False, indent=1),
        encoding='utf-8')

    lines = ['# Engineering Harness V1.0 — Benchmark offline', '']
    lines.append('Chỉ đo xử lý dữ liệu và ảnh. Không có game, emulator hay mạng. '
                 'Median và p95 tính trên các lần chạy bên dưới.')
    lines.append('')
    lines.append('| Chỉ số | Giá trị |')
    lines.append('|---|---|')
    for key in ('python', 'platform', 'processor', 'cpu_count', 'numpy', 'opencv', 'repeats'):
        lines.append(f'| {key} | {env[key]} |')
    lines.append('')
    lines.append('| Benchmark | Mô tả | Lần chạy | Median (ms) | p95 (ms) | Min | Max |')
    lines.append('|---|---|---|---|---|---|---|')
    for name, data in results.items():
        lines.append(f"| `{name}` | {data['label']} | {data['repeats']} | "
                     f"{data['median_ms']} | {data['p95_ms']} | {data['min_ms']} | "
                     f"{data['max_ms']} |")
    lines.append('')
    for name, data in results.items():
        if 'detail' in data:
            lines.append(f"- `{name}`: {json.dumps(data['detail'], ensure_ascii=False)}")
    lines.append('')
    lines.append('*Sinh bởi `benchmarks/bench.py`. Máy và phiên bản thư viện đi kèm ở trên để '
                 'lần đo sau so sánh được.*')
    (REPORTS / 'BENCHMARK.md').write_text('\n'.join(lines), encoding='utf-8')

    for name, data in results.items():
        print(f"[bench] {name}: median={data['median_ms']} ms  p95={data['p95_ms']} ms  "
              f"n={data['repeats']}")
    print(f'[bench] report -> {(REPORTS / "BENCHMARK.md").relative_to(ROOT)}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
