"""Offline fixtures for native debug artifacts; every path is temporary."""
from datetime import date
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'source'))

from core import control, debug_dump, debug_log


class DebugSessionTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(prefix='debug-tiếng-Việt-')))
        self.log = self.root / 'log-2026-12-11_10-30.txt'
        self.frame = np.zeros((732, 860, 3), dtype=np.uint8)
        self.enterContext(patch.dict(debug_log._cfg, {}, clear=True))
        self.enterContext(patch.dict('os.environ', {'CRB_DEBUG_IMAGES': ''}))
        self.addCleanup(debug_log.end_session)
        debug_log.begin_session(self.log)

    def enable(self, **extra):
        debug_log.configure(dict(DEBUG_ENABLED=True, DEBUG_LOG=True, DEBUG_IMAGES=True,
                                 DEBUG_TRACE=True, **extra))

    def events(self):
        path = debug_log.session_directory() / 'debug.log'
        return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]

    def test_off_does_not_render_encode_or_create_directories(self):
        with patch.object(debug_dump, '_annotated') as draw, patch.object(cv2, 'imencode') as encode:
            debug_log.debuglog('home', 'prepare', 'entry')
            self.assertEqual(debug_log.debuglog_img('home', 'prepare', self.frame, 'before',
                                                   marks=[('tap', (64, 669), 'Battle')]), ())
        draw.assert_not_called()
        encode.assert_not_called()
        self.assertEqual(list(self.root.iterdir()), [])

    def test_native_overlay_and_raw_share_id_without_mutating_input(self):
        self.enable()
        marks = [('tap', (64, 669), 'Battle'), ('tap_region', (680, 540, 700, 560), 'Attack'),
                 ('swipe', ((160, 335), (480, 335)), 'pan'),
                 ('search', (50, 90, 75, 120), 'Search ROI'),
                 ('match', (55, 94, 65, 105), 'success'), ('ocr', (700, 44, 800, 55), '1234'),
                 ('confidence', None, '0.92 / 0.85'), ('state', None, 'Expected: HOME | Actual: HOME'),
                 ('error', None, 'not ready'), ('warning', None, 'warning'),
                 ('polygon', [(20, 550), (45, 580), (20, 610)], 'zone')]
        mask = np.zeros(self.frame.shape[:2], dtype=bool)
        mask[450:460, 305:315] = True
        marks.append(('mask', mask, 'zone'))
        raw, overlay = debug_log.debuglog_img('home', 'prepare', self.frame, 'before', marks=marks)
        rgb = cv2.imdecode(np.fromfile(overlay, dtype=np.uint8), cv2.IMREAD_COLOR)
        clean = cv2.imdecode(np.fromfile(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
        self.assertEqual(rgb.shape, (732, 860, 3))
        np.testing.assert_array_equal(clean, self.frame)
        self.assertFalse(self.frame.any())
        self.assertEqual(tuple(rgb[669, 64]), debug_dump.RED)
        self.assertEqual(tuple(rgb[119, 74]), debug_dump.YELLOW)
        self.assertEqual(tuple(rgb[120, 75]), (0, 0, 0))  # exclusive right/bottom
        self.assertEqual(tuple(rgb[104, 64]), debug_dump.GREEN)
        self.assertEqual(tuple(rgb[54, 799]), debug_dump.BLUE)
        self.assertEqual(tuple(rgb[335, 300]), debug_dump.PURPLE)
        self.assertEqual(tuple(rgb[545, 680]), debug_dump.RED)
        self.assertGreater(int(rgb[453, 310, 2]), 0)
        self.assertEqual([raw.name, overlay.name], ['001_before_raw.png', '001_before_overlay.png'])
        row = self.events()[0]
        self.assertEqual(row['frame_id'], '001')
        self.assertEqual(row['images'], ['home/prepare/' + p.name for p in (raw, overlay)])

    def test_images_and_bytes_reject_whole_pair_and_new_session_resets_budget(self):
        self.enable(DEBUG_MAX_IMAGES=2)
        args = ('home', 'prepare', self.frame, 'same')
        marks = [('tap', (64, 669), 'Battle')]
        with patch.object(debug_log, 'MAX_BYTES', 1):
            self.assertEqual(debug_log.debuglog_img(*args, marks=marks), ())
        self.assertEqual(list(self.root.iterdir()), [])
        first = debug_log.debuglog_img(*args, marks=marks)
        with patch.object(cv2, 'imencode') as encode:
            self.assertEqual(debug_log.debuglog_img(*args, marks=marks), ())
        encode.assert_not_called()
        debug_log.end_session()
        debug_log.begin_session(self.log)
        second = debug_log.debuglog_img(*args, marks=marks)
        self.assertEqual([p.name for p in first], [p.name for p in second])
        self.assertNotEqual(first[0].parent, second[0].parent)
        self.assertTrue(all(p.is_file() for p in first + second))

    def test_raw_only_filter_legacy_flag_and_secret_exclusion(self):
        debug_log.configure({'DEBUG_ENABLED': True, 'DEBUG_LOG': True, 'DEBUG_FEATURES': 'vision/match'})
        debug_log.debuglog('vision', 'match', 'ok', token='hidden-secret', reason='password=hidden-secret')
        debug_log.debuglog('vision', 'match', 'ok')
        with patch.dict('os.environ', {'CRB_DEBUG_IMAGES': '1'}), patch.object(debug_dump, '_annotated') as draw:
            self.assertEqual(debug_log.debuglog_img('home', 'prepare', self.frame, 'before'), ())
            self.assertEqual(len(debug_log.debuglog_img('vision', 'match', self.frame, 'before')), 1)
        draw.assert_not_called()
        rows = self.events()
        self.assertEqual(len(rows), 2)
        self.assertNotIn('hidden-secret', str(rows))

    def test_disk_error_and_exclusive_names_do_not_overwrite(self):
        self.enable()
        with patch.object(cv2, 'imencode', return_value=(False, None)):
            self.assertEqual(debug_log.debuglog_img('home', 'prepare', self.frame, 'before'), ())
        with patch.object(Path, 'mkdir', side_effect=OSError('disk')):
            self.assertEqual(debug_log.debuglog_img('home', 'prepare', self.frame, 'before'), ())
        target = self.root / 'existing'
        prior = target.with_name('existing_raw.png')
        prior.write_bytes(b'original')
        paths, size = debug_dump.dump('home', self.frame, 'x', destination=target)
        self.assertEqual((paths, size), ((), 0))
        self.assertEqual(prior.read_bytes(), b'original')

    def test_legacy_dump_uses_the_same_active_session_budget(self):
        self.enable(DEBUG_MAX_IMAGES=2)
        path = debug_dump.dump(debug_dump.WALLS, self.frame, 'row', region=(5, 5, 20, 20))
        self.assertEqual(Path(path).name, '001_row_overlay.png')
        self.assertEqual(self.events()[0]['images'][0], 'village/walls/001_row_raw.png')
        self.assertEqual(debug_log.debuglog_img('home', 'prepare', self.frame, 'after'), ())

    def test_trace_preserves_return_metadata_and_does_not_swallow_stop(self):
        self.enable()

        @debug_log.debug_trace('home')
        def decision(value):
            if isinstance(value, BaseException):
                raise value
            return value

        result = object()
        self.assertIs(decision(result), result)
        self.assertEqual(decision.__name__, 'decision')
        with self.assertRaises(ValueError):
            decision(ValueError('private original message'))
        with self.assertRaises(control.BotStopped):
            decision(control.BotStopped())
        rows = self.events()
        self.assertIn('exit', {event['event'] for event in rows})
        self.assertIn('ValueError', str(rows))
        self.assertNotIn('private original message', str(rows))

    def test_vision_diagnostics_reuses_existing_frame_and_ocr_results(self):
        from vision.vision import Vision
        self.enable()
        vision = Vision.__new__(Vision)
        with patch.object(vision, 'grab', return_value=self.frame) as grab, \
             patch.object(vision, '_read_autoit_counter', side_effect=[12, 34, 56]) as read:
            self.assertEqual(vision.read_loot(), (12, 34, 56))
        grab.assert_called_once_with()
        self.assertEqual(read.call_count, 3)
        self.assertEqual(self.events()[-1]['function'], 'read_loot')

    def test_retention_only_removes_expired_owned_folders(self):
        old = self.root / ('log-2026-11-01_10-30_' + 'a' * 32)
        recent = self.root / ('log-2026-12-11_10-30_' + 'a' * 32)
        unrelated = self.root / 'log-2026-11-01_10-30_manual'
        for folder in (old, recent, unrelated):
            folder.mkdir()
        debug_log.prune_sessions(self.root, date(2026, 12, 5))
        self.assertFalse(old.exists())
        self.assertTrue(recent.exists())
        self.assertTrue(unrelated.exists())
