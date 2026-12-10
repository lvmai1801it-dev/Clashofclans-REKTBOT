#!/usr/bin/env python3
"""Phase 5 Task D + E: REAL ADB read-only checks and vision/OCR latency profiling.

Read-only by construction: devices, wm size/density, screencap, and pure-Vision analysis of
the captured frame. No taps, no settings changes, no server restarts, no game actions.

  .venv/Scripts/python.exe -u tools/live_adb_check.py [--port 21523] [--samples 12]
Writes  reports/runtime_adb_metrics.json  and prints a summary.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'source'))

OUT = ROOT / 'reports' / 'runtime_adb_metrics.json'


def timed(func, repeats, warmup=2):
    for _ in range(warmup):
        func()
    samples = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        func()
        samples.append(round((time.perf_counter() - t0) * 1000, 2))
    ordered = sorted(samples)
    return {'n': repeats, 'samples_ms': samples,
            'median_ms': round(statistics.median(ordered), 2),
            'p95_ms': ordered[min(len(ordered) - 1, round(0.95 * len(ordered)) - 1)],
            'min_ms': ordered[0], 'max_ms': ordered[-1],
            'spread_pct': round((ordered[-1] - ordered[0]) / max(ordered[0], 0.01) * 100, 1)}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description='Real ADB read-only checks (Phase 5 Task D/E)')
    parser.add_argument('--port', default='21523')
    parser.add_argument('--samples', type=int, default=12)
    args = parser.parse_args(argv)

    from emulator import adb
    import psutil
    from vision import vision as vision_mod
    results = {'generated': time.strftime('%Y-%m-%d %H:%M:%S'),
               'mode': 'read-only', 'port': args.port}

    adb.set_host('127.0.0.1')
    adb.set_port(args.port)

    # ---- device discovery + selection
    t0 = time.perf_counter()
    devices = adb.get_connected_devices()
    results['devices'] = devices
    if not devices:
        # No emulator reachable: NOT_RUN, not a failure (the user's emulator may be off).
        results['verdict'] = 'NOT_RUN'
        results['note'] = 'No ADB device reachable at the selected port; nothing was touched.'
        OUT.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding='utf-8')
        print('[adb-check] NOT_RUN: no ADB device reachable; nothing was touched.')
        print(f'[adb-check] report -> {OUT.relative_to(ROOT)}')
        return 0
    results['device_discovery_ms'] = round((time.perf_counter() - t0) * 1000, 2)
    results['selected_target'] = adb.get_target_addr()

    target = adb.get_active_target()      # resolves + caches (one probe)
    results['active_target'] = target
    results['target_matches_selection'] = target in devices or adb._device_matches_port(
        target, args.port)

    # ---- resolution / DPI (read)
    size = adb.adb(['shell', 'wm', 'size']).strip()
    density = adb.adb(['shell', 'wm', 'density']).strip()
    results['wm_size'] = size
    results['wm_density'] = density

    # ---- cache hit / miss (adb.py owns the cache; set_cached_target is the API)
    adb.set_cached_target(target)
    hit = timed(lambda: adb.get_active_target(), 20, warmup=0)
    results['cache_hit'] = hit
    adb._CACHED_TARGET = None             # invalidate: next call must probe again
    miss = timed(lambda: adb.get_active_target(), 5, warmup=0)
    results['cache_miss'] = miss
    results['cache_hit_faster_than_miss_x'] = round(
        miss['median_ms'] / max(hit['median_ms'], 0.01), 1)

    # ---- screenshot latency (exec-out screencap -p; read-only)
    shot = timed(lambda: adb.screenshot(), args.samples, warmup=2)
    results['screenshot'] = shot

    # ---- vision / OCR / template-match latency on the REAL frame
    vision = vision_mod.Vision(display_size=(860, 732))
    frame = adb.screenshot()
    results['frame_shape'] = list(frame.shape) if frame is not None else None
    if frame is None:
        print('[adb-check] no frame from the device; skipping vision metrics')
        OUT.write_text(json.dumps(results, indent=1), encoding='utf-8')
        print(json.dumps({k: v for k, v in results.items()
                          if k not in ('devices',)}, indent=1))
        return 0
    gray = vision_mod.cv2.cvtColor(frame, vision_mod.cv2.COLOR_BGR2GRAY)
    tpl = vision.templates.get('home_battle') or next(iter(vision.templates.values()))['img']
    results['vision_is_home_village'] = timed(lambda: vision.is_home_village(frame), 10)
    results['vision_read_loot_ocr'] = timed(lambda: vision.read_loot(frame), 5, warmup=1)
    results['template_match_single'] = timed(
        lambda: vision_mod.cv2.matchTemplate(gray, tpl, vision_mod.cv2.TM_CCOEFF_NORMED).max(), 10)
    loot = vision.read_loot(frame)
    results['loot_read_once'] = {'gold': loot[0], 'elixir': loot[1], 'dark': loot[2],
                                 'note': 'OCR of the live HUD (read-only, no action taken)'}

    # ---- process resources for this measurement run
    proc = psutil.Process()
    results['process'] = {'rss_mb': round(proc.memory_info().rss / 1e6, 1),
                          'threads_py': len(__import__('threading').enumerate()),
                          'threads_os': proc.num_threads(),
                          'cpu_times_s': [round(x, 3) for x in proc.cpu_times()]}

    OUT.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'[adb-check] report -> {OUT.relative_to(ROOT)}')
    print(json.dumps({k: v for k, v in results.items() if k != 'devices'}, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
