"""Unit tests for tools/check_runtime_report.py — the runtime quality gate.

A report may PASS only when it proves startup AND a worker lifecycle ran: every required
field present, no duplicate rows, no timeouts/lost stops/leaks/tracebacks/forced termination,
and the requested number of Start/Stop cycles. No emulator, Qt or device is touched.
"""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

import check_runtime_report as checker   # noqa: E402


def _row(name, **kw):
    row = {'scenario': name, 'threads_after': ['MainThread'], 'extra_threads': []}
    row.update(kw)
    return row


def _valid_report(cycles=20):
    rows = [_row('startup_clean', ok=True, gui_alive=True),
            _row('start_stop_immediate', finished=True, leaked_threads=[],
                 stop_latency_ms=63.0)]
    rows += [_row(f'repeat_cycle_{i:02d}', finished=True, leaked_threads=[],
                  stop_latency_ms=120.0) for i in range(1, cycles + 1)]
    return {'scenarios': rows, 'tracebacks': [], 'meta': {'finished_at': '2026-12-10 00:00:00'}}


def _check(data, *extra):
    """Run the checker CLI on a temp report (or raw text) and return its exit code."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'report.json'
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding='utf-8')
        with contextlib.redirect_stdout(io.StringIO()):
            return checker.main([str(path), *extra])


class RuntimeCheckerTest(unittest.TestCase):
    def test_valid_report_passes_with_required_cycles(self):
        self.assertEqual(_check(_valid_report(), '--require-cycles', '20'), 0)

    def test_invalid_json_fails(self):
        self.assertEqual(_check('{not json'), 1)

    def test_missing_file_fails(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(checker.main(['/nonexistent/report.json']), 1)

    def test_non_object_root_fails_not_crashes(self):
        self.assertEqual(_check([1, 2, 3]), 1)

    def test_startup_only_without_lifecycle_fails(self):
        report = _valid_report()
        report['scenarios'] = [r for r in report['scenarios'] if r['scenario'] == 'startup_clean']
        self.assertEqual(_check(report), 1)

    def test_missing_startup_fails(self):
        report = _valid_report()
        report['scenarios'] = [r for r in report['scenarios']
                               if r['scenario'] != 'startup_clean']
        self.assertEqual(_check(report), 1)

    def test_missing_required_top_level_fields_fail(self):
        for field in ('scenarios', 'tracebacks', 'meta'):
            with self.subTest(field=field):
                report = _valid_report()
                del report[field]
                self.assertEqual(_check(report), 1)

    def test_row_missing_scenario_name_fails(self):
        report = _valid_report()
        del report['scenarios'][0]['scenario']
        self.assertEqual(_check(report), 1)

    def test_row_missing_threads_after_fails(self):
        report = _valid_report()
        del report['scenarios'][1]['threads_after']
        self.assertEqual(_check(report), 1)

    def test_duplicate_scenario_rows_fail(self):
        report = _valid_report()
        report['scenarios'].append(dict(report['scenarios'][1]))
        self.assertEqual(_check(report), 1)

    def test_unfinished_worker_is_a_timeout_failure(self):
        report = _valid_report()
        report['scenarios'][1]['finished'] = False
        self.assertEqual(_check(report), 1)

    def test_timeout_named_row_fails(self):
        report = _valid_report()
        report['scenarios'].append(_row('ready_poll_timeout', worker_running=True))
        self.assertEqual(_check(report), 1)

    def test_lost_stop_fails(self):
        report = _valid_report()
        report['scenarios'][1]['stop_honored'] = False
        self.assertEqual(_check(report), 1)

    def test_self_end_row_fails(self):
        report = _valid_report()
        report['scenarios'].append(_row('probe_01_self_end'))
        self.assertEqual(_check(report), 1)

    def test_leaked_threads_fail(self):
        report = _valid_report()
        report['scenarios'][1]['leaked_threads'] = ['form-stop']
        self.assertEqual(_check(report), 1)

    def test_not_ok_scenario_fails(self):
        report = _valid_report()
        report['scenarios'][0]['ok'] = False
        self.assertEqual(_check(report), 1)

    def test_tracebacks_fail(self):
        report = _valid_report()
        report['tracebacks'] = ['Traceback (most recent call last): ...']
        self.assertEqual(_check(report), 1)

    def test_incomplete_cycles_fail_when_required(self):
        self.assertEqual(_check(_valid_report(cycles=19), '--require-cycles', '20'), 1)

    def test_forced_termination_flag_fails(self):
        report = _valid_report()
        report['meta']['force_terminated'] = True
        self.assertEqual(_check(report), 1)


if __name__ == '__main__':
    unittest.main()
