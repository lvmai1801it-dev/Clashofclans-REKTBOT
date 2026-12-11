"""Offline regressions for the owned Win32 fixture's W5 gate."""
import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import numpy as np

from tools import win32_capture_fixture as fixture


class FixtureGateTest(unittest.TestCase):
    def _run(self, *, freshness=None, soak=None, mode='--soak-captures', dpi=96, warmup=True):
        # Exercise main's JSON and process result without touching native windows.
        argv = ['fixture', '--samples', '1']
        if freshness is not None:
            argv.append('--freshness')
        if soak is not None:
            argv.extend([mode, '1'])
        rows = [{'backends': {'test': {'status': 'PASS'}}, 'ws_ex_toolwindow': True}] * 4
        timing = {'test': {'correct': 1, 'warmup_correct': warmup}}
        out = io.StringIO()
        with patch.object(sys, 'argv', argv), redirect_stdout(out), \
                patch.object(fixture, 'QApplication') as app, \
                patch.object(fixture, '_matrix', return_value=(rows, 1)), \
                patch.object(fixture, '_benchmark', return_value=(timing, {}, {})), \
                patch.object(fixture, '_discovery', return_value={'status': 'PASS'}), \
                patch.object(fixture, '_freshness', return_value=freshness), \
                patch.object(fixture, '_soak', return_value=soak), \
                patch.object(fixture.wc, 'window_state', return_value={'dpi': dpi}), \
                patch.object(fixture.wc, 'thread_dpi_awareness', return_value=2):
            app.return_value.platformName.return_value = 'windows'
            rc = fixture.main()
        return rc, json.loads(out.getvalue())

    def test_requested_freshness_failure_is_reflected_in_json_and_exit(self):
        for row in ('counter_sequence', 'minimized_parent', 'hidden_parent'):
            with self.subTest(row=row):
                rc, report = self._run(freshness={row: {'status': 'FAIL'}})
                self.assertEqual((rc, report['status']), (1, 'FAIL'))
        rc, report = self._run(freshness={'counter_sequence': {'status': 'PASS'}})
        self.assertEqual((rc, report['status']), (0, 'PASS'))

    def test_both_soak_modes_gate_json_and_exit(self):
        for mode in ('--soak-captures', '--soak-seconds'):
            with self.subTest(mode=mode):
                rc, report = self._run(soak={'status': 'FAIL'}, mode=mode)
                self.assertEqual((rc, report['status']), (1, 'FAIL'))
                rc, report = self._run(soak={'status': 'PASS'}, mode=mode)
                self.assertEqual((rc, report['status']), (0, 'PASS'))

    def test_untested_scaling_and_bad_warmup_do_not_pass(self):
        for inputs in ({'dpi': 192}, {'warmup': False}):
            with self.subTest(**inputs):
                rc, report = self._run(**inputs)
                self.assertEqual((rc, report['status']), (1, 'FAIL'))
                if 'dpi' in inputs:
                    self.assertEqual(set(report['scaling'].values()), {'NOT_RUN'})

    def test_pixel_check_catches_corruption_between_former_sample_points(self):
        frame = np.full((732, 860, 3), fixture.counter_rgb(0)[::-1], np.uint8)
        self.assertTrue(fixture._pixels_match(frame, fixture.counter_rgb(0)))
        frame[55, 17] = 0
        self.assertFalse(fixture._pixels_match(frame, fixture.counter_rgb(0)))

    def test_soak_counts_errors_and_resource_growth(self):
        positive = np.full((732, 860, 3), fixture.counter_rgb(0)[::-1], np.uint8)
        stale = np.full_like(positive, frame_color := fixture.counter_rgb(1)[::-1])
        self.assertNotEqual(tuple(positive[0, 0]), frame_color)
        clean_metrics = {'gdi': 25, 'user': 47, 'rss_mb': 90, 'cpu_s': 0}
        for scenario, frame, reason, metrics, expected in (
            ('clean', positive, '', {}, 'PASS'),
            ('API failure', None, 'api_failed', {}, 'FAIL'),
            ('black frame', None, 'black_frame', {}, 'FAIL'),
            ('stale frame', stale, '', {}, 'FAIL'),
            ('GDI growth', positive, '', {'gdi': 26}, 'FAIL'),
            ('USER growth', positive, '', {'user': 60}, 'FAIL'),
            ('RSS growth', positive, '', {'rss_mb': 96}, 'FAIL'),
        ):
            with self.subTest(scenario=scenario):
                later = {**clean_metrics, **metrics}
                with patch.object(fixture, 'CounterWindow'), patch.object(fixture, 'QApplication'), \
                        patch.object(fixture, '_place', return_value=1), \
                        patch.object(fixture, '_resources', side_effect=(clean_metrics, later, later)), \
                        patch.object(fixture.wc, 'capture', return_value=(frame, {
                            'reason': reason, 'duration_ms': 1.0,
                        })):
                    actual = fixture._soak('test', 1)
                self.assertEqual(actual['status'], expected)
