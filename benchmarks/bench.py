#!/usr/bin/env python3
"""Offline benchmarks for the Engineering Harness.

Measures data, AST, and image processing only: no emulator, no game, no network.
Reports raw samples, median, p95 (nearest-rank), min/max, spread/IQR, OpenCV thread count,
input fixture identities, git revision, and regression verdicts (PASS / REGRESSION /
INCONCLUSIVE / NOT_RUN).

Usage:
  python benchmarks/bench.py                         # full mode (adaptive repeats)
  python benchmarks/bench.py --mode quick            # quick local measurement
  python benchmarks/bench.py --only vision-bar-ratio # partial run (does not overwrite BENCHMARK.md)
  python benchmarks/bench.py --repeats 35            # override repeats (adaptive scaling for slow benches)
"""

from __future__ import annotations

import argparse
import json
import math
import os
import platform
import statistics
import subprocess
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
from vision import vision as vision_mod  # noqa: E402

REPORTS = ROOT / 'generated' / 'benchmarks'
BASELINE_FILE = REPORTS / 'benchmark_baseline.json'
P95_METHOD = 'nearest-rank: sorted[min(n - 1, ceil(0.95 * n) - 1)]'


def _git_revision() -> str:
    try:
        rev = subprocess.check_output(
            ['git', 'rev-parse', '--short', 'HEAD'], cwd=str(ROOT), stderr=subprocess.DEVNULL
        ).decode('utf-8', errors='replace').strip()
        dirty = subprocess.call(
            ['git', 'diff', '--quiet'], cwd=str(ROOT), stderr=subprocess.DEVNULL
        ) != 0
        return f'{rev}{"-dirty" if dirty else ""}'
    except Exception:
        return 'unknown'


def _percentile_nearest_rank(sorted_samples: list[float], pct: float) -> float:
    n = len(sorted_samples)
    idx = min(n - 1, max(0, math.ceil(pct * n) - 1))
    return sorted_samples[idx]


def timed(func, repeats: int, *, warmup: int = 1) -> dict:
    for _ in range(warmup):
        func()
    samples: list[float] = []
    result = None
    for _ in range(repeats):
        start = time.perf_counter()
        result = func()
        samples.append(round((time.perf_counter() - start) * 1000.0, 4))
    ordered = sorted(samples)
    med = statistics.median(ordered)
    p95 = _percentile_nearest_rank(ordered, 0.95)
    q25 = _percentile_nearest_rank(ordered, 0.25)
    q75 = _percentile_nearest_rank(ordered, 0.75)
    spread_pct = ((ordered[-1] - ordered[0]) / med * 100.0) if med > 0 else 0.0
    return {
        'repeats': repeats,
        'warmup': warmup,
        'samples_ms': samples,
        'median_ms': round(med, 3),
        'p95_ms': round(p95, 3),
        'min_ms': round(ordered[0], 3),
        'max_ms': round(ordered[-1], 3),
        'iqr_ms': round(q75 - q25, 3),
        'spread_pct': round(spread_pct, 2),
        '_result': result,
    }


def bench_audit_index(repeats: int, *, warmup: int) -> dict:
    measured = timed(audit.load_modules, repeats, warmup=warmup)
    modules, symbols = measured.pop('_result')
    measured['fixture'] = f'source/ ({len(modules)} modules, {len(symbols)} symbols)'
    measured['detail'] = {'modules': len(modules), 'symbols': len(symbols)}
    return measured


def bench_function_duplicates(repeats: int, *, warmup: int) -> dict:
    _modules, symbols = audit.load_modules()
    measured = timed(lambda: audit.find_duplicates(symbols, 0.85), repeats, warmup=warmup)
    found = measured.pop('_result')
    measured['fixture'] = f'symbols={len(symbols)} min_similarity=0.85'
    measured['detail'] = {
        'identical': len(found['identical']),
        'renamed': len(found['renamed']),
        'near': len(found['near']),
    }
    return measured


def bench_block_duplicates(repeats: int, *, warmup: int) -> dict:
    modules, _symbols = audit.load_modules()
    measured = timed(
        lambda: audit.find_block_duplicates(modules, min_stmts=4, min_nodes=30, min_similarity=0.85),
        repeats, warmup=warmup,
    )
    found = measured.pop('_result')
    measured['fixture'] = f'modules={len(modules)} min_stmts=4 min_nodes=30'
    measured['detail'] = {
        'suites_scanned': found['suites_scanned'],
        'groups': len(found['groups']),
        'incomplete': found['incomplete'],
    }
    return measured


def bench_full_audit(repeats: int, *, warmup: int) -> dict:
    def run_once():
        modules, symbols = audit.load_modules()
        cycles = audit.strongly_connected(modules)
        upward = audit.upward_edges(modules)
        dups = audit.find_duplicates(symbols, 0.85)
        bdups = audit.find_block_duplicates(modules, min_stmts=4, min_nodes=30, min_similarity=0.85)
        unused = audit.unused_imports(modules, symbols)
        dead = audit.dead_code(symbols, modules)
        state = audit.analyze_state_ownership(modules)
        cfg = audit.config_ownership_details(modules)
        return len(modules), len(dups['near']), len(bdups['groups']), len(cycles) + len(upward) + len(unused) + len(dead), len(state['shared']), cfg['total_reads']

    measured = timed(run_once, repeats, warmup=warmup)
    n_mod, n_near, n_blk, _, n_state, cfg_reads = measured.pop('_result')
    measured['fixture'] = f'full source/ ({n_mod} modules)'
    measured['detail'] = {
        'modules': n_mod, 'near': n_near, 'block_groups': n_blk,
        'shared_state': n_state, 'config_reads': cfg_reads,
    }
    return measured


def bench_bar_ratio(repeats: int, *, warmup: int) -> dict:
    vision = vision_mod.Vision(display_size=(860, 732))
    hsv = np.zeros((732, 860, 3), dtype=np.uint8)
    hsv[17:22, 655:838] = (26, 230, 235)
    frame = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
    measured = timed(lambda: vision.get_loot_bar_fill_ratios(frame), repeats, warmup=warmup)
    measured.pop('_result')
    measured['fixture'] = 'synthetic HSV frame 860x732'
    measured['detail'] = {'frame': '860x732', 'bars': 3}
    return measured


def bench_template_match(repeats: int, *, warmup: int) -> dict:
    rng = np.random.default_rng(7)
    screen = rng.integers(0, 255, (732, 860), dtype=np.uint8)
    template = screen[300:340, 400:440].copy()
    measured = timed(
        lambda: cv2.matchTemplate(screen, template, cv2.TM_CCOEFF_NORMED).max(),
        repeats, warmup=warmup,
    )
    measured.pop('_result')
    measured['fixture'] = 'rng(seed=7) 860x732 + template 40x40'
    measured['detail'] = {'screen': '860x732', 'template': '40x40'}
    return measured


def bench_config_io(repeats: int, *, warmup: int) -> dict:
    def round_trip():
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(config_manager, 'BASE_DIR', tmp):
                cm = config_manager.ConfigManager()
                cm.save(cm.load(), None)
                return cm.load()

    measured = timed(round_trip, repeats, warmup=warmup)
    measured.pop('_result')
    measured['fixture'] = 'tempdir global ConfigManager load/save/load'
    measured['detail'] = {'scope': 'temp folder, global config only'}
    return measured


# (label, cost_tier, func) where cost_tier is 'fast' or 'slow'
BENCHES = {
    'audit-index': ('Đọc và lập chỉ mục toàn bộ source (AST)', 'slow', bench_audit_index),
    'function-duplicates': ('Phát hiện trùng lặp cấp hàm (3 tầng)', 'slow', bench_function_duplicates),
    'block-duplicates': ('Phát hiện trùng lặp khối lệnh (Block clones)', 'slow', bench_block_duplicates),
    'full-audit': ('Toàn bộ pipeline phân tích audit (không ghi file)', 'slow', bench_full_audit),
    'vision-bar-ratio': ('Đo % thanh tài nguyên HUD', 'fast', bench_bar_ratio),
    'cv2-template-match': ('Template matching trên khung 860x732', 'fast', bench_template_match),
    'config-io': ('Đọc/ghi config qua file tạm', 'fast', bench_config_io),
}


def evaluate_verdict(name: str, data: dict | None, baseline_entry: dict | None) -> dict:
    """Classify benchmark result into PASS / REGRESSION / INCONCLUSIVE / NOT_RUN."""
    if data is None:
        return {'verdict': 'NOT_RUN', 'review_signal': False, 'delta_pct': None,
                'reason': 'Benchmark không nằm trong phạm vi chạy.'}
    spread = data['spread_pct']
    if data['repeats'] < 3 or spread > 40.0:
        return {'verdict': 'INCONCLUSIVE', 'review_signal': False, 'delta_pct': None,
                'reason': f'Dao động môi trường lớn (spread={spread:.1f}%, n={data["repeats"]}); không đủ bằng chứng kết luận.'}
    if not baseline_entry or not baseline_entry.get('median_ms'):
        return {'verdict': 'NO_BASELINE', 'review_signal': False, 'delta_pct': None,
                'reason': 'Chưa có baseline hiệu năng tương thích để đối chiếu; '
                          'không kết luận nhanh/chậm (lưu baseline bằng --save-baseline).'}
    base_med = float(baseline_entry['median_ms'])
    curr_med = float(data['median_ms'])
    delta_pct = ((curr_med - base_med) / base_med * 100.0) if base_med > 0 else 0.0
    review_signal = delta_pct > 5.0
    base_spread = float(baseline_entry.get('spread_pct', 15.0))
    noise_margin_pct = max(20.0, min(40.0, max(spread, base_spread) * 1.25))
    if delta_pct > noise_margin_pct and curr_med > float(baseline_entry.get('max_ms', base_med)):
        return {'verdict': 'REGRESSION', 'review_signal': True, 'delta_pct': round(delta_pct, 2),
                'reason': f'Chậm hơn {delta_pct:+.1f}% (vượt ngưỡng nhiễu {noise_margin_pct:.1f}% và max baseline).'}
    return {'verdict': 'PASS', 'review_signal': review_signal, 'delta_pct': round(delta_pct, 2),
            'reason': f'Chênh lệch {delta_pct:+.1f}% nằm trong dải cho phép (ngưỡng review >5%, regression >{noise_margin_pct:.1f}%).'}


def _repeats_for(tier: str, mode: str, explicit_repeats: int | None) -> tuple[int, int]:
    if explicit_repeats is not None:
        if tier == 'fast':
            return explicit_repeats, 3
        return max(3, min(explicit_repeats, max(3, explicit_repeats // 4))), 1
    if mode == 'quick':
        return (30, 3) if tier == 'fast' else (3, 1)
    return (40, 5) if tier == 'fast' else (5, 1)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description='Offline benchmarks (read-only)')
    parser.add_argument('--mode', choices=('quick', 'full'), default='full')
    parser.add_argument('--repeats', type=int, default=None)
    parser.add_argument('--only', default='')
    parser.add_argument('--baseline', default=str(BASELINE_FILE))
    parser.add_argument('--save-baseline', action='store_true')
    parser.add_argument('--out', default='')
    args = parser.parse_args(argv)
    source_reports = ROOT / 'reports'
    if args.out and Path(args.out).resolve().is_relative_to(source_reports):
        parser.error('--out must be outside the repository reports/ directory')
    if args.save_baseline and Path(args.baseline).resolve().is_relative_to(source_reports):
        parser.error('benchmark baseline writes must be outside the repository reports/ directory')

    if args.repeats is not None and args.repeats < 1:
        print(f'[bench] ERROR: --repeats must be >= 1 (got {args.repeats})', file=sys.stderr)
        return 2

    only_names: list[str] = []
    if args.only:
        only_names = [n.strip() for n in args.only.split(',') if n.strip()]
        unknown = [n for n in only_names if n not in BENCHES]
        if unknown:
            print(f'[bench] ERROR: unknown benchmark(s): {", ".join(unknown)}. '
                  f'Available: {", ".join(BENCHES)}', file=sys.stderr)
            return 2

    selected = {name: item for name, item in BENCHES.items()
                if not only_names or name in only_names}

    baseline_data = {}
    baseline_path = Path(args.baseline)
    if baseline_path.exists():
        try:
            baseline_data = json.loads(baseline_path.read_text(encoding='utf-8')).get('results', {})
        except (OSError, ValueError):
            baseline_data = {}

    results: dict[str, dict] = {}
    verdicts: dict[str, dict] = {}
    for name, (label, tier, func) in BENCHES.items():
        if name not in selected:
            verdicts[name] = evaluate_verdict(name, None, baseline_data.get(name))
            continue
        reps, warm = _repeats_for(tier, args.mode, args.repeats)
        print(f'[bench] {name} (n={reps}, warmup={warm}) ...', flush=True)
        res = func(reps, warmup=warm)
        res['label'] = label
        res['tier'] = tier
        v = evaluate_verdict(name, res, baseline_data.get(name))
        res['verdict'] = v['verdict']
        res['review_signal'] = v['review_signal']
        res['delta_pct'] = v['delta_pct']
        results[name] = res
        verdicts[name] = v

    env = {
        'generated': time.strftime('%Y-%m-%d %H:%M:%S'),
        'git_revision': _git_revision(),
        'mode': args.mode,
        'p95_method': P95_METHOD,
        'python': sys.version.split()[0],
        'platform': platform.platform(),
        'processor': platform.processor() or platform.machine(),
        'cpu_count': os.cpu_count(),
        'numpy': np.__version__,
        'opencv': cv2.__version__,
        'opencv_threads': cv2.getNumThreads(),
        'note': 'Số đo trên máy này; không so sánh với máy khác khi chưa đo lại cùng điều kiện.',
    }

    payload = {'environment': env, 'results': results, 'verdicts': verdicts}
    REPORTS.mkdir(parents=True, exist_ok=True)

    if args.save_baseline:
        if only_names:
            print('[bench] ERROR: cannot --save-baseline during partial --only run', file=sys.stderr)
            return 2
        baseline_path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
        print(f'[bench] baseline saved -> {baseline_path}')

    if only_names:
        out_path = Path(args.out) if args.out else (REPORTS / 'benchmark_partial.json')
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
        print(f'[bench] partial run saved -> {out_path} (BENCHMARK.md & benchmark.json untouched)')
    else:
        json_out = Path(args.out) if args.out else (REPORTS / 'benchmark.json')
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')

        lines = ['# Engineering Harness — Benchmark offline', '']
        lines.append(f'Chỉ đo xử lý dữ liệu và ảnh. Không có game, emulator hay mạng. '
                     f'Phương pháp p95: `{P95_METHOD}`.')
        lines.append('')
        lines.append('| Chỉ số | Giá trị |')
        lines.append('|---|---|')
        for key in ('git_revision', 'mode', 'python', 'platform', 'processor',
                    'cpu_count', 'numpy', 'opencv', 'opencv_threads'):
            lines.append(f'| {key} | {env[key]} |')
        lines.append('')
        lines.append('| Benchmark | Mô tả | n (warmup) | Median (ms) | p95 (ms) | Min | Max | Spread | Verdict |')
        lines.append('|---|---|---|---|---|---|---|---|---|')
        for name in BENCHES:
            if name not in results:
                lines.append(f'| `{name}` | {BENCHES[name][0]} | 0 | — | — | — | — | — | NOT_RUN |')
                continue
            d = results[name]
            lines.append(
                f"| `{name}` | {d['label']} | {d['repeats']} ({d['warmup']}) | "
                f"{d['median_ms']} | {d['p95_ms']} | {d['min_ms']} | {d['max_ms']} | "
                f"{d['spread_pct']}% | {d['verdict']} |"
            )
        lines.append('')
        for name, d in results.items():
            lines.append(f"- `{name}` fixture: `{d['fixture']}` — {verdicts[name]['reason']}")
        lines.append('')
        lines.append('*Sinh bởi `benchmarks/bench.py`.*')
        (REPORTS / 'BENCHMARK.md').write_text('\n'.join(lines), encoding='utf-8')
        print(f'[bench] report -> {(REPORTS / "BENCHMARK.md").relative_to(ROOT)}')

    has_regression = False
    for name, d in results.items():
        print(f"[bench] {name}: median={d['median_ms']} ms  p95={d['p95_ms']} ms  "
              f"spread={d['spread_pct']}%  n={d['repeats']}  verdict={d['verdict']}")
        if d['verdict'] == 'REGRESSION':
            has_regression = True
    return 1 if has_regression else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
