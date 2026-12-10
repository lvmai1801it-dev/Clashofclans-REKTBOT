"""Tests for benchmark reliability, validation, and regression verdicts (Task 8)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'benchmarks'))

import bench   # noqa: E402


class BenchmarkValidationAndVerdictTest(unittest.TestCase):
    def test_invalid_repeats_and_unknown_only_fail(self):
        self.assertNotEqual(bench.main(['--repeats', '0']), 0)
        self.assertNotEqual(bench.main(['--repeats', '-3']), 0)
        self.assertNotEqual(bench.main(['--only', 'not_a_real_bench']), 0)

    def test_only_run_does_not_overwrite_full_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            reports = Path(tmp)
            full_md = reports / 'BENCHMARK.md'
            full_json = reports / 'benchmark.json'
            full_md.write_text('ORIGINAL_MD', encoding='utf-8')
            full_json.write_text('{"original": true}', encoding='utf-8')

            with patch.object(bench, 'REPORTS', reports):
                rc = bench.main(['--only', 'vision-bar-ratio', '--repeats', '5'])
            self.assertEqual(rc, 0)
            self.assertEqual(full_md.read_text(encoding='utf-8'), 'ORIGINAL_MD')
            self.assertEqual(full_json.read_text(encoding='utf-8'), '{"original": true}')
            partial = json.loads((reports / 'benchmark_partial.json').read_text(encoding='utf-8'))
            self.assertIn('vision-bar-ratio', partial['results'])
            self.assertEqual(partial['verdicts']['audit-index']['verdict'], 'NOT_RUN')

    def test_verdicts_distinguish_pass_inconclusive_regression_and_not_run(self):
        self.assertEqual(bench.evaluate_verdict('x', None, None)['verdict'], 'NOT_RUN')

        noisy = {'repeats': 10, 'median_ms': 10.0, 'max_ms': 16.0, 'spread_pct': 60.0}
        self.assertEqual(bench.evaluate_verdict('x', noisy, {'median_ms': 12.0})['verdict'], 'INCONCLUSIVE')

        too_few = {'repeats': 2, 'median_ms': 10.0, 'max_ms': 10.2, 'spread_pct': 2.0}
        self.assertEqual(bench.evaluate_verdict('x', too_few, {'median_ms': 10.0})['verdict'], 'INCONCLUSIVE')

        # No compatible baseline: the honest verdict is NO_BASELINE, never a bare PASS.
        # (The repeats/spread gate still runs first — that is INCONCLUSIVE.)
        no_base = {'repeats': 30, 'median_ms': 10.0, 'max_ms': 10.5, 'spread_pct': 3.0}
        self.assertEqual(bench.evaluate_verdict('x', no_base, {})['verdict'], 'NO_BASELINE')
        self.assertEqual(bench.evaluate_verdict('x', no_base, None)['verdict'], 'NO_BASELINE')

        base = {'median_ms': 10.0, 'max_ms': 11.0, 'spread_pct': 8.0}
        slight = {'repeats': 30, 'median_ms': 10.7, 'max_ms': 11.1, 'spread_pct': 8.0}
        v_slight = bench.evaluate_verdict('x', slight, base)
        self.assertEqual(v_slight['verdict'], 'PASS')
        self.assertTrue(v_slight['review_signal'])

        regressed = {'repeats': 30, 'median_ms': 13.5, 'max_ms': 14.0, 'spread_pct': 8.0}
        v_reg = bench.evaluate_verdict('x', regressed, base)
        self.assertEqual(v_reg['verdict'], 'REGRESSION')


if __name__ == '__main__':
    unittest.main()
