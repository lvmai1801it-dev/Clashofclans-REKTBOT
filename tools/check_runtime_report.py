#!/usr/bin/env python3
"""Validate a live_runtime_test JSON report by DATA, not by reading logs.

A report PASSes only when it proves all of: the startup scenario ran ok, a worker lifecycle
ran (Start/Stop on the real GUI+worker), every required field is present, no duplicate rows,
no timeouts, no lost stops, no leaked threads, no tracebacks and no forced termination.
Startup alone is never enough. `--require-cycles N` additionally demands N distinct
repeat_cycle rows (the batch gate passes 20). Exit 0 = PASS, 1 = FAIL, 2 = usage error.

  python tools/check_runtime_report.py <report.json> [--require-cycles N]
"""
import json
import sys
from collections import Counter
from pathlib import Path

REQUIRED_TOP = ('scenarios', 'tracebacks', 'meta')
LIFECYCLE_PREFIXES = ('start_stop', 'stop_during_startup', 'start_pause', 'restart_second',
                      'repeat_cycle', 'probe_')


def check_report(data, require_cycles=0):
    """List of problems with a parsed report ([] = PASS). Pure, so tests need no files."""
    if not isinstance(data, dict):
        return ['report root is not a JSON object']
    problems = [f'missing required field: {f}' for f in REQUIRED_TOP if f not in data]
    scenarios = data.get('scenarios')
    if not isinstance(scenarios, list) or not scenarios:
        problems.append('no scenario rows')
        scenarios = []
    if not isinstance(data.get('tracebacks'), list):
        problems.append('tracebacks is not a list')
    elif data['tracebacks']:
        problems.append(f"{len(data['tracebacks'])} traceback(s) in the run")
    meta = data.get('meta') if isinstance(data.get('meta'), dict) else {}
    if any(meta.get(k) for k in ('force_terminated', 'worker_terminated', 'terminated')):
        problems.append('forced worker termination recorded in meta')

    names = []
    for i, row in enumerate(scenarios):
        if not isinstance(row, dict):
            problems.append(f'scenario row {i} is not an object')
            continue
        name = row.get('scenario')
        if not name or not isinstance(name, str):
            problems.append(f'scenario row {i}: missing scenario name')
            continue
        names.append(name)
        if 'threads_after' not in row:
            problems.append(f'{name}: missing required field threads_after')
        if row.get('finished') is False:
            problems.append(f'{name}: worker did not finish after Stop (timeout)')
        if 'timeout' in name:
            problems.append(f'{name}: timeout recorded')
        if row.get('leaked_threads'):
            problems.append(f"{name}: leaked threads {row['leaked_threads']}")
        if row.get('ok') is False:
            problems.append(f'{name}: scenario reported not-ok')
        if row.get('stop_honored') is False or name.endswith('_self_end'):
            problems.append(f'{name}: stop request was lost')
        if row.get('force_terminated') or row.get('worker_terminated'):
            problems.append(f'{name}: forced worker termination recorded')
        if 'stop_latency_ms' in row and 'finished' not in row:
            problems.append(f'{name}: missing required field finished')

    for name, count in sorted(Counter(names).items()):
        if count > 1:
            problems.append(f'duplicate scenario row: {name} (x{count})')

    if not any(r.get('scenario') == 'startup_clean' and r.get('ok') is True
               for r in scenarios if isinstance(r, dict)):
        problems.append('missing startup scenario (startup_clean ok)')
    if not any(n.startswith(LIFECYCLE_PREFIXES) for n in names):
        problems.append('missing worker lifecycle scenario')

    if require_cycles:
        done = set()
        for n in names:
            if n.startswith('repeat_cycle_'):
                suffix = n[len('repeat_cycle_'):]
                done.add(int(suffix) if suffix.isdigit() else suffix)
        wanted = set(range(1, require_cycles + 1))
        if done != wanted:
            missing = sorted(wanted - done, key=str)
            problems.append(f'repeat cycles: got {len(done & wanted)}/{require_cycles}'
                            + (f', missing {missing}' if missing else ', unexpected rows present'))
    return problems


def main(argv: list[str]) -> int:
    args = list(argv)
    require_cycles = 0
    while '--require-cycles' in args:
        i = args.index('--require-cycles')
        args.pop(i)
        if i >= len(args) or not args[i].isdigit():
            print('usage: check_runtime_report.py <report.json> [--require-cycles N]')
            return 2
        require_cycles = int(args.pop(i))
    if len(args) != 1:
        print('usage: check_runtime_report.py <report.json> [--require-cycles N]')
        return 2
    path = Path(args[0])
    if not path.exists():
        print(f'[runtime-check] FAIL: report missing: {path}')
        return 1
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except ValueError as exc:
        print(f'[runtime-check] FAIL: report is not valid JSON: {exc}')
        return 1

    problems = check_report(data, require_cycles)
    if problems:
        print('[runtime-check] FAIL:')
        for p in problems:
            print(f'  - {p}')
        return 1
    rows = len(data.get('scenarios', []))
    print(f'[runtime-check] OK: {rows} scenario rows, startup + lifecycle proven, '
          'no leaks, no lost stops, no tracebacks.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
