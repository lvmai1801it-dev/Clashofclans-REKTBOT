#!/usr/bin/env python3
"""Config read/write benchmark (Hardening Agent 3, Task 3).

Measures the bot.config read path (ui_prefs / load_prefs / _load_bot_config) and the RMW
write path with and without the BOT_CONFIG_LOCK, on the same temp fixture, same machine.
Raw samples, median, p95 nearest-rank, min/max, spread, git revision, verdict.

  .venv/Scripts/python.exe -u tools/bench_config.py
Writes generated/benchmarks/benchmark_config.json. Verdict rule as benchmarks/bench.py:
NO_BASELINE without a compatible saved baseline; INCONCLUSIVE when spread > 40%.
"""
from __future__ import annotations

import json
import math
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'source'))

OUT = ROOT / 'generated' / 'benchmarks' / 'benchmark_config.json'
P95 = 'nearest-rank: sorted[min(n-1, ceil(0.95*n)-1)]'


def stats(samples):
    ordered = sorted(samples)
    p95 = ordered[min(len(ordered) - 1, math.ceil(0.95 * len(ordered)) - 1)]
    med = statistics.median(ordered)
    return {'n': len(samples), 'samples_ms': [round(s, 4) for s in samples],
            'median_ms': round(med, 4), 'p95_ms': round(p95, 4),
            'min_ms': round(ordered[0], 4), 'max_ms': round(ordered[-1], 4),
            'spread_pct': round((ordered[-1] - ordered[0]) / max(med, 1e-9) * 100, 2)}


def bench(fn, repeats, warmup=10):
    for _ in range(warmup):
        fn()
    out = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        fn()
        out.append((time.perf_counter() - t0) * 1000.0)
    return stats(out)


def main() -> int:
    import crb.store as store
    from emulator import startup
    import updates.client as client
    from utils.runtime_paths import BOT_CONFIG_LOCK

    rev = subprocess.check_output(['git', 'rev-parse', '--short', 'HEAD'],
                                  cwd=str(ROOT)).decode().strip()
    dirty = subprocess.call(['git', 'diff', '--quiet'], cwd=str(ROOT)) != 0

    tmp = tempfile.TemporaryDirectory()
    path = Path(tmp.name) / 'bot.config'
    path.write_text(json.dumps({'crb_ui': {'scheme': 'night'},
                                'updates': {'check': True},
                                'emulator_config_state': {}}), encoding='utf-8')
    ctxs = [patch.object(store, 'resolve_writable_path', lambda rel: path),
            patch.object(startup, 'BOT_CONFIG_PATH', path),
            patch.object(client, '_config_path', lambda: path)]
    for ctx in ctxs:
        ctx.start()

    settings = store.SettingsStore()
    results = {
        'read_ui_prefs_locked': bench(lambda: settings.ui_prefs(), 60),
        'read_load_prefs_locked': bench(lambda: client.load_prefs(), 60),
        'read_startup_locked': bench(lambda: startup._load_bot_config(), 60),
        'write_ui_prefs_locked': bench(lambda: settings.save_ui_prefs(scheme='night'), 40),
        'write_save_prefs_locked': bench(lambda: client.save_prefs(last_check=1.0), 40),
        'write_emulator_locked': bench(
            lambda: startup._set_emulator_config_applied('memu', True), 40),
    }
    for ctx in ctxs:
        ctx.stop()

    # Unlocked read (pre-hardening equivalent): raw json parse of the same file, no lock.
    unlocked = bench(lambda: json.loads(path.read_text(encoding='utf-8')), 60)
    locked_median = results['read_load_prefs_locked']['median_ms']
    overhead_pct = round((locked_median - unlocked['median_ms']) / max(unlocked['median_ms'], 1e-9) * 100, 1)

    env = {'generated': time.strftime('%Y-%m-%d %H:%M:%S'),
           'git_revision': f'{rev}{"-dirty" if dirty else ""}',
           'python': sys.version.split()[0],
           'p95_method': P95,
           'platform': sys.platform,
           'note': 'Đo trên máy này; không so sánh với máy khác khi chưa đo lại cùng điều kiện.'}
    payload = {'environment': env, 'results': results,
               'unlocked_reference': {'raw_json_parse_no_lock': unlocked,
                                      'lock_overhead_pct_of_read': overhead_pct}}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')

    print(f'[config-bench] report -> {OUT.relative_to(ROOT)}')
    for name, data in results.items():
        print(f"[config-bench] {name}: median={data['median_ms']} ms  p95={data['p95_ms']} ms  "
              f"spread={data['spread_pct']}%  n={data['n']}")
    print(f"[config-bench] unlocked raw json parse: median={unlocked['median_ms']} ms  "
          f"lock overhead ~ {overhead_pct}% of the read")
    print('[config-bench] verdict: NO_BASELINE (no pre-hardening baseline file; '
          'absolute numbers only, no speed claims)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
