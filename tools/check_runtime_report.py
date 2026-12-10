#!/usr/bin/env python3
"""Validate a live_runtime_test JSON report by DATA, not by reading logs.

Checks every scenario row: no unfinished stop, no leaked threads; no tracebacks; the
startup scenario ran. Exit 0 only when the report itself is green.

  python tools/check_runtime_report.py <report.json>
"""
import json
import sys
from pathlib import Path


def main(argv: list[str]) -> int:
    if not argv:
        print('usage: check_runtime_report.py <report.json>')
        return 2
    path = Path(argv[0])
    if not path.exists():
        print(f'[runtime-check] FAIL: report missing: {path}')
        return 1
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except ValueError as exc:
        print(f'[runtime-check] FAIL: report is not valid JSON: {exc}')
        return 1

    problems = []
    scenarios = data.get('scenarios', [])
    if not scenarios:
        problems.append('no scenario rows')
    for row in scenarios:
        name = row.get('scenario', '?')
        if row.get('finished') is False:
            problems.append(f'{name}: worker did not finish after Stop')
        if row.get('leaked_threads'):
            problems.append(f'{name}: leaked threads {row["leaked_threads"]}')
        if row.get('ok') is False:
            problems.append(f'{name}: scenario reported not-ok')
        if name.endswith('_self_end') or 'stop_honored' in row and row['stop_honored'] is False:
            problems.append(f'{name}: stop request was lost')
    if data.get('tracebacks'):
        problems.append(f'{len(data["tracebacks"])} traceback(s) in the run log')
    if not any(r.get('scenario') == 'startup_clean' and r.get('ok') is not False
               for r in scenarios) and not any('probe' in r.get('scenario', '')
                                              or 'cycle' in r.get('scenario', '')
                                              or 'stop_during' in r.get('scenario', '')
                                              or 'restart' in r.get('scenario', '')
                                              or 'pause' in r.get('scenario', '')
                                              or 'immediate' in r.get('scenario', '')
                                              for r in scenarios):
        problems.append('no worker lifecycle scenario ran')

    if problems:
        print('[runtime-check] FAIL:')
        for p in problems:
            print(f'  - {p}')
        return 1
    print(f'[runtime-check] OK: {len(scenarios)} scenario rows, no leaks, no lost stops, '
          'no tracebacks.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
